"""
Celery tasks for document ingestion and processing.
Handles PDF ingestion with chunking, embedding, and vector storage.
"""

import asyncio
import logging
import time
import hashlib
from typing import List, Dict, Any
from pathlib import Path
from celery import shared_task, Task
from celery.exceptions import SoftTimeLimitExceeded

from app.core.config import settings
from app.core.retrieval.pgvector_store import PgVectorStore
from app.core.document_processor import PdfDocumentProcessor
from app.core.retrieval.utils import compute_text_hash
from app.parsing.pipeline import DocumentParser

# Lazy import for optional ONNX embedder
GemmaONNXEmbedder = None
try:
    from app.core.embeddings.gemma_onnx_embedder import GemmaONNXEmbedder
except ImportError:
    pass

logger = logging.getLogger(__name__)


class CallbackTask(Task):
    """Base task with callbacks for state updates"""
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Handle task failure"""
        logger.error(f"Task {task_id} failed: {exc}")
        logger.error(f"Exception info: {einfo}")
    
    def on_success(self, retval, task_id, args, kwargs):
        """Handle task success"""
        logger.info(f"Task {task_id} succeeded: {retval}")
    
    def on_retry(self, exc, task_id, args, kwargs, einfo):
        """Handle task retry"""
        logger.warning(f"Task {task_id} retrying: {exc}")


def run_async(coro):
    """
    Run async coroutine in sync context.
    Creates new event loop for async operations.
    """
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If loop is running, use nest_asyncio
            import nest_asyncio
            nest_asyncio.apply()
            return loop.run_until_complete(coro)
    except RuntimeError:
        pass
    
    # Create new event loop
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


async def process_single_document_async(
    file_path: str,
    vector_store: PgVectorStore,
    embedder: GemmaONNXEmbedder,
    processor: DocumentParser
) -> Dict[str, Any]:
    """
    Process single document file asynchronously with versioning and replace-in-place.
    Supports PDF, DOCX, TXT, CSV, XLSX with intelligent classification and OCR.
    
    Args:
        file_path: Absolute path to document file
        vector_store: PgVector store instance
        embedder: Embedding model instance
        processor: Document processor instance (unified parser)
    
    Returns:
        Dict with processing stats
    """
    start_time = time.time()
    
    try:
        # Validate file exists
        if not Path(file_path).exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        logger.info(f"📄 Processing: {file_path}")
        
        # 1. Process document → (doc_meta, chunks)
        # New unified parser supports all formats with classification
        doc_meta, chunks_with_metadata = processor.parse_and_chunk(file_path)
        
        if not chunks_with_metadata:
            logger.warning(f"No chunks extracted from {file_path}")
            return {
                "status": "warning",
                "file_path": file_path,
                "message": "No chunks extracted",
                "chunks_count": 0
            }
        
        # Extract chunks and metadata
        chunks = [chunk_text for chunk_text, _ in chunks_with_metadata]
        chunk_metadata = [chunk_meta for _, chunk_meta in chunks_with_metadata]
        
        # Compute document-level content hash (for version detection)
        doc_content = "\n".join(chunks)
        doc_content_hash = hashlib.sha256(doc_content.encode("utf-8")).hexdigest()
        
        # Enrich doc_meta with versioning and source info
        doc_meta["content_hash"] = doc_content_hash
        doc_meta.setdefault("source_type", "pdf")
        doc_meta.setdefault("language", "vi")
        doc_meta.setdefault("status", "processing")
        
        # Ensure external_id is present (required by upsert_document_v2)
        if "external_id" not in doc_meta or not doc_meta["external_id"]:
            doc_meta["external_id"] = compute_text_hash(f"{file_path}:{doc_content_hash}")
        
        # 2. Upsert document with versioning → (doc_id, content_changed)
        doc_id, content_changed = await vector_store.upsert_document_v2(doc_meta)
        
        # If content unchanged, skip re-embedding and re-insertion
        if not content_changed:
            logger.info(f"⏭️  Document unchanged, skipping re-processing: {file_path}")
            return {
                "status": "skipped",
                "file_path": file_path,
                "document_id": doc_id,
                "document_title": doc_meta.get("title"),
                "message": "Content hash unchanged; existing chunks retained",
                "chunks_extracted": len(chunks),
                "chunks_inserted": 0,
                "duration_sec": round(time.time() - start_time, 2)
            }
        
        # Content changed: delete old chunks (replace-in-place strategy)
        deleted_count = await vector_store.delete_chunks_for_document(doc_id)
        logger.info(f"🗑️  Cleared {deleted_count} old chunks for document ID {doc_id}")
        
        # 3. Embed chunks (batch)
        logger.info(f"🔢 Embedding {len(chunks)} chunks...")
        embeddings = embedder.embed_documents(chunks)
        
        # Validate embeddings
        if len(embeddings) != len(chunks):
            raise ValueError(
                f"Embedding count mismatch: {len(embeddings)} != {len(chunks)}"
            )
        
        # 4. Insert new chunks with embeddings and metadata
        inserted_ids = await vector_store.insert_chunks(
            doc_id=doc_id,
            chunks=chunks,
            embeddings=embeddings,
            metadata=chunk_metadata
        )
        
        # 5. Update document stats
        total_tokens = sum(m.get("token_count", 0) for m in chunk_metadata)
        await vector_store.update_document_stats(
            doc_id=doc_id,
            total_chunks=len(inserted_ids),
            total_tokens=total_tokens,
            status="completed"
        )
        
        duration = time.time() - start_time
        
        logger.info(
            f"✅ Processed {file_path}: "
            f"{len(inserted_ids)} chunks, {total_tokens} tokens in {duration:.2f}s"
        )
        
        return {
            "status": "success",
            "file_path": file_path,
            "document_id": doc_id,
            "document_title": doc_meta.get("title"),
            "total_pages": doc_meta.get("total_pages", 0),
            "chunks_extracted": len(chunks),
            "chunks_inserted": len(inserted_ids),
            "chunks_deleted": deleted_count,
            "total_tokens": total_tokens,
            "content_changed": content_changed,
            "duration_sec": round(duration, 2)
        }
    
    except Exception as e:
        duration = time.time() - start_time
        logger.error(f"❌ Failed to process {file_path}: {e}", exc_info=True)
        
        return {
            "status": "error",
            "file_path": file_path,
            "error": str(e),
            "error_type": type(e).__name__,
            "duration_sec": round(duration, 2)
        }


@shared_task(
    bind=True,
    base=CallbackTask,
    name="app.core.tasks.ingestion.ingest_single_pdf",
    max_retries=3,
    default_retry_delay=60
)
def ingest_single_pdf(self, file_path: str) -> Dict[str, Any]:
    """
    Ingest single document file into vector store.
    Supports PDF, DOCX, TXT, CSV, XLSX with intelligent classification and OCR.
    
    Args:
        file_path: Absolute path to document file
    
    Returns:
        Dict with processing stats:
        {
            "status": "success" | "error" | "warning",
            "file_path": str,
            "document_id": int,
            "document_title": str,
            "total_pages": int,
            "chunks_extracted": int,
            "chunks_inserted": int,
            "duration_sec": float
        }
    """
    try:
        # Update task state
        self.update_state(
            state="PROCESSING",
            meta={"file_path": file_path, "progress": 0}
        )
        
        # Convert database URL for asyncpg
        database_url = settings.DATABASE_URL.replace(
            "postgresql+asyncpg://",
            "postgresql://"
        )
        
        # Initialize components
        vector_store = PgVectorStore(database_url=database_url)
        embedder = GemmaONNXEmbedder()
        
        # Use new unified document parser with OCR and classification
        processor = DocumentParser(
            ocr_enabled=True,
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP
        )
        
        # Process file
        result = run_async(
            process_single_document_async(
                file_path=file_path,
                vector_store=vector_store,
                embedder=embedder,
                processor=processor
            )
        )
        
        # Cleanup
        run_async(vector_store.close())
        
        # Update task state
        self.update_state(
            state="SUCCESS",
            meta={"result": result}
        )
        
        return result
    
    except SoftTimeLimitExceeded:
        logger.error(f"Task time limit exceeded for {file_path}")
        return {
            "status": "error",
            "file_path": file_path,
            "error": "Task time limit exceeded",
            "error_type": "SoftTimeLimitExceeded"
        }
    
    except Exception as e:
        logger.error(f"Task failed for {file_path}: {e}", exc_info=True)
        
        # Retry on failure
        try:
            raise self.retry(exc=e, countdown=60)
        except self.MaxRetriesExceededError:
            return {
                "status": "error",
                "file_path": file_path,
                "error": str(e),
                "error_type": type(e).__name__,
                "max_retries_exceeded": True
            }


@shared_task(
    bind=True,
    base=CallbackTask,
    name="app.core.tasks.ingestion.ingest_pdfs",
    max_retries=2,
    default_retry_delay=120
)
def ingest_pdfs(self, file_paths: List[str]) -> Dict[str, Any]:
    """
    Ingest multiple PDF files into vector store.
    
    Args:
        file_paths: List of absolute paths to PDF files
    
    Returns:
        Dict with aggregated processing stats:
        {
            "status": "success" | "partial" | "error",
            "total_files": int,
            "successful_files": int,
            "failed_files": int,
            "total_chunks": int,
            "duration_sec": float,
            "results": List[Dict]
        }
    """
    start_time = time.time()
    
    try:
        # Update task state
        self.update_state(
            state="PROCESSING",
            meta={
                "total_files": len(file_paths),
                "processed": 0,
                "progress": 0
            }
        )
        
        # Convert database URL for asyncpg
        database_url = settings.DATABASE_URL.replace(
            "postgresql+asyncpg://",
            "postgresql://"
        )
        
        # Initialize components (reused across files)
        vector_store = PgVectorStore(database_url=database_url)
        embedder = GemmaONNXEmbedder()
        
        # Use new unified document parser with OCR and classification
        processor = DocumentParser(
            ocr_enabled=True,
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP
        )
        
        results = []
        successful_count = 0
        failed_count = 0
        total_chunks = 0
        
        # Process each file (continue on error)
        for idx, file_path in enumerate(file_paths):
            try:
                # Update progress
                progress = int((idx / len(file_paths)) * 100)
                self.update_state(
                    state="PROCESSING",
                    meta={
                        "total_files": len(file_paths),
                        "processed": idx,
                        "current_file": file_path,
                        "progress": progress
                    }
                )
                
                # Process single file
                result = run_async(
                    process_single_document_async(
                        file_path=file_path,
                        vector_store=vector_store,
                        embedder=embedder,
                        processor=processor
                    )
                )
                
                results.append(result)
                
                if result["status"] == "success":
                    successful_count += 1
                    total_chunks += result.get("chunks_inserted", 0)
                else:
                    failed_count += 1
                
                logger.info(
                    f"Progress: {idx + 1}/{len(file_paths)} | "
                    f"Success: {successful_count} | Failed: {failed_count}"
                )
            
            except SoftTimeLimitExceeded:
                logger.error(f"Time limit exceeded while processing {file_path}")
                results.append({
                    "status": "error",
                    "file_path": file_path,
                    "error": "Task time limit exceeded",
                    "error_type": "SoftTimeLimitExceeded"
                })
                failed_count += 1
                break
            
            except Exception as e:
                logger.error(
                    f"Error processing {file_path}: {e}",
                    exc_info=True
                )
                results.append({
                    "status": "error",
                    "file_path": file_path,
                    "error": str(e),
                    "error_type": type(e).__name__
                })
                failed_count += 1
                # Continue processing other files
        
        # Cleanup
        run_async(vector_store.close())
        
        duration = time.time() - start_time
        
        # Determine overall status
        if failed_count == 0:
            overall_status = "success"
        elif successful_count == 0:
            overall_status = "error"
        else:
            overall_status = "partial"
        
        final_result = {
            "status": overall_status,
            "total_files": len(file_paths),
            "successful_files": successful_count,
            "failed_files": failed_count,
            "total_chunks": total_chunks,
            "duration_sec": round(duration, 2),
            "results": results
        }
        
        logger.info(
            f"✅ Batch ingestion complete: "
            f"{successful_count}/{len(file_paths)} files, "
            f"{total_chunks} chunks in {duration:.2f}s"
        )
        
        # Update task state
        self.update_state(
            state="SUCCESS",
            meta=final_result
        )
        
        return final_result
    
    except Exception as e:
        duration = time.time() - start_time
        logger.error(f"Batch ingestion failed: {e}", exc_info=True)
        
        return {
            "status": "error",
            "total_files": len(file_paths),
            "successful_files": 0,
            "failed_files": len(file_paths),
            "total_chunks": 0,
            "duration_sec": round(duration, 2),
            "error": str(e),
            "error_type": type(e).__name__
        }
