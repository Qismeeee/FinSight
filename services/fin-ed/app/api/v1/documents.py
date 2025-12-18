"""
Document management endpoints for Fin-Ed RAG service.
Uses unified fin_ed schema for all RAG document storage.

API Flow:
1. POST /upload → Create fin_ed.documents record with status='uploaded'
2. POST /{document_id}/analyze → Ingest via shared ingestion service → status='completed'
3. GET / → List all documents from fin_ed.documents

PERFORMANCE NOTES:
- Sync DB operations use sync def (not async) to avoid blocking event loop
- Ingestion has timeout protection
- Heavy operations are offloaded to thread pool
"""

import asyncio
import logging
import uuid
import os
import json
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime

from fastapi import (
    APIRouter,
    HTTPException,
    UploadFile,
    File,
    Depends,
    status,
    BackgroundTasks
)
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.core.config import settings
from app.core.database import get_db
from app.core.ingestion import ingest_single_document, IngestionResult

logger = logging.getLogger(__name__)

router = APIRouter()

# Ensure upload directory exists
os.makedirs(settings.UPLOAD_DIRECTORY, exist_ok=True)

# Ingestion timeout in seconds (5 minutes default)
INGESTION_TIMEOUT_SECONDS = int(os.getenv("INGESTION_TIMEOUT_SECONDS", "300"))


def _create_document_record(
    db: Session,
    external_id: str,
    title: str,
    file_path: str,
    file_type: str,
    file_size: int,
    original_filename: str
) -> int:
    """
    Create document record in fin_ed.documents using raw SQL.
    Returns the database ID.
    NOTE: Sync function - FastAPI runs in threadpool automatically
    """
    metadata = {
        "original_filename": original_filename,
        "uploaded_at": datetime.now().isoformat()
    }
    
    result = db.execute(
        text("""
            INSERT INTO fin_ed.documents (
                external_id, title, file_path, file_type, file_size,
                source_type, language, status, metadata, created_at, updated_at
            ) VALUES (
                :external_id, :title, :file_path, :file_type, :file_size,
                'upload_api', 'vi', 'uploaded',
                CAST(:metadata AS jsonb), NOW(), NOW()
            )
            RETURNING id
        """),
        {
            "external_id": external_id,
            "title": title,
            "file_path": file_path,
            "file_type": file_type,
            "file_size": file_size,
            "metadata": json.dumps(metadata)
        }
    )
    db.commit()
    row = result.fetchone()
    return row[0] if row else None


def _get_document_by_external_id(db: Session, external_id: str) -> Optional[Dict[str, Any]]:
    """
    Get document by external_id from fin_ed.documents.
    NOTE: Sync function - FastAPI runs in threadpool automatically
    """
    result = db.execute(
        text("""
            SELECT id, external_id, title, file_path, file_type, file_size,
                   status, error_message, total_chunks, total_tokens, 
                   metadata, created_at, updated_at, indexed_at
            FROM fin_ed.documents
            WHERE external_id = :external_id
        """),
        {"external_id": external_id}
    )
    row = result.fetchone()
    if not row:
        return None
    
    return {
        "id": row[0],
        "external_id": row[1],
        "title": row[2],
        "file_path": row[3],
        "file_type": row[4],
        "file_size": row[5],
        "status": row[6],
        "error_message": row[7],
        "total_chunks": row[8],
        "total_tokens": row[9],
        "metadata": row[10],
        "created_at": row[11],
        "updated_at": row[12],
        "indexed_at": row[13]
    }


def _update_document_status(
    db: Session,
    external_id: str,
    new_status: str,
    error_message: Optional[str] = None
):
    """
    Update document status in fin_ed.documents.
    NOTE: Sync function - FastAPI runs in threadpool automatically
    """
    db.execute(
        text("""
            UPDATE fin_ed.documents
            SET status = :status,
                error_message = :error_message,
                updated_at = NOW()
            WHERE external_id = :external_id
        """),
        {
            "external_id": external_id,
            "status": new_status,
            "error_message": error_message
        }
    )
    db.commit()


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Upload document for RAG analysis.
    
    - Validates file extension against ALLOWED_EXTENSIONS
    - Enforces MAX_FILE_SIZE limit
    - Saves to UPLOAD_DIRECTORY with unique filename
    - Creates Document record in fin_ed.documents table
    
    Returns: {"document_id": uuid_string, "status": "uploaded", "file_name": filename}
    """
    try:
        # Validate file extension
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in settings.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid file extension. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}"
            )
        
        # Read file content
        content = await file.read()
        file_size = len(content)
        
        # Validate file size
        if file_size > settings.MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File too large. Maximum size: {settings.MAX_FILE_SIZE / 1024 / 1024}MB"
            )
        
        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Empty file provided"
            )
        
        # Generate unique external_id (used as public document_id)
        external_id = str(uuid.uuid4())
        safe_filename = f"{external_id}{file_ext}"
        file_path = Path(settings.UPLOAD_DIRECTORY) / safe_filename
        
        # Save file (run in thread pool to avoid blocking)
        def _save_file():
            with open(file_path, "wb") as f:
                f.write(content)
        await asyncio.to_thread(_save_file)
        
        # Create document record in fin_ed.documents (sync, runs in threadpool via FastAPI)
        await asyncio.to_thread(
            _create_document_record,
            db,
            external_id,
            file.filename,
            str(file_path),
            file_ext.lstrip('.'),
            file_size,
            file.filename
        )
        
        logger.info(f"Document uploaded: {external_id} - {file.filename}")
        
        return {
            "document_id": external_id,
            "status": "uploaded",
            "file_name": file.filename
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload document"
        )


@router.get("")
async def get_documents(db: Session = Depends(get_db)):
    """
    List all documents from fin_ed.documents.
    
    Returns: [{"document_id": "uuid", "file_name": "document.pdf", "status": "completed", ...}]
    """
    try:
        result = db.execute(
            text("""
                SELECT external_id, title, file_type, file_size, 
                       status, total_chunks, metadata, created_at
                FROM fin_ed.documents
                ORDER BY created_at DESC
            """)
        )
        
        documents = []
        for row in result.fetchall():
            metadata = row[6] or {}
            if isinstance(metadata, str):
                import json
                try:
                    metadata = json.loads(metadata)
                except:
                    metadata = {}
            
            documents.append({
                "document_id": row[0],
                "file_name": metadata.get("original_filename", row[1]),
                "file_type": row[2],
                "file_size": row[3] or 0,
                "status": row[4],
                "total_chunks": row[5] or 0,
                "uploaded_at": row[7].isoformat() if row[7] else None
            })
        
        return documents
        
    except Exception as e:
        logger.error(f"Error retrieving documents: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve documents"
        )


@router.post("/{document_id}/analyze")
async def analyze_document(
    document_id: str,
    db: Session = Depends(get_db)
):
    """
    Analyze document using RAG engine.
    Uses shared ingestion service to process and index the document.
    
    Args:
        document_id: The external_id of the document (returned from /upload)
    
    Returns: {"analysis": "...", "extracted_data": {...}}
    
    NOTE: Has timeout protection (default 5 minutes) to prevent infinite loading.
    """
    try:
        logger.info(f"[analyze] Start document_id={document_id}")
        
        # Get document by external_id (sync call in threadpool)
        doc = await asyncio.to_thread(_get_document_by_external_id, db, document_id)
        
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        file_path = doc.get("file_path")
        if not file_path or not Path(file_path).exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document file not found"
            )
        
        # Check if already processed
        if doc.get("status") == "completed" and doc.get("total_chunks", 0) > 0:
            return {
                "analysis": f"Document already processed with {doc['total_chunks']} chunks",
                "extracted_data": {
                    "document_id": document_id,
                    "chunks_created": doc["total_chunks"],
                    "total_tokens": doc.get("total_tokens", 0),
                    "status": "completed",
                    "already_processed": True
                }
            }
        
        # Update status to processing (sync call in threadpool)
        await asyncio.to_thread(_update_document_status, db, document_id, "processing", None)
        logger.info(f"[analyze] Status updated to processing for {document_id}")
        
        # Get metadata for title
        metadata = doc.get("metadata") or {}
        if isinstance(metadata, str):
            try:
                metadata = json.loads(metadata)
            except json.JSONDecodeError:
                metadata = {}
        
        # Ingest document with TIMEOUT protection
        logger.info(f"[analyze] Starting ingestion with {INGESTION_TIMEOUT_SECONDS}s timeout")
        try:
            result: IngestionResult = await asyncio.wait_for(
                ingest_single_document(
                    file_path=file_path,
                    external_id=document_id,
                    source_type='upload_api',
                    title=doc.get("title") or metadata.get("original_filename"),
                    metadata=metadata
                ),
                timeout=INGESTION_TIMEOUT_SECONDS
            )
        except asyncio.TimeoutError:
            error_msg = f"Ingestion timed out after {INGESTION_TIMEOUT_SECONDS}s. Document may be too large or complex."
            logger.error(f"[analyze] {error_msg}")
            await asyncio.to_thread(_update_document_status, db, document_id, "failed", error_msg)
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail=error_msg
            )
        
        if result.success:
            analysis = f"Processed {result.total_chunks} text chunks from document"
            extracted_data = {
                "document_id": document_id,
                "chunks_created": result.total_chunks,
                "total_tokens": result.total_tokens,
                "processing_time": result.duration_sec,
                "content_changed": result.content_changed,
                "status": "completed"
            }
            
            logger.info(f"[analyze] Document analyzed: {document_id} - {result.total_chunks} chunks in {result.duration_sec:.2f}s")
            
            return {
                "analysis": analysis,
                "extracted_data": extracted_data
            }
        else:
            # Update status to failed (sync call in threadpool)
            await asyncio.to_thread(_update_document_status, db, document_id, "failed", result.error)
            
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Analysis failed: {result.error}"
            )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[analyze] Error: {e}", exc_info=True)
        
        # Try to update status to failed
        try:
            await asyncio.to_thread(_update_document_status, db, document_id, "failed", str(e)[:500])
        except Exception:
            pass
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to analyze document"
        )


@router.get("/{document_id}")
async def get_document(
    document_id: str,
    db: Session = Depends(get_db)
):
    """
    Get document details by document_id (external_id).
    """
    try:
        doc = await _get_document_by_external_id(db, document_id)
        
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        metadata = doc.get("metadata") or {}
        if isinstance(metadata, str):
            import json
            try:
                metadata = json.loads(metadata)
            except:
                metadata = {}
        
        return {
            "document_id": doc["external_id"],
            "title": doc["title"],
            "file_name": metadata.get("original_filename", doc["title"]),
            "file_type": doc["file_type"],
            "file_size": doc["file_size"] or 0,
            "status": doc["status"],
            "error_message": doc["error_message"],
            "total_chunks": doc["total_chunks"] or 0,
            "total_tokens": doc["total_tokens"] or 0,
            "created_at": doc["created_at"].isoformat() if doc["created_at"] else None,
            "indexed_at": doc["indexed_at"].isoformat() if doc["indexed_at"] else None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving document: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve document"
        )


@router.get("/{document_id}/download", name="download_document")
async def download_document(
    document_id: str,
    db: Session = Depends(get_db)
):
    """
    Download/view document file.
    Returns the file with proper MIME type for browser viewing.
    """
    import mimetypes
    from fastapi.responses import FileResponse
    
    try:
        doc = await _get_document_by_external_id(db, document_id)
        
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        file_path = doc.get("file_path")
        if not file_path or not Path(file_path).exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document file not found"
            )
        
        # Get MIME type
        mime_type, _ = mimetypes.guess_type(file_path)
        filename = Path(file_path).name
        
        # For PDFs, use inline disposition so browser opens viewer
        # For other files, use attachment for download
        if mime_type == "application/pdf":
            headers = {"Content-Disposition": f"inline; filename=\"{filename}\""}
        else:
            headers = {"Content-Disposition": f"attachment; filename=\"{filename}\""}
        
        return FileResponse(
            path=file_path,
            media_type=mime_type or "application/octet-stream",
            filename=filename,
            headers=headers
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error downloading document: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to download document"
        )


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    db: Session = Depends(get_db)
):
    """
    Delete document and its chunks from fin_ed schema.
    """
    try:
        doc = await _get_document_by_external_id(db, document_id)
        
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        # Delete from database (chunks will be cascade deleted)
        db.execute(
            text("DELETE FROM fin_ed.documents WHERE external_id = :external_id"),
            {"external_id": document_id}
        )
        db.commit()
        
        # Try to delete file
        file_path = doc.get("file_path")
        if file_path and Path(file_path).exists():
            try:
                Path(file_path).unlink()
            except Exception as e:
                logger.warning(f"Could not delete file {file_path}: {e}")
        
        logger.info(f"Document deleted: {document_id}")
        
        return {"message": "Document deleted successfully", "document_id": document_id}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting document: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete document"
        )
