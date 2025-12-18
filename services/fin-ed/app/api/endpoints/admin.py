from fastapi import APIRouter, HTTPException, Depends, Security, BackgroundTasks
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from datetime import datetime
from pathlib import Path
import uuid
import os
import logging

from app.core.database import get_db
from app.core.config import settings
from app.schemas.education import ContentCreate, EducationalContent
from app.models.models import EducationalContent as ContentModel
from app.core.rag_engine import rag_engine

logger = logging.getLogger(__name__)
router = APIRouter()
security = HTTPBearer()


def verify_admin_token(credentials: HTTPAuthorizationCredentials = Security(security)):
    """
    Verify admin access token using environment variable.
    Token must be set via ADMIN_API_KEY environment variable.
    """
    if not settings.ADMIN_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="Admin API not configured. Set ADMIN_API_KEY environment variable."
        )
    
    if not credentials or credentials.credentials != settings.ADMIN_API_KEY:
        raise HTTPException(status_code=403, detail="Invalid admin credentials")
    
    return credentials

@router.post("/content", response_model=EducationalContent)
async def add_content(
    content: ContentCreate,
    db: Session = Depends(get_db),
    token: HTTPAuthorizationCredentials = Depends(verify_admin_token)
):
    """Add new educational content (admin only)"""
    try:
        # Create new content entry
        new_content = ContentModel(
            id=str(uuid.uuid4()),
            title=content.title,
            content=content.content,
            summary=content.content[:200] + "..." if len(content.content) > 200 else content.content,
            category=content.category,
            author=content.author or "FinSight Admin",
            source_citation=content.source_citation,
            publication_date=datetime.fromisoformat(content.publication_date) if content.publication_date else None,
            external_url=content.external_url,
            is_verified=True,  # Admin content is automatically verified
        )
        
        db.add(new_content)
        db.commit()
        db.refresh(new_content)
        
        return EducationalContent(
            id=str(new_content.id),
            title=new_content.title,
            category=new_content.category,
            summary=new_content.summary,
            author=new_content.author,
            source_citation=new_content.source_citation,
            publication_date=new_content.publication_date.isoformat() if new_content.publication_date else None,
            is_verified=new_content.is_verified,
            created_at=new_content.created_at
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/ingest-directory")
async def ingest_directory(
    directory: str = "/app/uploads/docs",
    background_tasks: BackgroundTasks = None,
    token: HTTPAuthorizationCredentials = Depends(verify_admin_token)
):
    """
    Ingest all PDF documents from a directory into RAG.
    Default: /app/uploads/docs (mounted from uploads/docs)
    """
    try:
        # Ensure RAG engine is initialized
        if not rag_engine.is_initialized:
            await rag_engine.initialize()
        
        # Find all PDF files recursively
        base_path = Path(directory)
        if not base_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Directory not found: {directory}"
            )
        
        pdf_files = list(base_path.rglob("*.pdf"))
        
        if not pdf_files:
            return {
                "status": "no_files",
                "message": f"No PDF files found in {directory}",
                "directory": str(directory)
            }
        
        # Convert to string paths
        file_paths = [str(f) for f in pdf_files]
        
        logger.info(f"Found {len(file_paths)} PDF files to ingest")
        
        # Ingest documents
        ingestion_stats = await rag_engine.ingest_documents(
            file_paths=file_paths,
            batch_size=25
        )
        
        return {
            "status": "success",
            "message": f"Ingested {len(file_paths)} PDF files",
            "directory": str(directory),
            "stats": ingestion_stats
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error ingesting directory: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/rag-stats")
async def get_rag_stats(
    token: HTTPAuthorizationCredentials = Depends(verify_admin_token)
):
    """Get RAG engine statistics"""
    try:
        if not rag_engine.is_initialized:
            return {"status": "not_initialized"}
        
        stats = await rag_engine.get_engine_stats()
        health = await rag_engine.health_check()
        
        return {
            "engine_stats": stats,
            "health": health
        }
    except Exception as e:
        logger.error(f"Error getting RAG stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/clear-rag")
async def clear_rag_index(
    token: HTTPAuthorizationCredentials = Depends(verify_admin_token)
):
    """Clear all documents from RAG index (admin only)"""
    try:
        if not rag_engine.is_initialized:
            await rag_engine.initialize()
        
        # Clear vector store
        await rag_engine.vector_store.clear()
        
        return {
            "status": "success",
            "message": "RAG index cleared"
        }
    except Exception as e:
        logger.error(f"Error clearing RAG: {e}")
        raise HTTPException(status_code=500, detail=str(e))