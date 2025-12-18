from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import json
import time
from typing import AsyncGenerator
from pathlib import Path
import uuid
import logging

from app.core.database import get_db
from app.schemas.education import EducationQuery, EducationResponse
from app.core.rag_engine import rag_engine
from app.models.models import QueryLog

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("", response_model=EducationResponse)
async def ask_question(
    query: EducationQuery,
    request: Request,
    db: Session = Depends(get_db)
):
    """Ask financial education question using production RAG pipeline"""
    try:
        # Ensure RAG engine is initialized
        if not rag_engine.is_initialized:
            logger.info("Initializing RAG engine...")
            await rag_engine.initialize()
        
        # Process query through RAG pipeline
        response = await rag_engine.query(query)
        
        # Log the query for analytics
        try:
            log_entry = QueryLog(
                session_id=response.session_id,
                question=query.question,
                answer=response.answer,
                confidence_score=response.confidence_score,
                response_time_ms=response.response_time_ms,
                citations_count=len(response.citations)
            )
            db.add(log_entry)
            db.commit()
        except Exception as log_error:
            logger.warning(f"Failed to log query: {log_error}")
        
        return response
        
    except Exception as e:
        logger.error(f"Error processing education query: {e}")
        raise HTTPException(status_code=500, detail="Failed to process your question. Please try again.")

@router.post("/stream")
async def ask_question_stream(
    query: EducationQuery,
    request: Request
):
    """Ask question with streaming response for real-time user experience"""
    try:
        # Ensure RAG engine is initialized
        if not rag_engine.is_initialized:
            await rag_engine.initialize()
        
        async def generate_stream() -> AsyncGenerator[str, None]:
            async for chunk in rag_engine.stream_query(query):
                yield chunk
        
        return StreamingResponse(
            generate_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "*"
            }
        )
        
    except Exception as e:
        logger.error(f"Error in streaming query: {e}")
        raise HTTPException(status_code=500, detail="Failed to stream response")

@router.get("/health")
async def health_check():
    """Health check endpoint for RAG engine"""
    try:
        health_status = await rag_engine.health_check()
        return health_status
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": time.time()
        }

@router.get("/stats")
async def get_engine_stats():
    """Get comprehensive RAG engine statistics"""
    try:
        stats = await rag_engine.get_engine_stats()
        return stats
    except Exception as e:
        logger.error(f"Failed to get engine stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve engine statistics")

@router.post("/ingest")
async def ingest_documents(
    request: Request,
    file_paths: list[str],
    batch_size: int = 50
):
    """
    Ingest documents into RAG pipeline.
    
    For operational use - typically called during deployment or content updates.
    """
    try:
        # Ensure RAG engine is initialized
        if not rag_engine.is_initialized:
            await rag_engine.initialize()
        
        # Validate file paths
        valid_paths = []
        for path in file_paths:
            if Path(path).exists() and Path(path).suffix.lower() == '.pdf':
                valid_paths.append(path)
            else:
                logger.warning(f"Invalid or non-existent file: {path}")
        
        if not valid_paths:
            raise HTTPException(status_code=400, detail="No valid PDF files provided")
        
        # Ingest documents
        ingestion_stats = await rag_engine.ingest_documents(
            file_paths=valid_paths,
            batch_size=batch_size
        )
        
        return {
            "status": "success",
            "message": f"Ingested {len(valid_paths)} files",
            "stats": ingestion_stats
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error ingesting documents: {e}")
        raise HTTPException(status_code=500, detail="Failed to ingest documents")