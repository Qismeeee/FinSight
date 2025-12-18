#!/usr/bin/env python3
"""
Script to ingest 37 financial documents from knowledge/financial_docs folder.
Phase 1: RAG với 37 docs hiện tại → Test pipeline hoạt động

Usage:
    cd services/fin-ed
    python scripts/ingest_knowledge_docs.py

Prerequisites:
    1. PostgreSQL with pgvector extension running
    2. DATABASE_URL configured in .env
    3. Required packages installed (see requirements.txt)
"""

import asyncio
import os
import sys
import logging
from pathlib import Path
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

from app.core.config import settings
from app.core.retrieval.pgvector_store import PgVectorStore
from app.core.embeddings.sentence_transformer_embedder import SentenceTransformerEmbedder
from app.parsing.document_parser import parse_document
import hashlib

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Knowledge docs path - try multiple locations
def get_knowledge_docs_path():
    """Find knowledge docs folder in various locations."""
    possible_paths = [
        # Docker container path (files copied directly to /knowledge/)
        Path("/knowledge"),
        # Running from services/fin-ed
        Path(__file__).parent.parent.parent.parent / "knowledge" / "financial_docs",
        # Running from project root
        Path.cwd() / "knowledge" / "financial_docs",
        # Running from services/fin-ed directory
        Path.cwd().parent.parent / "knowledge" / "financial_docs",
        # Windows absolute path
        Path("e:/Finance_Project/knowledge/financial_docs"),
    ]
    
    for path in possible_paths:
        if path.exists() and any(path.glob("*.pdf")):
            return path
    
    # Default fallback
    return possible_paths[0]

KNOWLEDGE_DOCS_PATH = get_knowledge_docs_path()

# Supported file extensions
SUPPORTED_EXTENSIONS = {'.pdf', '.doc', '.docx', '.xlsx', '.xls'}


async def ensure_schema(vector_store: PgVectorStore):
    """Ensure fin_ed schema exists with required columns."""
    async with vector_store.pool.acquire() as conn:
        # Check if columns exist, add if missing
        await conn.execute("""
            DO $$ 
            BEGIN
                -- Add missing columns to documents table
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'file_type') THEN
                    ALTER TABLE fin_ed.documents ADD COLUMN file_type TEXT;
                END IF;
                
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'total_pages') THEN
                    ALTER TABLE fin_ed.documents ADD COLUMN total_pages INT;
                END IF;
                
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'total_chunks') THEN
                    ALTER TABLE fin_ed.documents ADD COLUMN total_chunks INT DEFAULT 0;
                END IF;
                
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'total_tokens') THEN
                    ALTER TABLE fin_ed.documents ADD COLUMN total_tokens INT DEFAULT 0;
                END IF;
                
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'content_hash') THEN
                    ALTER TABLE fin_ed.documents ADD COLUMN content_hash TEXT;
                END IF;
                
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'version') THEN
                    ALTER TABLE fin_ed.documents ADD COLUMN version INT DEFAULT 1;
                END IF;
                
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'status') THEN
                    ALTER TABLE fin_ed.documents ADD COLUMN status TEXT DEFAULT 'processing';
                END IF;
                
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'indexed_at') THEN
                    ALTER TABLE fin_ed.documents ADD COLUMN indexed_at TIMESTAMPTZ;
                END IF;
                
                -- Add page_number to chunks if missing
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                    WHERE table_schema = 'fin_ed' AND table_name = 'chunks' AND column_name = 'page_number') THEN
                    ALTER TABLE fin_ed.chunks ADD COLUMN page_number INT;
                END IF;
            END $$;
        """)
        logger.info("✅ Schema verified/updated")


async def ingest_documents():
    """Main ingestion function."""
    start_time = datetime.now()
    
    # Verify knowledge docs folder exists
    if not KNOWLEDGE_DOCS_PATH.exists():
        logger.error(f"❌ Knowledge docs folder not found: {KNOWLEDGE_DOCS_PATH}")
        return
    
    # Get list of documents
    docs = []
    for ext in SUPPORTED_EXTENSIONS:
        docs.extend(KNOWLEDGE_DOCS_PATH.glob(f"*{ext}"))
    
    if not docs:
        logger.warning("⚠️ No documents found in knowledge folder")
        return
    
    logger.info(f"📂 Found {len(docs)} documents to ingest")
    
    # Initialize components
    logger.info("🔧 Initializing components...")
    
    database_url = settings.get_asyncpg_url()
    logger.info(f"Database URL: {database_url[:30]}...")
    
    vector_store = PgVectorStore(database_url)
    await vector_store.connect()
    await vector_store._ensure_tables()
    await ensure_schema(vector_store)
    
    # Initialize embedder
    embedder = SentenceTransformerEmbedder(
        model_name=settings.EMBEDDING_MODEL_NAME,
        device=settings.EMBEDDING_DEVICE,
    )
    embedder.load_model()
    logger.info(f"✅ Embedder loaded: {embedder.model_name}")
    
    # Process documents
    total_chunks = 0
    successful_docs = 0
    failed_docs = []
    
    for i, doc_path in enumerate(docs, 1):
        logger.info(f"\n[{i}/{len(docs)}] Processing: {doc_path.name}")
        
        try:
            # Parse document
            parsed = await parse_document(str(doc_path))
            
            if not parsed or not parsed.get("chunks"):
                logger.warning(f"⚠️ No chunks extracted from {doc_path.name}")
                failed_docs.append((doc_path.name, "No chunks extracted"))
                continue
            
            chunks = parsed["chunks"]
            texts = [c.get("text", "") for c in chunks if c.get("text")]
            
            if not texts:
                logger.warning(f"⚠️ Empty text chunks for {doc_path.name}")
                failed_docs.append((doc_path.name, "Empty chunks"))
                continue
            
            logger.info(f"   📄 Parsed {len(texts)} chunks")
            
            # Generate embeddings
            embeddings = embedder.embed_documents(texts)
            logger.info(f"   🔢 Generated {len(embeddings)} embeddings")
            
            # Compute content hash
            content = "".join(texts)
            content_hash = hashlib.sha256(content.encode()).hexdigest()
            
            # Prepare document metadata
            doc_meta = {
                "external_id": str(doc_path),
                "title": parsed.get("title", doc_path.stem),
                "file_path": str(doc_path),
                "file_type": parsed.get("file_type", doc_path.suffix.lstrip('.')),
                "file_size": parsed.get("file_size", 0),
                "total_pages": parsed.get("total_pages"),
                "source_type": parsed.get("source_type", "pdf"),
                "language": parsed.get("language", "vi"),
                "status": "processing",
                "content_hash": content_hash,
                "metadata": parsed.get("metadata", {})
            }
            
            # Upsert document
            doc_id, content_changed = await vector_store.upsert_document_v2(doc_meta)
            
            if content_changed:
                # Delete old chunks and insert new ones
                await vector_store.delete_chunks_for_document(doc_id)
                
                # Prepare chunk metadata
                chunk_metadata = []
                for j, c in enumerate(chunks):
                    chunk_metadata.append({
                        "chunk_index": j,
                        "page_number": c.get("page_number"),
                        "title": doc_meta["title"]
                    })
                
                # Insert chunks
                await vector_store.insert_chunks(
                    doc_id=doc_id,
                    chunks=texts,
                    embeddings=embeddings,
                    metadata=chunk_metadata
                )
                
                # Update document stats
                await vector_store.update_document_stats(
                    doc_id=doc_id,
                    total_chunks=len(texts),
                    total_tokens=sum(len(t.split()) for t in texts),
                    status="completed"
                )
                
                logger.info(f"   ✅ Indexed {len(texts)} chunks (doc_id={doc_id})")
            else:
                logger.info(f"   ⏭️ Document unchanged, skipping (doc_id={doc_id})")
            
            total_chunks += len(texts)
            successful_docs += 1
            
        except Exception as e:
            logger.error(f"   ❌ Failed: {e}")
            failed_docs.append((doc_path.name, str(e)))
            continue
    
    # Build vector index
    logger.info("\n🔨 Building vector index...")
    await vector_store.build_vector_index()
    
    # Close connections
    await vector_store.close()
    
    # Summary
    duration = (datetime.now() - start_time).total_seconds()
    logger.info("\n" + "=" * 60)
    logger.info("📊 INGESTION SUMMARY")
    logger.info("=" * 60)
    logger.info(f"Total documents: {len(docs)}")
    logger.info(f"Successful: {successful_docs}")
    logger.info(f"Failed: {len(failed_docs)}")
    logger.info(f"Total chunks: {total_chunks}")
    logger.info(f"Duration: {duration:.2f} seconds")
    
    if failed_docs:
        logger.info("\n❌ Failed documents:")
        for name, error in failed_docs:
            logger.info(f"   - {name}: {error}")
    
    logger.info("\n✅ Ingestion complete!")


if __name__ == "__main__":
    asyncio.run(ingest_documents())
