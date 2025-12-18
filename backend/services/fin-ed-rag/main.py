"""
Financial Education RAG Service - Main API
Port: 8007
Fixes all chatbot issues: citations, personalization, PDF support, formatting.
"""
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from fastapi import FastAPI, HTTPException, Depends, File, UploadFile, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import select, update, func
from typing import Optional, List
import uuid
from datetime import datetime, timedelta
import time
import json

from shared.config import settings
from shared.database.models import (
    Base, User, UserProfile, ChatSession, EducationQuery,
    QueryCitation, QueryFeedback, EducationalContent, UserDocument,
    EducationTopic, ContentCategory, IncomeLevel, InvestmentExperience
)
from shared.ai.rag_pipeline import RAGPipeline
from shared.ai.document_processor import DocumentIndexer, DocumentValidator, PDFProcessor

from pydantic import BaseModel, Field, validator
from enum import Enum


# ====================== Pydantic Models ======================

class UserContextModel(BaseModel):
    """User context for personalized responses."""
    age: Optional[int] = Field(None, ge=18, le=100)
    income_level: Optional[IncomeLevel] = None
    investment_experience: Optional[InvestmentExperience] = None


class EducationQueryRequest(BaseModel):
    """Education query request matching OpenAPI spec."""
    question: str = Field(..., min_length=5, max_length=500)
    context: Optional[UserContextModel] = None
    session_id: Optional[str] = None


class CitationResponse(BaseModel):
    """Citation response with all required fields."""
    id: str
    title: str
    author: Optional[str]
    source: str
    url: Optional[str]
    publication_date: Optional[str]  # ISO format
    relevance_score: float


class EducationResponseModel(BaseModel):
    """Education response matching OpenAPI spec."""
    answer: str
    citations: List[CitationResponse]
    confidence_score: float
    related_topics: List[str]
    session_id: str
    response_time_ms: int


class EducationFeedbackRequest(BaseModel):
    """Feedback request matching OpenAPI spec."""
    session_id: str
    rating: int = Field(..., ge=1, le=5)
    helpful: Optional[bool] = None
    accuracy_rating: Optional[int] = Field(None, ge=1, le=5)
    citation_quality: Optional[int] = Field(None, ge=1, le=5)
    comments: Optional[str] = Field(None, max_length=1000)


class EducationalContentResponse(BaseModel):
    """Educational content response."""
    id: str
    title: str
    category: str
    summary: Optional[str]
    author: Optional[str]
    source_citation: str
    publication_date: Optional[str]
    is_verified: bool
    created_at: str


class ContentCreateRequest(BaseModel):
    """Content creation request (admin only)."""
    title: str = Field(..., min_length=5, max_length=200)
    content: str = Field(..., min_length=100)
    category: ContentCategory
    source_citation: str
    author: Optional[str] = None
    publication_date: Optional[str] = None
    external_url: Optional[str] = None


class ErrorResponse(BaseModel):
    """Error response."""
    error: str
    message: str
    details: Optional[dict] = None


# ====================== FastAPI App ======================

app = FastAPI(
    title="FinSight Financial Education RAG Service",
    description="Production-ready RAG-powered financial education Q&A with citations",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ====================== Database Setup ======================

engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)


async def get_db():
    """Database session dependency."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


# ====================== Service Initialization ======================

rag_pipeline = RAGPipeline()
document_indexer = DocumentIndexer(rag_pipeline)
document_validator = DocumentValidator()


# ====================== Helper Functions ======================

async def get_or_create_session(
    session_id: Optional[str],
    user_id: Optional[str],
    db: AsyncSession
) -> ChatSession:
    """Get existing session or create new one."""
    if session_id:
        # Try to get existing session
        result = await db.execute(
            select(ChatSession).where(ChatSession.session_token == session_id)
        )
        chat_session = result.scalar_one_or_none()

        if chat_session:
            # Update last activity
            chat_session.last_activity_at = datetime.utcnow()
            await db.commit()
            return chat_session

    # Create new session
    new_session = ChatSession(
        user_id=uuid.UUID(user_id) if user_id else None,
        session_token=str(uuid.uuid4()),
        is_active=True
    )
    db.add(new_session)
    await db.commit()
    await db.refresh(new_session)

    return new_session


async def get_user_context(user_id: Optional[str], db: AsyncSession) -> Optional[dict]:
    """Get user context from profile for personalization."""
    if not user_id:
        return None

    result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == uuid.UUID(user_id))
    )
    profile = result.scalar_one_or_none()

    if not profile:
        return None

    return {
        "age": profile.age,
        "income_level": profile.income_level.value if profile.income_level else None,
        "investment_experience": profile.investment_experience.value if profile.investment_experience else None,
        "financial_goals": profile.financial_goals,
        "risk_tolerance": profile.risk_tolerance
    }


async def save_query_with_citations(
    session: ChatSession,
    query: str,
    rag_response,
    user_context: Optional[dict],
    db: AsyncSession
) -> EducationQuery:
    """Save query, response, and citations to database."""
    # Create query record
    db_query = EducationQuery(
        session_id=session.id,
        question=query,
        answer=rag_response.answer,
        formatted_answer=rag_response.formatted_answer,
        confidence_score=rag_response.confidence_score,
        related_topics=rag_response.related_topics,
        response_time_ms=rag_response.total_time_ms,
        retrieval_time_ms=rag_response.retrieval_time_ms,
        generation_time_ms=rag_response.generation_time_ms,
        user_age=user_context.get("age") if user_context else None,
        user_income_level=user_context.get("income_level") if user_context else None,
        user_investment_experience=user_context.get("investment_experience") if user_context else None,
    )
    db.add(db_query)
    await db.flush()

    # Create citation records - CRITICAL FOR FIXING MISSING CITATIONS
    for idx, citation in enumerate(rag_response.citations, 1):
        db_citation = QueryCitation(
            query_id=db_query.id,
            content_id=uuid.UUID(citation.content_id) if citation.content_id else None,
            title=citation.title,
            author=citation.author,
            source=citation.source,
            url=citation.url,
            publication_date=citation.publication_date,
            relevance_score=citation.relevance_score,
            chunk_text=citation.chunk_text,
            chunk_index=citation.chunk_index,
            citation_order=idx
        )
        db.add(db_citation)

    # Update session query count
    session.query_count += 1
    session.last_activity_at = datetime.utcnow()

    await db.commit()
    await db.refresh(db_query)

    return db_query


# ====================== API Endpoints ======================

@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "service": "Financial Education RAG Service",
        "status": "healthy",
        "version": "1.0.0",
        "features": {
            "citation_tracking": settings.enable_citation_tracking,
            "pdf_processing": settings.enable_pdf_processing,
            "user_personalization": settings.enable_user_personalization,
            "streaming": settings.enable_streaming_responses,
            "chart_generation": settings.enable_chart_generation
        }
    }


@app.post("/education/ask", response_model=EducationResponseModel)
async def ask_question(
    request: EducationQueryRequest,
    user_id: Optional[str] = None,  # From JWT in production
    db: AsyncSession = Depends(get_db)
):
    """
    Ask financial education question with RAG.
    Returns answer with proper citations - FIXES MISSING CITATIONS ISSUE.
    """
    start_time = time.time()

    try:
        # 1. Get or create session
        chat_session = await get_or_create_session(request.session_id, user_id, db)

        # 2. Get user context for personalization
        user_context = None
        if request.context:
            user_context = request.context.dict(exclude_none=True)
        elif user_id and settings.enable_user_personalization:
            user_context = await get_user_context(user_id, db)

        # 3. Execute RAG query with citation tracking
        rag_response = await rag_pipeline.query(
            question=request.question,
            user_context=user_context,
            filters=None  # Can add category filters if needed
        )

        # 4. Save query and citations to database
        await save_query_with_citations(
            chat_session, request.question, rag_response, user_context, db
        )

        # 5. Format response
        citations = [
            CitationResponse(
                id=citation.id,
                title=citation.title,
                author=citation.author,
                source=citation.source,
                url=citation.url,
                publication_date=citation.publication_date.isoformat() if citation.publication_date else None,
                relevance_score=citation.relevance_score
            )
            for citation in rag_response.citations
        ]

        response_time = int((time.time() - start_time) * 1000)

        return EducationResponseModel(
            answer=rag_response.formatted_answer,  # Use formatted answer with citation markers
            citations=citations,
            confidence_score=rag_response.confidence_score,
            related_topics=rag_response.related_topics,
            session_id=chat_session.session_token,
            response_time_ms=response_time
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={"error": "query_failed", "message": str(e)}
        )


@app.post("/education/ask/stream")
async def ask_question_streaming(
    request: EducationQueryRequest,
    user_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Ask question with streaming response.
    Citations are sent at the end of the stream.
    """

    async def generate_stream():
        """Generate SSE stream with answer and citations."""
        try:
            # 1. Get or create session
            chat_session = await get_or_create_session(request.session_id, user_id, db)

            # 2. Get user context
            user_context = None
            if request.context:
                user_context = request.context.dict(exclude_none=True)
            elif user_id and settings.enable_user_personalization:
                user_context = await get_user_context(user_id, db)

            # 3. Stream RAG response
            async for chunk in rag_pipeline.query_streaming(
                question=request.question,
                user_context=user_context,
                filters=None
            ):
                # Send as Server-Sent Events
                data = json.dumps(chunk)
                yield f"data: {data}\n\n"

            # Send session ID at the end
            yield f"data: {json.dumps({'type': 'session_id', 'content': chat_session.session_token})}\n\n"

        except Exception as e:
            error_data = json.dumps({
                "type": "error",
                "content": str(e)
            })
            yield f"data: {error_data}\n\n"

    return StreamingResponse(
        generate_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@app.post("/education/feedback")
async def submit_feedback(
    request: EducationFeedbackRequest,
    db: AsyncSession = Depends(get_db)
):
    """Submit feedback on education response quality."""
    try:
        # 1. Get the session
        result = await db.execute(
            select(ChatSession).where(ChatSession.session_token == request.session_id)
        )
        chat_session = result.scalar_one_or_none()

        if not chat_session:
            raise HTTPException(status_code=404, detail="Session not found")

        # 2. Get the latest query from this session
        result = await db.execute(
            select(EducationQuery)
            .where(EducationQuery.session_id == chat_session.id)
            .order_by(EducationQuery.created_at.desc())
            .limit(1)
        )
        query = result.scalar_one_or_none()

        if not query:
            raise HTTPException(status_code=404, detail="No queries found for this session")

        # 3. Create feedback record
        feedback = QueryFeedback(
            query_id=query.id,
            user_id=chat_session.user_id,
            overall_rating=request.rating,
            helpful=request.helpful,
            accuracy_rating=request.accuracy_rating,
            citation_quality=request.citation_quality,
            comments=request.comments
        )
        db.add(feedback)
        await db.commit()

        return {"message": "Feedback submitted for model improvement"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/education/content")
async def browse_content(
    category: Optional[ContentCategory] = None,
    search: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db)
):
    """Browse financial education content."""
    try:
        # Build query
        query = select(EducationalContent)

        if category:
            query = query.where(EducationalContent.category == category)

        if search:
            query = query.where(
                EducationalContent.title.ilike(f"%{search}%") |
                EducationalContent.summary.ilike(f"%{search}%")
            )

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar()

        # Get paginated results
        query = query.order_by(EducationalContent.created_at.desc())
        query = query.offset(offset).limit(limit)

        result = await db.execute(query)
        contents = result.scalars().all()

        # Format response
        content_list = [
            EducationalContentResponse(
                id=str(content.id),
                title=content.title,
                category=content.category.value,
                summary=content.summary,
                author=content.author,
                source_citation=content.source_citation,
                publication_date=content.publication_date.isoformat() if content.publication_date else None,
                is_verified=content.is_verified,
                created_at=content.created_at.isoformat()
            )
            for content in contents
        ]

        return {
            "content": content_list,
            "total": total,
            "has_more": (offset + limit) < total
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/education/content/{content_id}")
async def get_content_detail(
    content_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get specific educational content detail."""
    try:
        result = await db.execute(
            select(EducationalContent).where(EducationalContent.id == uuid.UUID(content_id))
        )
        content = result.scalar_one_or_none()

        if not content:
            raise HTTPException(status_code=404, detail="Content not found")

        # Increment view count
        content.view_count += 1
        await db.commit()

        # Get related content (simplified)
        related_result = await db.execute(
            select(EducationalContent)
            .where(EducationalContent.category == content.category)
            .where(EducationalContent.id != content.id)
            .limit(5)
        )
        related = related_result.scalars().all()

        return {
            "id": str(content.id),
            "title": content.title,
            "category": content.category.value,
            "summary": content.summary,
            "content": content.content,
            "author": content.author,
            "source_citation": content.source_citation,
            "publication_date": content.publication_date.isoformat() if content.publication_date else None,
            "is_verified": content.is_verified,
            "view_count": content.view_count,
            "average_rating": content.average_rating,
            "created_at": content.created_at.isoformat(),
            "related_content": [
                {
                    "id": str(r.id),
                    "title": r.title,
                    "category": r.category.value
                }
                for r in related
            ]
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/education/topics")
async def get_topics(db: AsyncSession = Depends(get_db)):
    """Get popular financial education topics."""
    try:
        result = await db.execute(
            select(EducationTopic)
            .order_by(EducationTopic.popularity_score.desc())
            .limit(20)
        )
        topics = result.scalars().all()

        return [
            {
                "name": topic.name,
                "category": topic.category.value,
                "popularity_score": topic.popularity_score,
                "content_count": topic.content_count,
                "description": topic.description
            }
            for topic in topics
        ]

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/education/admin/content", status_code=201)
async def create_content(
    request: ContentCreateRequest,
    user_role: str = "admin",  # From JWT in production
    db: AsyncSession = Depends(get_db),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Add new educational content (admin only)."""
    if user_role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    try:
        # 1. Create content record
        content = EducationalContent(
            title=request.title,
            content=request.content,
            category=request.category,
            source_citation=request.source_citation,
            author=request.author,
            publication_date=datetime.fromisoformat(request.publication_date) if request.publication_date else None,
            external_url=request.external_url,
            is_verified=False  # Requires verification
        )
        db.add(content)
        await db.commit()
        await db.refresh(content)

        # 2. Index content in vector store (background task)
        async def index_content_task():
            result = await document_indexer.index_educational_content(
                content=request.content,
                title=request.title,
                author=request.author,
                source=request.source_citation,
                category=request.category.value,
                url=request.external_url,
                publication_date=datetime.fromisoformat(request.publication_date) if request.publication_date else None
            )

            if result["success"]:
                # Update content with vector info
                async with AsyncSessionLocal() as session:
                    await session.execute(
                        update(EducationalContent)
                        .where(EducationalContent.id == content.id)
                        .values(
                            vector_id=result["content_id"],
                            chunk_count=result["chunk_count"]
                        )
                    )
                    await session.commit()

        background_tasks.add_task(index_content_task)

        return EducationalContentResponse(
            id=str(content.id),
            title=content.title,
            category=content.category.value,
            summary=content.summary,
            author=content.author,
            source_citation=content.source_citation,
            publication_date=content.publication_date.isoformat() if content.publication_date else None,
            is_verified=content.is_verified,
            created_at=content.created_at.isoformat()
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/education/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    user_id: str = None,  # From JWT in production
    db: AsyncSession = Depends(get_db),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """
    Upload PDF document for personalized Q&A.
    FIXES THE ISSUE: PDF upload not working for queries.
    """
    if not settings.enable_pdf_processing:
        raise HTTPException(status_code=501, detail="PDF processing is disabled")

    if not user_id:
        raise HTTPException(status_code=401, detail="User authentication required")

    try:
        # 1. Validate file
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in [".pdf"]:
            raise HTTPException(status_code=400, detail="Only PDF files are supported")

        # 2. Save file temporarily
        upload_dir = Path(settings.document_storage_path) / user_id
        upload_dir.mkdir(parents=True, exist_ok=True)

        file_id = str(uuid.uuid4())
        file_path = upload_dir / f"{file_id}{file_ext}"

        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        # 3. Validate uploaded file
        validation = document_validator.validate_file(file_path)
        if not validation["valid"]:
            file_path.unlink()  # Delete invalid file
            raise HTTPException(
                status_code=400,
                detail={"errors": validation["errors"]}
            )

        # 4. Create document record
        doc = UserDocument(
            user_id=uuid.UUID(user_id),
            filename=file_id,
            original_filename=file.filename,
            file_size_bytes=file_path.stat().st_size,
            file_type=file_ext,
            file_path=str(file_path),
            processing_status="pending"
        )
        db.add(doc)
        await db.commit()
        await db.refresh(doc)

        # 5. Process document in background
        async def process_document_task():
            async with AsyncSessionLocal() as session:
                # Update status to processing
                await session.execute(
                    update(UserDocument)
                    .where(UserDocument.id == doc.id)
                    .values(processing_status="processing")
                )
                await session.commit()

                # Index document
                result = await document_indexer.index_pdf(
                    pdf_path=file_path,
                    user_id=user_id,
                    is_user_document=True
                )

                if result["success"]:
                    # Update document record
                    await session.execute(
                        update(UserDocument)
                        .where(UserDocument.id == doc.id)
                        .values(
                            processing_status="completed",
                            vector_collection_id=result["document_id"],
                            chunk_count=result["chunk_count"],
                            title=result["metadata"].get("title"),
                            author=result["metadata"].get("author"),
                            page_count=result["metadata"].get("page_count"),
                            processed_at=datetime.utcnow()
                        )
                    )
                else:
                    # Mark as failed
                    await session.execute(
                        update(UserDocument)
                        .where(UserDocument.id == doc.id)
                        .values(
                            processing_status="failed",
                            processing_error=result["error"]
                        )
                    )

                await session.commit()

        background_tasks.add_task(process_document_task)

        return {
            "document_id": str(doc.id),
            "filename": doc.original_filename,
            "status": "processing",
            "message": "Document is being processed. You'll be able to query it soon."
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ====================== Startup/Shutdown Events ======================

@app.on_event("startup")
async def startup_event():
    """Initialize database and services."""
    print("Starting Financial Education RAG Service...")

    # Create database tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    print("✓ Database tables created")
    print("✓ RAG pipeline initialized")
    print(f"✓ Service running on port {settings.fin_ed_rag_port}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    print("Shutting down Financial Education RAG Service...")
    await engine.dispose()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.fin_ed_rag_port,
        reload=settings.debug,
        log_level="info"
    )
