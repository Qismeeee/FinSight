"""
SQLAlchemy database models for all microservices.
Production-ready with proper relationships, indexing, and constraints.
"""
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime, Text, ForeignKey,
    Enum, JSON, Index, CheckConstraint, UniqueConstraint
)
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship, declarative_base
from sqlalchemy.sql import func
import uuid
import enum


Base = declarative_base()


class UserRole(str, enum.Enum):
    """User role enumeration."""
    USER = "user"
    ADMIN = "admin"
    MODERATOR = "moderator"


class IncomeLevel(str, enum.Enum):
    """Income level enumeration."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class InvestmentExperience(str, enum.Enum):
    """Investment experience enumeration."""
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class ContentCategory(str, enum.Enum):
    """Content category enumeration."""
    BUDGETING = "budgeting"
    INVESTING = "investing"
    SAVING = "saving"
    DEBT = "debt"
    INSURANCE = "insurance"
    TAXES = "taxes"
    CREDIT = "credit"
    RETIREMENT = "retirement"


# ====================== User & Authentication Models ======================

class User(Base):
    """User model with authentication and profile information."""
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=True)
    role = Column(Enum(UserRole), default=UserRole.USER, nullable=False)

    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    email_verified_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    profile = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    sessions = relationship("ChatSession", back_populates="user", cascade="all, delete-orphan")
    documents = relationship("UserDocument", back_populates="user", cascade="all, delete-orphan")
    feedback = relationship("QueryFeedback", back_populates="user", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_user_email_active", "email", "is_active"),
    )


class UserProfile(Base):
    """Extended user profile with financial context for personalization."""
    __tablename__ = "user_profiles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)

    # Demographics
    age = Column(Integer, nullable=True)
    income_level = Column(Enum(IncomeLevel), nullable=True)
    investment_experience = Column(Enum(InvestmentExperience), default=InvestmentExperience.BEGINNER)

    # Preferences
    currency = Column(String(3), default="USD", nullable=False)
    timezone = Column(String(50), default="UTC", nullable=False)
    language = Column(String(10), default="en", nullable=False)

    # Notification Preferences
    email_notifications = Column(Boolean, default=True)
    push_notifications = Column(Boolean, default=False)

    # Financial Profile (for personalization)
    financial_goals = Column(ARRAY(String), default=list)  # ["retirement", "house", "emergency_fund"]
    risk_tolerance = Column(String(20), nullable=True)  # "conservative", "moderate", "aggressive"

    # Learning Preferences
    preferred_content_types = Column(ARRAY(String), default=list)  # ["articles", "videos", "interactive"]
    favorite_topics = Column(ARRAY(String), default=list)  # Categories user is interested in

    # Session Metadata
    total_queries = Column(Integer, default=0)
    average_session_length_minutes = Column(Float, default=0.0)
    last_active_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="profile")

    __table_args__ = (
        CheckConstraint("age >= 18 AND age <= 120", name="check_age_range"),
    )


# ====================== Chat Session & Query Models ======================

class ChatSession(Base):
    """Chat session for conversation context tracking."""
    __tablename__ = "chat_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=True)  # Nullable for anonymous

    session_token = Column(String(255), unique=True, nullable=False, index=True)

    # Session metadata
    started_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_activity_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    ended_at = Column(DateTime(timezone=True), nullable=True)

    is_active = Column(Boolean, default=True, nullable=False)
    query_count = Column(Integer, default=0)

    # Context preservation
    context_summary = Column(Text, nullable=True)  # Summarized conversation context

    # Relationships
    user = relationship("User", back_populates="sessions")
    queries = relationship("EducationQuery", back_populates="session", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_session_user_active", "user_id", "is_active"),
        Index("idx_session_token", "session_token"),
    )


class EducationQuery(Base):
    """Individual education query with RAG response tracking."""
    __tablename__ = "education_queries"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False)

    # Query content
    question = Column(Text, nullable=False)

    # User context at query time
    user_age = Column(Integer, nullable=True)
    user_income_level = Column(Enum(IncomeLevel), nullable=True)
    user_investment_experience = Column(Enum(InvestmentExperience), nullable=True)

    # Response
    answer = Column(Text, nullable=False)
    formatted_answer = Column(Text, nullable=True)  # Markdown formatted
    confidence_score = Column(Float, nullable=False)

    # Related topics
    related_topics = Column(ARRAY(String), default=list)

    # Performance metrics
    response_time_ms = Column(Integer, nullable=False)
    retrieval_time_ms = Column(Integer, nullable=True)
    generation_time_ms = Column(Integer, nullable=True)

    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    session = relationship("ChatSession", back_populates="queries")
    citations = relationship("QueryCitation", back_populates="query", cascade="all, delete-orphan")
    feedback = relationship("QueryFeedback", back_populates="query", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_query_session", "session_id"),
        Index("idx_query_created", "created_at"),
    )


class QueryCitation(Base):
    """Citation tracking for RAG responses - CRITICAL FOR FIXING MISSING CITATIONS."""
    __tablename__ = "query_citations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_id = Column(UUID(as_uuid=True), ForeignKey("education_queries.id", ondelete="CASCADE"), nullable=False)
    content_id = Column(UUID(as_uuid=True), ForeignKey("educational_contents.id", ondelete="SET NULL"), nullable=True)

    # Citation details
    title = Column(String(500), nullable=False)
    author = Column(String(255), nullable=True)
    source = Column(String(500), nullable=False)
    url = Column(Text, nullable=True)
    publication_date = Column(DateTime(timezone=True), nullable=True)

    # Relevance scoring
    relevance_score = Column(Float, nullable=False)  # 0.0 to 1.0
    chunk_text = Column(Text, nullable=True)  # The actual chunk that was cited
    chunk_index = Column(Integer, nullable=True)  # Position in the original document

    # Display order
    citation_order = Column(Integer, nullable=False)  # Order in which citation appears

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    query = relationship("EducationQuery", back_populates="citations")
    content = relationship("EducationalContent", back_populates="citations")

    __table_args__ = (
        Index("idx_citation_query", "query_id"),
        Index("idx_citation_relevance", "relevance_score"),
        CheckConstraint("relevance_score >= 0.0 AND relevance_score <= 1.0", name="check_relevance_score"),
    )


class QueryFeedback(Base):
    """User feedback on query responses for continuous improvement."""
    __tablename__ = "query_feedback"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_id = Column(UUID(as_uuid=True), ForeignKey("education_queries.id", ondelete="CASCADE"), unique=True, nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    # Ratings
    overall_rating = Column(Integer, nullable=False)  # 1-5
    helpful = Column(Boolean, nullable=False)
    accuracy_rating = Column(Integer, nullable=True)  # 1-5
    citation_quality = Column(Integer, nullable=True)  # 1-5 - CRITICAL for tracking citation issues

    # Comments
    comments = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    query = relationship("EducationQuery", back_populates="feedback")
    user = relationship("User", back_populates="feedback")

    __table_args__ = (
        CheckConstraint("overall_rating >= 1 AND overall_rating <= 5", name="check_overall_rating"),
        CheckConstraint("accuracy_rating IS NULL OR (accuracy_rating >= 1 AND accuracy_rating <= 5)", name="check_accuracy_rating"),
        CheckConstraint("citation_quality IS NULL OR (citation_quality >= 1 AND citation_quality <= 5)", name="check_citation_quality"),
        Index("idx_feedback_query", "query_id"),
        Index("idx_feedback_citation_quality", "citation_quality"),
    )


# ====================== Educational Content Models ======================

class EducationalContent(Base):
    """Educational content storage with vector embeddings."""
    __tablename__ = "educational_contents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Content metadata
    title = Column(String(500), nullable=False)
    category = Column(Enum(ContentCategory), nullable=False, index=True)
    summary = Column(Text, nullable=True)
    content = Column(Text, nullable=False)

    # Source information
    author = Column(String(255), nullable=True)
    source_citation = Column(Text, nullable=False)
    publication_date = Column(DateTime(timezone=True), nullable=True)
    external_url = Column(Text, nullable=True)

    # Verification
    is_verified = Column(Boolean, default=False, nullable=False)
    verified_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)

    # Engagement metrics
    view_count = Column(Integer, default=0)
    query_count = Column(Integer, default=0)  # How many times cited in responses
    average_rating = Column(Float, default=0.0)

    # Embeddings - stored reference to vector DB
    vector_id = Column(String(255), nullable=True, unique=True)  # ID in Qdrant/Chroma
    embedding_model = Column(String(100), nullable=True)
    chunk_count = Column(Integer, default=0)  # Number of chunks in vector DB

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    citations = relationship("QueryCitation", back_populates="content")
    related_content = relationship(
        "ContentRelation",
        foreign_keys="ContentRelation.content_id",
        back_populates="content",
        cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_content_category", "category"),
        Index("idx_content_verified", "is_verified"),
        Index("idx_content_query_count", "query_count"),
    )


class ContentRelation(Base):
    """Many-to-many relationship for related content."""
    __tablename__ = "content_relations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    content_id = Column(UUID(as_uuid=True), ForeignKey("educational_contents.id", ondelete="CASCADE"), nullable=False)
    related_content_id = Column(UUID(as_uuid=True), ForeignKey("educational_contents.id", ondelete="CASCADE"), nullable=False)

    relation_strength = Column(Float, default=0.5)  # 0.0 to 1.0

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    content = relationship("EducationalContent", foreign_keys=[content_id], back_populates="related_content")

    __table_args__ = (
        UniqueConstraint("content_id", "related_content_id", name="uq_content_relation"),
        Index("idx_content_relation", "content_id", "related_content_id"),
    )


# ====================== Document Management Models ======================

class UserDocument(Base):
    """User-uploaded documents (PDFs) for personalized Q&A."""
    __tablename__ = "user_documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    # File metadata
    filename = Column(String(500), nullable=False)
    original_filename = Column(String(500), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    file_type = Column(String(50), nullable=False)
    file_path = Column(Text, nullable=False)

    # Processing status
    processing_status = Column(String(50), default="pending", nullable=False)  # pending, processing, completed, failed
    processing_error = Column(Text, nullable=True)

    # Vector DB integration
    vector_collection_id = Column(String(255), nullable=True)  # Separate collection for user docs
    chunk_count = Column(Integer, default=0)

    # Metadata extracted from document
    title = Column(String(500), nullable=True)
    author = Column(String(255), nullable=True)
    page_count = Column(Integer, nullable=True)

    # Usage tracking
    query_count = Column(Integer, default=0)
    last_queried_at = Column(DateTime(timezone=True), nullable=True)

    uploaded_at = Column(DateTime(timezone=True), server_default=func.now())
    processed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    user = relationship("User", back_populates="documents")

    __table_args__ = (
        Index("idx_document_user", "user_id"),
        Index("idx_document_status", "processing_status"),
    )


# ====================== Education Topic Tracking ======================

class EducationTopic(Base):
    """Popular financial education topics with analytics."""
    __tablename__ = "education_topics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    name = Column(String(255), nullable=False, unique=True)
    category = Column(Enum(ContentCategory), nullable=False)
    description = Column(Text, nullable=True)

    # Analytics
    query_count = Column(Integer, default=0)
    content_count = Column(Integer, default=0)
    popularity_score = Column(Float, default=0.0)  # Computed from query frequency

    # Trending
    trending_rank = Column(Integer, nullable=True)
    last_trending_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_topic_category", "category"),
        Index("idx_topic_popularity", "popularity_score"),
    )
