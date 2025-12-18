"""
Unified Assistant API endpoints using CoordinatorAgent.
Provides a single chat endpoint that routes to appropriate agents.
"""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.agents.coordinator_agent import (
    AssistantRequest,
    AssistantResponse,
    get_coordinator_agent,
)
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/assistant", tags=["assistant"])

# Global singleton for MemoryRepository - initialized lazily
_memory_repo = None
_memory_repo_initialized = False


async def _get_memory_repo():
    """Get or create the global MemoryRepository singleton."""
    global _memory_repo, _memory_repo_initialized
    
    if _memory_repo_initialized:
        return _memory_repo
    
    try:
        from app.memory.repository import MemoryRepository
        
        _memory_repo = MemoryRepository(
            database_url=settings.get_asyncpg_url(),
            redis_url=settings.REDIS_URL
        )
        await _memory_repo.connect()
        _memory_repo_initialized = True
        logger.info("MemoryRepository initialized successfully")
    except Exception as e:
        logger.warning(f"Failed to initialize MemoryRepository: {e}")
        _memory_repo_initialized = True  # Mark as initialized to avoid repeated attempts
        _memory_repo = None
    
    return _memory_repo


# Request/Response Models

class AssistantChatRequest(BaseModel):
    """Request schema for assistant chat."""
    message: str = Field(..., description="User message", min_length=1, max_length=5000)
    user_id: str = Field(..., description="User ID")
    session_id: Optional[str] = Field(None, description="Session ID for conversation continuity")
    language: str = Field("vi", description="Response language (vi, en)")
    channel: str = Field("web", description="Channel (web, mobile, voice)")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class AssistantChatResponse(BaseModel):
    """Response schema for assistant chat."""
    answer: str
    session_id: str
    intent: str
    agent_path: List[str] = Field(default_factory=list)
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    report_id: Optional[str] = None
    confidence: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SessionHistoryItem(BaseModel):
    """A single message in session history."""
    id: str
    role: str
    content: str
    timestamp: datetime
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SessionHistoryResponse(BaseModel):
    """Response for session history."""
    session_id: str
    messages: List[SessionHistoryItem]
    total: int


class FeedbackRequest(BaseModel):
    """Request for submitting feedback."""
    rating: int = Field(..., ge=1, le=5, description="Rating from 1 to 5")
    helpful: Optional[bool] = Field(None, description="Was the response helpful?")
    comment: Optional[str] = Field(None, max_length=1000, description="Optional comment")
    issue_type: Optional[str] = Field(
        None, 
        description="Issue type: incorrect, incomplete, irrelevant, other"
    )


class FeedbackResponse(BaseModel):
    """Response for feedback submission."""
    success: bool
    feedback_id: str
    message: str


@router.post("/chat", response_model=AssistantChatResponse)
async def assistant_chat(request: AssistantChatRequest):
    """
    Unified chat endpoint that routes messages through the CoordinatorAgent.
    
    The Coordinator:
    1. Loads session and user memory
    2. Classifies intent (greeting, budget, education, report, out-of-domain)
    3. Routes to appropriate agents (BudgetAnalyzer, FinancialAdvisor, ReportGenerator, RAG)
    4. Updates memory
    5. Returns response with citations and metadata
    """
    logger.info(
        f"Assistant chat: user={request.user_id}, "
        f"session={request.session_id}, channel={request.channel}"
    )
    
    try:
        coordinator = await get_coordinator_agent()
        
        assistant_request = AssistantRequest(
            message=request.message,
            user_id=request.user_id,
            session_id=request.session_id,
            language=request.language,
            channel=request.channel,
            metadata=request.metadata,
        )
        
        response = await coordinator.handle_message(assistant_request)
        
        return AssistantChatResponse(
            answer=response.answer,
            session_id=response.session_id,
            intent=response.intent,
            agent_path=response.agent_path,
            citations=response.citations,
            report_id=response.report_id,
            confidence=response.confidence,
            metadata=response.metadata,
        )
        
    except Exception as e:
        logger.error(f"Assistant chat error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process message: {str(e)}"
        )


@router.get("/sessions/{session_id}/history", response_model=SessionHistoryResponse)
async def get_session_history(
    session_id: str,
    limit: int = Query(default=50, ge=1, le=200)
):
    """
    Get conversation history for a session.
    
    Returns messages in chronological order (oldest first).
    """
    logger.info(f"Get session history: session={session_id}, limit={limit}")
    
    try:
        from uuid import UUID
        
        try:
            session_uuid = UUID(session_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid session ID format"
            )
        
        memory_repo = await _get_memory_repo()
        
        if memory_repo is None:
            logger.warning("Memory repository not available")
            return SessionHistoryResponse(
                session_id=session_id,
                messages=[],
                total=0
            )
        
        session_history = await memory_repo.get_recent_messages(
            session_id=session_uuid,
            limit=limit
        )
        
        if session_history is None:
            return SessionHistoryResponse(
                session_id=session_id,
                messages=[],
                total=0
            )
        
        # Messages from Redis are dicts, not objects
        messages = []
        for i, msg in enumerate(session_history.messages):
            timestamp = msg.get("timestamp")
            if isinstance(timestamp, str):
                timestamp = datetime.fromisoformat(timestamp)
            elif timestamp is None:
                timestamp = datetime.utcnow()
            
            messages.append(SessionHistoryItem(
                id=f"{session_id}-{i}",
                role=msg.get("role", "unknown"),
                content=msg.get("content", ""),
                timestamp=timestamp,
                metadata=msg.get("metadata") or {},
            ))
        
        return SessionHistoryResponse(
            session_id=session_id,
            messages=messages,
            total=len(messages)
        )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get session history error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get session history: {str(e)}"
        )


@router.post("/sessions/{session_id}/feedback", response_model=FeedbackResponse)
async def submit_feedback(
    session_id: str,
    message_id: str = Query(..., description="ID of the message to provide feedback for"),
    feedback: FeedbackRequest = ...
):
    """
    Submit user feedback for a specific message in a session.
    
    Feedback is stored for quality improvement and model fine-tuning.
    """
    logger.info(
        f"Submit feedback: session={session_id}, message={message_id}, "
        f"rating={feedback.rating}, helpful={feedback.helpful}"
    )
    
    try:
        import uuid
        
        feedback_id = str(uuid.uuid4())
        
        try:
            from app.core.retrieval.pgvector_store import PgVectorStore
            
            vector_store = PgVectorStore(settings.get_asyncpg_url())
            await vector_store.connect()
            
            async with vector_store.pool.acquire() as conn:
                await conn.execute("""
                    CREATE TABLE IF NOT EXISTS fin_ed.user_feedback (
                        id TEXT PRIMARY KEY,
                        session_id TEXT NOT NULL,
                        message_id TEXT NOT NULL,
                        rating INTEGER NOT NULL,
                        helpful BOOLEAN,
                        comment TEXT,
                        issue_type TEXT,
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        metadata JSONB DEFAULT '{}'::jsonb
                    )
                """)
                
                await conn.execute("""
                    INSERT INTO fin_ed.user_feedback 
                        (id, session_id, message_id, rating, helpful, comment, issue_type)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                """, feedback_id, session_id, message_id, feedback.rating,
                     feedback.helpful, feedback.comment, feedback.issue_type)
            
            await vector_store.close()
            
            logger.info(f"Feedback stored: {feedback_id}")
            
        except Exception as db_error:
            logger.warning(f"Could not store feedback in DB: {db_error}")
        
        return FeedbackResponse(
            success=True,
            feedback_id=feedback_id,
            message="Cảm ơn bạn đã gửi phản hồi!" if feedback.rating >= 4 
                    else "Cảm ơn phản hồi của bạn. Chúng tôi sẽ cải thiện!"
        )
        
    except Exception as e:
        logger.error(f"Submit feedback error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to submit feedback: {str(e)}"
        )


@router.get("/health")
async def assistant_health():
    """Check assistant service health with component status."""
    components = {
        "coordinator": {"status": "unknown"},
        "redis": {"status": "unknown"},
        "database": {"status": "unknown"},
    }
    overall_status = "healthy"
    
    # Check coordinator
    try:
        coordinator = await get_coordinator_agent()
        components["coordinator"] = {
            "status": "healthy",
            "initialized": coordinator._initialized,
        }
    except Exception as e:
        logger.error(f"Coordinator health check failed: {e}")
        components["coordinator"] = {"status": "unhealthy", "error": str(e)}
        overall_status = "degraded"
    
    # Check Redis
    try:
        import redis.asyncio as redis_async
        redis_client = redis_async.from_url(settings.REDIS_URL)
        await redis_client.ping()
        await redis_client.close()
        components["redis"] = {"status": "healthy"}
    except Exception as e:
        logger.warning(f"Redis health check failed: {e}")
        components["redis"] = {"status": "unhealthy", "error": str(e)}
        overall_status = "degraded"
    
    # Check database
    try:
        memory_repo = await _get_memory_repo()
        if memory_repo is not None and memory_repo.session_store.client is not None:
            components["database"] = {"status": "healthy"}
        else:
            components["database"] = {"status": "unavailable"}
            overall_status = "degraded"
    except Exception as e:
        logger.warning(f"Database health check failed: {e}")
        components["database"] = {"status": "unhealthy", "error": str(e)}
        overall_status = "degraded"
    
    return {
        "status": overall_status,
        "components": components,
        "timestamp": datetime.utcnow().isoformat()
    }
