"""
Unified document ingestion module.
Shared by both the ingestion script and upload API.

Flow:
1. Parse document → extract chunks
2. Generate embeddings
3. Store in fin_ed.documents and fin_ed.chunks via PgVectorStore
4. Update status appropriately
"""

import asyncio
import hashlib
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

from app.core.config import settings
from app.core.retrieval.pgvector_store import PgVectorStore
from app.core.retrieval.utils import compute_text_hash
from app.core.embeddings.sentence_transformer_embedder import SentenceTransformerEmbedder
from app.parsing.document_parser import parse_document

logger = logging.getLogger(__name__)


@dataclass
class IngestionResult:
    """Result of document ingestion."""
    success: bool
    doc_id: Optional[int] = None
    external_id: Optional[str] = None
    total_chunks: int = 0
    total_tokens: int = 0
    content_changed: bool = False
    duration_sec: float = 0.0
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "doc_id": self.doc_id,
            "external_id": self.external_id,
            "total_chunks": self.total_chunks,
            "total_tokens": self.total_tokens,
            "content_changed": self.content_changed,
            "duration_sec": round(self.duration_sec, 2),
            "error": self.error
        }


class DocumentIngestionService:
    """
    Unified document ingestion service.
    Reusable by both batch ingestion scripts and API endpoints.
    """
    
    def __init__(
        self,
        database_url: Optional[str] = None,
        embedding_model: Optional[str] = None,
        embedding_device: Optional[str] = None
    ):
        self.database_url = database_url or settings.get_asyncpg_url()
        self.embedding_model = embedding_model or settings.EMBEDDING_MODEL_NAME
        self.embedding_device = embedding_device or settings.EMBEDDING_DEVICE
        
        self.vector_store: Optional[PgVectorStore] = None
        self.embedder: Optional[SentenceTransformerEmbedder] = None
        self._initialized = False
    
    async def initialize(self):
        """Initialize vector store and embedder."""
        if self._initialized:
            return
        
        logger.info("Initializing ingestion service...")
        
        # Initialize vector store
        self.vector_store = PgVectorStore(self.database_url)
        await self.vector_store.connect()
        await self.vector_store._ensure_tables()
        await self._ensure_schema_columns()
        
        # Initialize embedder (lazy load - model loads on first use)
        self.embedder = SentenceTransformerEmbedder(
            model_name=self.embedding_model,
            device=self.embedding_device
        )
        # NOTE: Do NOT call load_model() here - it blocks event loop during download
        # Model will be loaded lazily in a thread pool when embed_documents() is called
        
        self._initialized = True
        logger.info(f"Ingestion service initialized with model: {self.embedding_model} (lazy load)")
    
    async def _ensure_schema_columns(self):
        """Ensure all required columns exist in fin_ed schema."""
        if not self.vector_store or not self.vector_store.pool:
            return
            
        async with self.vector_store.pool.acquire() as conn:
            await conn.execute("""
                DO $$ 
                BEGIN
                    -- Add error_message column if missing
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                        WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'error_message') THEN
                        ALTER TABLE fin_ed.documents ADD COLUMN error_message TEXT;
                    END IF;
                END $$;
            """)
    
    async def close(self):
        """Close connections."""
        if self.vector_store:
            await self.vector_store.close()
        self._initialized = False
    
    async def ingest_document(
        self,
        file_path: str,
        external_id: str,
        source_type: str = 'upload',
        title: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> IngestionResult:
        """
        Ingest a single document into the RAG system.
        
        Args:
            file_path: Path to the document file
            external_id: Unique external identifier (used as public API document_id)
            source_type: Type of source ('upload', 'knowledge_base', etc.)
            title: Document title (defaults to filename)
            metadata: Additional metadata to store
        
        Returns:
            IngestionResult with details about the ingestion
        """
        if not self._initialized:
            logger.info(f"[ingest] Initializing service for {external_id}...")
            await self.initialize()
            logger.info(f"[ingest] Service initialized for {external_id}")
        
        start_time = datetime.now()
        path = Path(file_path)
        
        if not path.exists():
            return IngestionResult(
                success=False,
                external_id=external_id,
                error=f"File not found: {file_path}"
            )
        
        try:
            # Parse document
            logger.info(f"[ingest] Parsing document: {path.name} ({external_id})")
            parse_start = datetime.now()
            parsed = await parse_document(str(path))
            parse_duration = (datetime.now() - parse_start).total_seconds()
            logger.info(f"[ingest] Parse completed in {parse_duration:.2f}s for {external_id}")
            
            if not parsed:
                return IngestionResult(
                    success=False,
                    external_id=external_id,
                    error="Failed to parse document"
                )
            
            if parsed.get("error"):
                return IngestionResult(
                    success=False,
                    external_id=external_id,
                    error=parsed["error"]
                )
            
            if not parsed.get("chunks"):
                return IngestionResult(
                    success=False,
                    external_id=external_id,
                    error="No content extracted from document"
                )
            
            chunks = parsed["chunks"]
            texts = [c.get("text", "") for c in chunks if c.get("text")]
            
            if not texts:
                return IngestionResult(
                    success=False,
                    external_id=external_id,
                    error="Empty text chunks extracted"
                )
            
            logger.info(f"[ingest] Extracted {len(texts)} chunks for {external_id}")

            # Compute content hash for change detection (BEFORE embeddings to save cost)
            content = "".join(texts)
            content_hash = hashlib.sha256(content.encode()).hexdigest()
            
            # Prepare document metadata
            doc_meta = {
                "external_id": external_id,
                "title": title or parsed.get("title", path.stem),
                "file_path": str(path),
                "file_type": parsed.get("file_type", path.suffix.lstrip('.')),
                "file_size": parsed.get("file_size", path.stat().st_size if path.exists() else 0),
                "total_pages": parsed.get("total_pages"),
                "source_type": source_type,
                "language": parsed.get("language", "vi"),
                "status": "processing",
                "content_hash": content_hash,
                "metadata": {
                    **(metadata or {}),
                    **(parsed.get("metadata", {}))
                }
            }
            
            # Upsert document (creates or updates based on external_id)
            logger.info(f"[ingest] Upserting document to DB for {external_id}")
            doc_id, content_changed = await self.vector_store.upsert_document_v2(doc_meta)
            logger.info(f"[ingest] Upsert complete: doc_id={doc_id}, content_changed={content_changed}")
            
            total_chunks = len(texts)
            total_tokens = sum(len(t.split()) for t in texts)
            
            if content_changed:
                # ---------- INCREMENTAL CHUNK UPDATE ----------
                # 1) Get existing chunk hashes from DB
                existing_hashes_map = await self.vector_store.get_chunk_hashes_for_document(doc_id)
                existing_hashes = set(existing_hashes_map.keys())

                # 2) Build new chunk items with text_hash + metadata
                chunk_items: List[tuple] = []
                new_hashes: set = set()

                for j, c in enumerate(chunks):
                    text = c.get("text")
                    if not text:
                        continue

                    text_hash = compute_text_hash(text)
                    new_hashes.add(text_hash)

                    chunk_items.append((
                        text,
                        text_hash,
                        {
                            "chunk_index": j,
                            "page_number": c.get("page_number"),
                            "title": doc_meta["title"],
                        },
                    ))

                hashes_to_insert = new_hashes - existing_hashes
                hashes_to_keep = new_hashes & existing_hashes
                hashes_to_delete = existing_hashes - new_hashes

                logger.info(
                    f"Incremental update for doc_id={doc_id}: "
                    f"total_unique={len(new_hashes)}, keep={len(hashes_to_keep)}, "
                    f"insert={len(hashes_to_insert)}, delete={len(hashes_to_delete)}"
                )

                # 3) Prepare lists of NEW chunks to embed/insert (unique by text_hash)
                texts_to_insert: List[str] = []
                metadata_to_insert: List[Dict[str, Any]] = []
                seen_insert_hashes: set = set()

                for text, text_hash, meta in chunk_items:
                    if text_hash in hashes_to_insert and text_hash not in seen_insert_hashes:
                        texts_to_insert.append(text)
                        metadata_to_insert.append(meta)
                        seen_insert_hashes.add(text_hash)

                # 4) Embed only NEW chunks (if any) - BIG COST SAVINGS
                embeddings_to_insert: List[List[float]] = []
                if texts_to_insert:
                    logger.info(f"[ingest] Starting embedding for {len(texts_to_insert)} chunks...")
                    embed_start = datetime.now()
                    embeddings_to_insert = await asyncio.to_thread(
                        self.embedder.embed_documents,
                        texts_to_insert,
                    )
                    embed_duration = (datetime.now() - embed_start).total_seconds()
                    logger.info(
                        f"[ingest] Generated {len(embeddings_to_insert)} embeddings in {embed_duration:.2f}s "
                        f"(doc_id={doc_id})"
                    )

                # 5) Apply incremental update in vector store
                logger.info(f"[ingest] Storing chunks in vector store for doc_id={doc_id}")
                await self.vector_store.incremental_update_chunks(
                    doc_id=doc_id,
                    new_chunk_hashes=list(new_hashes),
                    new_chunks=texts_to_insert,
                    new_embeddings=embeddings_to_insert,
                    new_metadata=metadata_to_insert,
                )
                
                # 6) Update document stats and mark as completed
                await self.vector_store.update_document_stats(
                    doc_id=doc_id,
                    total_chunks=total_chunks,
                    total_tokens=total_tokens,
                    status="completed",
                )
                
                logger.info(f"[ingest] Indexed {total_chunks} chunks (unique={len(new_hashes)}) for doc_id={doc_id}")
            else:
                # No content change: skip embeddings & chunk updates entirely
                logger.info(f"Document unchanged, skipping re-indexing (doc_id={doc_id})")
            
            duration = (datetime.now() - start_time).total_seconds()
            
            return IngestionResult(
                success=True,
                doc_id=doc_id,
                external_id=external_id,
                total_chunks=total_chunks,
                total_tokens=total_tokens,
                content_changed=content_changed,
                duration_sec=duration
            )
            
        except Exception as e:
            logger.error(f"Ingestion failed for {file_path}: {e}", exc_info=True)
            duration = (datetime.now() - start_time).total_seconds()
            
            # Update document status to failed if it exists
            try:
                await self._update_document_error(external_id, str(e))
            except Exception:
                pass
            
            return IngestionResult(
                success=False,
                external_id=external_id,
                duration_sec=duration,
                error=str(e)[:500]
            )
    
    async def _update_document_error(self, external_id: str, error: str):
        """Update document status to failed with error message."""
        if not self.vector_store or not self.vector_store.pool:
            return
            
        async with self.vector_store.pool.acquire() as conn:
            await conn.execute("""
                UPDATE fin_ed.documents
                SET status = 'failed',
                    error_message = $2,
                    updated_at = NOW()
                WHERE external_id = $1
            """, external_id, error[:1000])
    
    async def ingest_batch(
        self,
        documents: List[Dict[str, Any]],
        build_index: bool = True
    ) -> Dict[str, Any]:
        """
        Ingest multiple documents.
        
        Args:
            documents: List of dicts with keys: file_path, external_id, source_type, title, metadata
            build_index: Whether to rebuild vector index after ingestion
        
        Returns:
            Summary dict with success/failure counts and details
        """
        if not self._initialized:
            await self.initialize()
        
        start_time = datetime.now()
        results = []
        successful = 0
        failed = 0
        
        for doc_info in documents:
            result = await self.ingest_document(
                file_path=doc_info["file_path"],
                external_id=doc_info["external_id"],
                source_type=doc_info.get("source_type", "batch"),
                title=doc_info.get("title"),
                metadata=doc_info.get("metadata")
            )
            results.append(result)
            
            if result.success:
                successful += 1
            else:
                failed += 1
        
        # Build vector index if requested
        if build_index and successful > 0:
            logger.info("Building vector index...")
            await self.vector_store.build_vector_index()
        
        duration = (datetime.now() - start_time).total_seconds()
        
        return {
            "total": len(documents),
            "successful": successful,
            "failed": failed,
            "duration_sec": round(duration, 2),
            "results": [r.to_dict() for r in results]
        }


# Singleton instance for reuse
_ingestion_service: Optional[DocumentIngestionService] = None


async def get_ingestion_service() -> DocumentIngestionService:
    """Get or create ingestion service singleton."""
    global _ingestion_service
    if _ingestion_service is None:
        _ingestion_service = DocumentIngestionService()
    if not _ingestion_service._initialized:
        await _ingestion_service.initialize()
    return _ingestion_service


async def ingest_single_document(
    file_path: str,
    external_id: str,
    source_type: str = 'upload',
    title: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> IngestionResult:
    """
    Convenience function to ingest a single document.
    Uses shared ingestion service singleton.
    """
    service = await get_ingestion_service()
    return await service.ingest_document(
        file_path=file_path,
        external_id=external_id,
        source_type=source_type,
        title=title,
        metadata=metadata
    )
