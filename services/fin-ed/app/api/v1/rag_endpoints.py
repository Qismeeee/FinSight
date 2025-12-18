"""
RAG REST and WebSocket endpoints for financial education queries and document ingestion.
Provides query processing, document ingestion, and real-time streaming capabilities.
"""

import logging
import uuid
import time
import shutil
from typing import List, Dict, Any
from pathlib import Path
from datetime import datetime

from fastapi import (
    APIRouter,
    HTTPException,
    UploadFile,
    File,
    WebSocket,
    WebSocketDisconnect,
    Query as QueryParam,
    status
)
from celery.result import AsyncResult

from app.schemas.education import EducationQuery, EducationResponse, ErrorResponse
from app.core.rag_engine_production import production_rag_engine
from app.core.celery_app import celery_app
from app.core.tasks.ingestion import ingest_pdfs
from app.core.websocket import WebSocketStreamer
from app.core.metrics.rag_metrics_collector import log_rag_query_metrics

logger = logging.getLogger(__name__)

router = APIRouter()

# Configuration
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
ALLOWED_EXTENSIONS = {".pdf"}


# ==================== REST Endpoints ====================

@router.post(
    "/query",
    response_model=EducationResponse,
    summary="Query RAG system",
    description="Submit a financial education question and receive an AI-generated answer with citations",
    responses={
        200: {
            "description": "Successful response with answer and citations",
            "content": {
                "application/json": {
                    "example": {
                        "answer": "An IRA (Individual Retirement Account) is a tax-advantaged retirement savings account...",
                        "citations": [
                            {
                                "id": "1",
                                "title": "IRA Basics Guide",
                                "author": "Financial Education Document",
                                "source": "retirement_planning.pdf",
                                "relevance_score": 0.89
                            }
                        ],
                        "confidence_score": 0.85,
                        "related_topics": ["401k basics", "retirement planning", "tax-advantaged accounts"],
                        "session_id": "550e8400-e29b-41d4-a716-446655440000",
                        "response_time_ms": 1234
                    }
                }
            }
        },
        400: {"model": ErrorResponse, "description": "Invalid request"},
        500: {"model": ErrorResponse, "description": "Internal server error"}
    }
)
async def query_rag(request: EducationQuery) -> EducationResponse:
    """
    Process a financial education query using RAG.
    
    **Request Body:**
    - question: User's question (5-500 characters)
    - context: Optional contextual information
    - session_id: Optional session identifier for tracking
    
    **Response:**
    - answer: Generated answer based on knowledge base
    - citations: Source documents with relevance scores
    - confidence_score: Model confidence (0-1)
    - related_topics: Suggested related topics
    - response_time_ms: Processing time in milliseconds
    """
    request_id = str(uuid.uuid4())
    logger.info(f"[{request_id}] Processing query: {request.question[:100]}")
    
    try:
        # Validate RAG engine is initialized
        if not production_rag_engine.is_initialized:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RAG engine not initialized. Please try again later."
            )
        
        # Process query
        response = await production_rag_engine.query(request)
        
        # Log metrics asynchronously (don't block response)
        try:
            retrieval_stats = getattr(response, 'retrieval_stats', None) or {}
            await log_rag_query_metrics(
                query=request.question,
                response=response,
                retrieval_stats=retrieval_stats,
                category=None,  # Can be extracted from query if needed
                user_id=str(request.user_id) if hasattr(request, 'user_id') and request.user_id else None,
                session_id=request.session_id,
            )
        except Exception as e:
            logger.warning(f"[{request_id}] Failed to log metrics: {e}")
        
        logger.info(f"[{request_id}] Query processed successfully in {response.response_time_ms}ms")
        return response
        
    except HTTPException:
        raise
    except ValueError as e:
        logger.error(f"[{request_id}] Validation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"[{request_id}] Query processing error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while processing your query. Please try again."
        )


@router.post(
    "/ingest",
    summary="Ingest PDF documents",
    description="Upload PDF files for processing and indexing into the vector store (async via Celery)",
    responses={
        200: {
            "description": "Files queued for processing",
            "content": {
                "application/json": {
                    "example": {
                        "task_id": "550e8400-e29b-41d4-a716-446655440000",
                        "status": "queued",
                        "file_count": 3,
                        "message": "Files queued for processing"
                    }
                }
            }
        },
        400: {"model": ErrorResponse, "description": "Invalid files or file validation failed"},
        500: {"model": ErrorResponse, "description": "Internal server error"}
    }
)
async def ingest_documents(
    files: List[UploadFile] = File(..., description="PDF files to ingest (max 50MB each)")
) -> Dict[str, Any]:
    """
    Upload and ingest PDF documents into the RAG system.
    
    **Process:**
    1. Validates file types and sizes
    2. Saves files to temporary directory
    3. Queues Celery task for processing
    4. Returns task ID for status tracking
    
    **Limitations:**
    - Only PDF files accepted
    - Maximum file size: 50MB per file
    - Files are processed asynchronously
    """
    request_id = str(uuid.uuid4())
    logger.info(f"[{request_id}] Ingestion request: {len(files)} files")
    
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No files provided"
        )
    
    saved_files = []
    temp_dir = UPLOAD_DIR / request_id
    
    try:
        # Create temporary directory for this request
        temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Validate and save files
        for file in files:
            # Validate file extension
            file_ext = Path(file.filename).suffix.lower()
            if file_ext not in ALLOWED_EXTENSIONS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid file type: {file.filename}. Only PDF files are allowed."
                )
            
            # Read file content
            content = await file.read()
            file_size = len(content)
            
            # Validate file size
            if file_size > MAX_FILE_SIZE:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"File too large: {file.filename} ({file_size / 1024 / 1024:.2f}MB). Maximum size is 50MB."
                )
            
            if file_size == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Empty file: {file.filename}"
                )
            
            # Sanitize filename
            safe_filename = "".join(c for c in file.filename if c.isalnum() or c in "._- ")
            file_path = temp_dir / safe_filename
            
            # Save file
            with open(file_path, "wb") as f:
                f.write(content)
            
            saved_files.append(str(file_path))
            logger.info(f"[{request_id}] Saved: {safe_filename} ({file_size / 1024:.2f}KB)")
        
        # Queue Celery task
        logger.info(f"[{request_id}] Queueing Celery task for {len(saved_files)} files")
        task = ingest_pdfs.delay(saved_files)
        
        logger.info(f"[{request_id}] Task queued: {task.id}")
        
        return {
            "task_id": task.id,
            "status": "queued",
            "file_count": len(saved_files),
            "message": f"{len(saved_files)} file(s) queued for processing"
        }
        
    except HTTPException:
        # Cleanup on validation error
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)
        raise
        
    except Exception as e:
        # Cleanup on error
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)
        
        logger.error(f"[{request_id}] Ingestion error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process files. Please try again."
        )


@router.get(
    "/ingest/status/{task_id}",
    summary="Check ingestion task status",
    description="Check the status of a document ingestion task",
    responses={
        200: {
            "description": "Task status information",
            "content": {
                "application/json": {
                    "example": {
                        "task_id": "550e8400-e29b-41d4-a716-446655440000",
                        "status": "SUCCESS",
                        "result": {
                            "status": "success",
                            "total_files": 3,
                            "successful_files": 3,
                            "failed_files": 0,
                            "total_chunks": 245,
                            "duration_sec": 12.5
                        }
                    }
                }
            }
        },
        404: {"model": ErrorResponse, "description": "Task not found"}
    }
)
async def get_ingestion_status(task_id: str) -> Dict[str, Any]:
    """
    Get the status of a document ingestion task.
    
    **Possible statuses:**
    - PENDING: Task is waiting to be executed
    - PROCESSING: Task is currently running
    - SUCCESS: Task completed successfully
    - FAILURE: Task failed
    - REVOKED: Task was cancelled
    
    **Args:**
        task_id: The Celery task ID returned from the ingest endpoint
    
    **Returns:**
        Task status and result (if completed)
    """
    try:
        task = AsyncResult(task_id, app=celery_app)
        
        response = {
            "task_id": task_id,
            "status": task.status,
        }
        
        # Add result or error info based on status
        if task.status == "SUCCESS":
            response["result"] = task.result
        elif task.status == "FAILURE":
            response["error"] = str(task.result)
        elif task.status == "PROCESSING":
            # Include progress if available
            if task.info:
                response["progress"] = task.info
        
        return response
        
    except Exception as e:
        logger.error(f"Error fetching task status for {task_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task not found: {task_id}"
        )


@router.get(
    "/stats",
    summary="Get RAG engine statistics",
    description="Retrieve comprehensive statistics about the RAG engine and vector store",
    responses={
        200: {
            "description": "RAG engine statistics",
            "content": {
                "application/json": {
                    "example": {
                        "status": "initialized",
                        "vector_store": {
                            "total_documents": 1250,
                            "total_chunks": 15623,
                            "index_size_mb": 234.5
                        },
                        "components": {
                            "vector_store": "ChromaDB + FAISS hybrid",
                            "document_processor": "PyMuPDF with semantic chunking",
                            "retriever": "Cross-encoder reranking (MS-MARCO)"
                        }
                    }
                }
            }
        }
    }
)
async def get_rag_stats() -> Dict[str, Any]:
    """
    Get comprehensive RAG engine statistics.
    
    **Returns:**
    - Initialization status
    - Vector store metrics
    - Component information
    - Performance targets
    """
    try:
        stats = await production_rag_engine.get_engine_stats()
        return stats
    except Exception as e:
        logger.error(f"Error fetching RAG stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve statistics"
        )


@router.get(
    "/health",
    summary="Health check",
    description="Check the health status of RAG engine components",
    responses={
        200: {
            "description": "Health status",
            "content": {
                "application/json": {
                    "example": {
                        "status": "healthy",
                        "timestamp": 1642598400.0,
                        "components": {
                            "vector_store": {
                                "status": "healthy",
                                "documents": 1250
                            },
                            "retriever": {
                                "status": "healthy",
                                "reranker_loaded": True
                            }
                        }
                    }
                }
            }
        }
    }
)
async def health_check() -> Dict[str, Any]:
    """
    Perform health check on RAG engine components.
    
    **Returns:**
    - Overall health status
    - Component-level health checks
    - Timestamp
    """
    try:
        health = await production_rag_engine.health_check()
        return health
    except Exception as e:
        logger.error(f"Health check error: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": time.time()
        }


# ==================== WebSocket Endpoint ====================

@router.websocket("/ws/query")
async def websocket_query(websocket: WebSocket):
    """
    WebSocket endpoint for streaming RAG queries.
    
    **Protocol:**
    
    1. Client connects and sends query:
    ```json
    {
        "question": "What is an IRA?",
        "session_id": "optional-session-id",
        "top_k": 5
    }
    ```
    
    2. Server streams messages:
    ```json
    {"type": "status", "message": "Retrieving relevant documents..."}
    {"type": "retrieval", "results_count": 5, "confidence": 0.85}
    {"type": "status", "message": "Generating answer..."}
    {"type": "chunk", "delta": "An IRA ", "progress": 10}
    {"type": "chunk", "delta": "is a ", "progress": 20}
    ...
    {"type": "final", "answer": "...", "citations": [...], "confidence": 0.85}
    ```
    
    3. On error:
    ```json
    {"type": "error", "message": "Error description", "error_code": "ERROR_CODE"}
    ```
    
    **Features:**
    - Real-time streaming of answers
    - Progress updates
    - Citation delivery
    - Automatic timeout (60 seconds)
    """
    await websocket.accept()
    logger.info(f"WebSocket connection established: {websocket.client}")
    
    try:
        # Receive query with timeout
        try:
            data = await asyncio.wait_for(
                websocket.receive_json(),
                timeout=60.0
            )
        except asyncio.TimeoutError:
            await websocket.send_json({
                "type": "error",
                "message": "Connection timeout. No query received.",
                "error_code": "TIMEOUT"
            })
            await websocket.close()
            return
        
        # Validate query
        if not isinstance(data, dict) or "question" not in data:
            await websocket.send_json({
                "type": "error",
                "message": "Invalid request format. 'question' field is required.",
                "error_code": "INVALID_REQUEST"
            })
            await websocket.close()
            return
        
        # Create query object
        query = EducationQuery(
            question=data["question"],
            session_id=data.get("session_id"),
            context=data.get("context")
        )
        
        # Validate RAG engine
        if not production_rag_engine.is_initialized:
            await websocket.send_json({
                "type": "error",
                "message": "RAG engine not initialized. Please try again later.",
                "error_code": "SERVICE_UNAVAILABLE"
            })
            await websocket.close()
            return
        
        # Stream response
        await WebSocketStreamer.stream_rag_response(websocket, query, production_rag_engine)
        
        # Close connection gracefully
        await websocket.close()
        
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {websocket.client}")
    
    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
        try:
            await websocket.send_json({
                "type": "error",
                "message": "An internal error occurred.",
                "error_code": "INTERNAL_ERROR"
            })
            await websocket.close()
        except:
            pass  # Connection might already be closed


# Import asyncio for WebSocket timeout handling
import asyncio
