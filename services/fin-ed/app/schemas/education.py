from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID

class EducationQuery(BaseModel):
    """
    Query model for financial education chatbot.
    
    Supports:
    - Personalization via user_id and context (user profile)
    - Bilingual responses via language field
    - Complexity-based response formatting
    """
    question: str = Field(
        ...,
        min_length=5,
        max_length=4000,
        description="User's natural language question. Prompt templates are handled server-side."
    )
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    top_k: int = Field(default=8, ge=1, le=20)
    complexity: str = Field(default="normal", pattern="^(normal|high)$")
    context: Optional[Dict[str, Any]] = None
    language: Optional[str] = Field(
        default=None, 
        pattern="^(vi|en)$",
        description="Response language: 'vi' for Vietnamese, 'en' for English. Auto-detected if not provided."
    )

class Citation(BaseModel):
    id: str
    title: str
    content: str
    page: Optional[int] = None
    score: float = Field(..., ge=0, le=1)
    author: Optional[str] = None
    source: Optional[str] = None
    url: Optional[str] = None
    publication_date: Optional[str] = None

class EducationResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    
    answer: str
    citations: List[Citation]
    confidence_score: float = Field(..., ge=0, le=1)
    related_topics: List[str]
    session_id: str
    response_time_ms: int
    model_used: str
    retrieval_stats: Dict[str, Any]

class EducationFeedback(BaseModel):
    session_id: str
    rating: int = Field(..., ge=1, le=5)
    helpful: Optional[bool] = None
    accuracy_rating: Optional[int] = Field(None, ge=1, le=5)
    citation_quality: Optional[int] = Field(None, ge=1, le=5)
    comments: Optional[str] = Field(None, max_length=1000)

class EducationTopic(BaseModel):
    name: str
    category: str
    popularity_score: float
    content_count: int
    description: str

class EducationalContent(BaseModel):
    id: str
    title: str
    category: str
    summary: str
    author: str
    source_citation: str
    publication_date: Optional[str] = None
    is_verified: bool = False
    created_at: datetime

class EducationalContentDetail(EducationalContent):
    content: str
    related_content: List[EducationalContent] = []
    view_count: int = 0
    average_rating: Optional[float] = None

class ContentCreate(BaseModel):
    title: str = Field(..., min_length=5, max_length=200)
    content: str = Field(..., min_length=100)
    category: str = Field(..., pattern="^(budgeting|investing|saving|debt|insurance|taxes|credit|retirement)$")
    source_citation: str
    author: Optional[str] = None
    publication_date: Optional[str] = None
    external_url: Optional[str] = None

class ErrorResponse(BaseModel):
    error: str
    message: str
    details: Optional[Dict[str, Any]] = None