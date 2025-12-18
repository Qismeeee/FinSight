"""
Admin-only RAG endpoints for document ingestion and management.
Protected by X-Admin-API-Key header.
"""

import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, Header, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.ingestion import get_ingestion_service, IngestionResult

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/rag", tags=["admin-rag"])


# Request/Response Models

class IngestDocsResponse(BaseModel):
    """Response for document ingestion."""
    total: int
    successful: int
    failed: int
    duration_sec: float
    results: List[Dict[str, Any]]


class DocumentListItem(BaseModel):
    """Document list item."""
    id: int
    external_id: str
    title: Optional[str] = None
    source_type: str
    status: str
    total_chunks: Optional[int] = None
    file_size: Optional[int] = None
    language: str = "vi"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class DocumentListResponse(BaseModel):
    """Response for document listing."""
    documents: List[DocumentListItem]
    total: int
    limit: int
    offset: int


class CrawlNewsRequest(BaseModel):
    """Request for news crawl trigger."""
    sources: List[str] = Field(
        default=["vnexpress", "cafef"],
        description="News sources to crawl"
    )


class CrawlNewsResponse(BaseModel):
    """Response for news crawl trigger."""
    job_id: str
    status: str
    sources: List[str]


class DeleteDocumentResponse(BaseModel):
    """Response for document deletion."""
    success: bool
    document_id: str
    message: str


def validate_admin_api_key(api_key: str) -> bool:
    """Validate the admin API key."""
    if not settings.ADMIN_API_KEY:
        logger.warning("ADMIN_API_KEY not configured - rejecting admin request")
        return False
    return api_key == settings.ADMIN_API_KEY


def require_admin_key(api_key: str = Header(..., alias="X-Admin-API-Key")) -> str:
    """Dependency to require and validate admin API key."""
    if not validate_admin_api_key(api_key):
        logger.warning("Invalid admin API key attempt")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing admin API key"
        )
    return api_key


@router.post("/ingest-docs", response_model=IngestDocsResponse)
async def ingest_docs(
    files: List[UploadFile] = File(...),
    source_type: str = Query(default="kb", description="Source type: kb, policy, course"),
    knowledge_base_id: Optional[str] = Query(default=None, description="Knowledge base ID"),
    api_key: str = Header(..., alias="X-Admin-API-Key")
):
    """
    Ingest uploaded documents into the RAG system.
    
    - Validates admin API key
    - Saves files to upload directory
    - Processes and indexes documents via ingestion service
    - Returns ingestion results
    """
    require_admin_key(api_key)
    
    logger.info(f"Admin ingest request: {len(files)} files, source_type={source_type}")
    
    upload_dir = Path(settings.UPLOAD_DIRECTORY)
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    ingestion_service = await get_ingestion_service()
    results = []
    successful = 0
    failed = 0
    start_time = datetime.utcnow()
    
    for file in files:
        if not file.filename:
            results.append({
                "success": False,
                "external_id": None,
                "error": "No filename provided"
            })
            failed += 1
            continue
        
        ext = Path(file.filename).suffix.lower()
        if ext not in settings.ALLOWED_EXTENSIONS:
            results.append({
                "success": False,
                "external_id": file.filename,
                "error": f"File extension '{ext}' not allowed. Allowed: {settings.ALLOWED_EXTENSIONS}"
            })
            failed += 1
            continue
        
        try:
            external_id = f"{source_type}_{uuid.uuid4().hex[:12]}"
            safe_filename = f"{external_id}{ext}"
            file_path = upload_dir / safe_filename
            
            content = await file.read()
            if len(content) > settings.MAX_FILE_SIZE:
                results.append({
                    "success": False,
                    "external_id": file.filename,
                    "error": f"File size exceeds limit ({settings.MAX_FILE_SIZE} bytes)"
                })
                failed += 1
                continue
            
            with open(file_path, "wb") as f:
                f.write(content)
            
            logger.info(f"Admin ingest: saved file {safe_filename}, ingesting...")
            
            metadata = {
                "original_filename": file.filename,
                "content_type": file.content_type,
                "uploaded_by": "admin",
                "upload_time": datetime.utcnow().isoformat(),
            }
            if knowledge_base_id:
                metadata["knowledge_base_id"] = knowledge_base_id
            
            result = await ingestion_service.ingest_document(
                file_path=str(file_path),
                external_id=external_id,
                source_type=source_type,
                title=file.filename,
                metadata=metadata
            )
            
            results.append(result.to_dict())
            if result.success:
                successful += 1
                logger.info(f"Admin ingest: successfully indexed {file.filename} as {external_id}")
            else:
                failed += 1
                logger.error(f"Admin ingest: failed to index {file.filename}: {result.error}")
                
        except Exception as e:
            logger.error(f"Admin ingest error for {file.filename}: {e}", exc_info=True)
            results.append({
                "success": False,
                "external_id": file.filename,
                "error": str(e)[:500]
            })
            failed += 1
    
    duration = (datetime.utcnow() - start_time).total_seconds()
    
    logger.info(f"Admin ingest completed: {successful}/{len(files)} successful, {duration:.2f}s")
    
    return IngestDocsResponse(
        total=len(files),
        successful=successful,
        failed=failed,
        duration_sec=round(duration, 2),
        results=results
    )


class CrawlNewsNowRequest(BaseModel):
    """Request for immediate news crawl."""
    sources: Optional[List[str]] = Field(
        default=None,
        description="News sources to crawl (null = all sources)"
    )
    max_articles: int = Field(default=50, ge=1, le=200)
    language: Optional[str] = Field(
        default=None,
        description="Filter by language: 'vi', 'en', or null for all"
    )


class CrawlNewsNowResponse(BaseModel):
    """Response for immediate news crawl."""
    success: bool
    duration_sec: float
    articles_fetched: int
    articles_ingested: int
    articles_skipped: int
    articles_failed: int
    errors: List[str] = []


@router.post("/crawl-news-now", response_model=CrawlNewsNowResponse)
async def crawl_news_now(
    request: CrawlNewsNowRequest,
    api_key: str = Header(..., alias="X-Admin-API-Key")
):
    """
    Run news crawl immediately (synchronous).
    
    - sources: list of source keys, or null for all
    - language: 'vi' for Vietnamese only, 'en' for international only, null for all
    - max_articles: max articles to process (default 50)
    """
    require_admin_key(api_key)
    
    from app.workers.news_crawler import NewsCrawlerWorker
    from app.core.news.rss_client import RSSClient
    
    # Determine sources to crawl
    sources = request.sources
    if sources is None and request.language:
        sources = RSSClient.get_sources_by_language(request.language)
    
    source_desc = f"{len(sources)} sources" if sources else "all sources"
    logger.info(f"Admin crawl-news-now: {source_desc}, max={request.max_articles}")
    
    try:
        worker = NewsCrawlerWorker(
            fetch_full_content=False,
            generate_summaries=False,
        )
        
        await worker.initialize()
        
        stats = await worker.run_crawl(
            sources=sources,
            max_articles=request.max_articles,
            skip_existing=True,
        )
        
        await worker.close()
        
        return CrawlNewsNowResponse(
            success=True,
            duration_sec=round(stats.duration_sec, 2),
            articles_fetched=stats.articles_fetched,
            articles_ingested=stats.articles_ingested,
            articles_skipped=stats.articles_skipped,
            articles_failed=stats.articles_failed,
            errors=stats.errors[:5],
        )
        
    except Exception as e:
        logger.error(f"Crawl-news-now failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Crawl failed: {str(e)}"
        )


@router.post("/crawl-news", response_model=CrawlNewsResponse)
async def trigger_news_crawl(
    request: CrawlNewsRequest,
    api_key: str = Header(..., alias="X-Admin-API-Key")
):
    """
    Trigger a news crawling job via RabbitMQ (async queue).
    
    Supported sources: vnexpress, cafef, vietstock, etc.
    """
    require_admin_key(api_key)
    
    logger.info(f"Admin triggering news crawl for sources: {request.sources}")
    
    job_id = str(uuid.uuid4())
    
    try:
        import aio_pika
        
        connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
        async with connection:
            channel = await connection.channel()
            
            queue = await channel.declare_queue("news_crawl_jobs", durable=True)
            
            import json
            message_body = json.dumps({
                "job_id": job_id,
                "sources": request.sources,
                "triggered_by": "admin",
                "triggered_at": datetime.utcnow().isoformat()
            })
            
            await channel.default_exchange.publish(
                aio_pika.Message(
                    body=message_body.encode(),
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT
                ),
                routing_key="news_crawl_jobs"
            )
            
            logger.info(f"Admin: queued news crawl job {job_id}")
            
            return CrawlNewsResponse(
                job_id=job_id,
                status="queued",
                sources=request.sources
            )
            
    except ImportError:
        logger.warning("aio_pika not installed, news crawl unavailable")
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="RabbitMQ integration not available. Install aio_pika."
        )
    except Exception as e:
        logger.error(f"Failed to queue news crawl job: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to trigger news crawl: {str(e)}"
        )


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    source_type: Optional[str] = Query(default=None, description="Filter by source type"),
    status: Optional[str] = Query(default=None, description="Filter by status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    api_key: str = Header(..., alias="X-Admin-API-Key")
):
    """
    List documents with optional filters.
    
    Filters:
    - source_type: kb, policy, course, news, etc.
    - status: processing, completed, failed
    """
    require_admin_key(api_key)
    
    logger.info(f"Admin list documents: source_type={source_type}, status={status}")
    
    ingestion_service = await get_ingestion_service()
    
    if not ingestion_service.vector_store or not ingestion_service.vector_store.pool:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vector store not available"
        )
    
    try:
        where_clauses = []
        params = []
        param_idx = 1
        
        if source_type:
            where_clauses.append(f"source_type = ${param_idx}")
            params.append(source_type)
            param_idx += 1
        
        if status:
            where_clauses.append(f"status = ${param_idx}")
            params.append(status)
            param_idx += 1
        
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        
        params.extend([limit, offset])
        
        query = f"""
            SELECT 
                id, external_id, title, source_type, status,
                total_chunks, file_size, language, created_at, updated_at
            FROM fin_ed.documents
            {where_sql}
            ORDER BY updated_at DESC
            LIMIT ${param_idx} OFFSET ${param_idx + 1}
        """
        
        count_query = f"""
            SELECT COUNT(*) as total
            FROM fin_ed.documents
            {where_sql}
        """
        
        async with ingestion_service.vector_store.pool.acquire() as conn:
            rows = await conn.fetch(query, *params)
            count_params = params[:-2] if where_clauses else []
            count_row = await conn.fetchrow(count_query, *count_params)
            total = count_row["total"]
        
        documents = [
            DocumentListItem(
                id=row["id"],
                external_id=row["external_id"],
                title=row["title"],
                source_type=row["source_type"],
                status=row["status"],
                total_chunks=row["total_chunks"],
                file_size=row["file_size"],
                language=row["language"] or "vi",
                created_at=row["created_at"],
                updated_at=row["updated_at"]
            )
            for row in rows
        ]
        
        return DocumentListResponse(
            documents=documents,
            total=total,
            limit=limit,
            offset=offset
        )
        
    except Exception as e:
        logger.error(f"Failed to list documents: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list documents: {str(e)}"
        )


@router.delete("/documents/{document_id}", response_model=DeleteDocumentResponse)
async def delete_document(
    document_id: str,
    api_key: str = Header(..., alias="X-Admin-API-Key")
):
    """
    Delete a document and its chunks.
    
    Args:
        document_id: The external_id of the document to delete
    """
    require_admin_key(api_key)
    
    logger.info(f"Admin delete document: {document_id}")
    
    ingestion_service = await get_ingestion_service()
    
    if not ingestion_service.vector_store or not ingestion_service.vector_store.pool:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vector store not available"
        )
    
    try:
        async with ingestion_service.vector_store.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, title FROM fin_ed.documents WHERE external_id = $1",
                document_id
            )
            
            if not row:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Document not found: {document_id}"
                )
            
            doc_internal_id = row["id"]
            doc_title = row["title"]
            
            await conn.execute(
                "DELETE FROM fin_ed.chunks WHERE document_id = $1",
                doc_internal_id
            )
            
            await conn.execute(
                "DELETE FROM fin_ed.documents WHERE id = $1",
                doc_internal_id
            )
            
            logger.info(f"Admin deleted document {document_id} (internal id={doc_internal_id}, title={doc_title})")
            
            return DeleteDocumentResponse(
                success=True,
                document_id=document_id,
                message=f"Document '{doc_title}' and its chunks deleted successfully"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete document {document_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete document: {str(e)}"
        )
