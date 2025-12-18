"""
ORM models for RAG document storage and retrieval.
Defines Document and Chunk models with pgvector support for embeddings.
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    Index,
    Float,
    Enum as SQLEnum,
    CheckConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import relationship, Mapped, mapped_column
from pgvector.sqlalchemy import Vector
import enum

from app.core.db import Base


class SourceType(str, enum.Enum):
    """Document source type enumeration."""
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    CSV = "csv"
    XLSX = "xlsx"
    MARKDOWN = "markdown"
    HTML = "html"
    API = "api"
    WEB_SCRAPE = "web_scrape"
    DATABASE = "database"


class Language(str, enum.Enum):
    """Supported document languages."""
    ENGLISH = "en"
    VIETNAMESE = "vi"
    MULTILINGUAL = "multi"


class DocumentStatus(str, enum.Enum):
    """Document processing status."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    ARCHIVED = "archived"


class Document(Base):
    """
    Document metadata and tracking table.
    Represents source documents that have been ingested into the RAG system.
    """
    __tablename__ = "documents"
    
    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    
    # External identifier (from source system)
    external_id: Mapped[Optional[str]] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=True,
        comment="External system identifier for the document"
    )
    
    # Document metadata
    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        index=True,
        comment="Document title or filename"
    )
    
    source_type: Mapped[SourceType] = mapped_column(
        SQLEnum(SourceType, name="source_type_enum"),
        nullable=False,
        index=True,
        comment="Type of document source"
    )
    
    language: Mapped[Language] = mapped_column(
        SQLEnum(Language, name="language_enum"),
        nullable=False,
        default=Language.ENGLISH,
        index=True,
        comment="Primary language of the document"
    )
    
    status: Mapped[DocumentStatus] = mapped_column(
        SQLEnum(DocumentStatus, name="document_status_enum"),
        nullable=False,
        default=DocumentStatus.PENDING,
        index=True,
        comment="Processing status"
    )
    
    # File information
    file_path: Mapped[Optional[str]] = mapped_column(
        String(1000),
        nullable=True,
        comment="Original file path or URL"
    )
    
    file_size: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="File size in bytes"
    )
    
    content_hash: Mapped[Optional[str]] = mapped_column(
        String(64),
        index=True,
        nullable=True,
        comment="SHA256 hash of document content for deduplication"
    )
    
    # Statistics
    total_chunks: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Total number of chunks created from this document"
    )
    
    total_tokens: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Approximate total tokens in document"
    )
    
    # Metadata stored as JSON (attribute renamed to avoid SQLAlchemy 'metadata' conflict)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        "metadata",  # keep DB column name
        JSONB,
        nullable=True,
        comment="Additional metadata (author, tags, categories, etc.)"
    )
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        index=True,
        comment="Document creation timestamp"
    )
    
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        comment="Last update timestamp"
    )
    
    indexed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
        comment="Timestamp when document was fully indexed"
    )
    
    # Relationships
    chunks: Mapped[List["Chunk"]] = relationship(
        "Chunk",
        back_populates="document",
        cascade="all, delete-orphan",
        lazy="selectin"
    )
    
    # Table constraints
    __table_args__ = (
        CheckConstraint("file_size >= 0", name="check_file_size_positive"),
        CheckConstraint("total_chunks >= 0", name="check_total_chunks_positive"),
        CheckConstraint("total_tokens >= 0", name="check_total_tokens_positive"),
        Index("idx_document_status_created", "status", "created_at"),
        Index("idx_document_source_language", "source_type", "language"),
        {"comment": "Source documents ingested into the RAG system"}
    )
    
    def __repr__(self) -> str:
        return f"<Document(id={self.id}, title='{self.title}', status='{self.status}')>"


class Chunk(Base):
    """
    Text chunks with embeddings for vector similarity search.
    Represents individual retrievable units from documents.
    """
    __tablename__ = "chunks"
    
    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    
    # Foreign key to parent document
    document_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Reference to parent document"
    )
    
    # Chunk information
    chunk_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Sequential index of chunk within document (0-based)"
    )
    
    text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Actual text content of the chunk"
    )
    
    text_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="SHA256 hash of text for deduplication"
    )
    
    # Vector embedding for semantic search
    embedding: Mapped[Optional[List[float]]] = mapped_column(
        Vector(384),  # Dimension matches config.EMBEDDING_DIM (GemmaONNX)
        nullable=True,
        comment="Dense vector embedding (384-dim for GemmaONNX, 768-dim for BGE)"
    )
    
    # Full-text search vector
    fts_tsv: Mapped[Optional[str]] = mapped_column(
        TSVECTOR,
        nullable=True,
        comment="PostgreSQL full-text search vector"
    )
    
    # Scoring and classification
    rerank_score: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        comment="Reranker relevance score (if reranked)"
    )
    
    classification_score: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        comment="Classification confidence score"
    )
    
    z_score: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        comment="Statistical z-score for outlier detection"
    )
    
    similarity_score: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        comment="Cosine similarity score (computed during retrieval)"
    )
    
    # Token count
    token_count: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Approximate token count in chunk"
    )
    
    # Chunk-specific metadata (attribute renamed to avoid SQLAlchemy 'metadata' conflict)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        "metadata",  # keep DB column name
        JSONB,
        nullable=True,
        comment="Chunk metadata (page number, section, headers, etc.)"
    )
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        index=True,
        comment="Chunk creation timestamp"
    )
    
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        comment="Last update timestamp"
    )
    
    # Relationships
    document: Mapped["Document"] = relationship(
        "Document",
        back_populates="chunks",
        lazy="selectin"
    )
    
    # Table constraints and indexes
    __table_args__ = (
        # Unique constraint on document_id + chunk_index
        Index(
            "idx_document_chunk_unique",
            "document_id",
            "chunk_index",
            unique=True
        ),
        # HNSW index for fast vector similarity search
        Index(
            "idx_chunk_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"}
        ),
        # IVFFlat index alternative (comment out if using HNSW)
        # Index(
        #     "idx_chunk_embedding_ivfflat",
        #     "embedding",
        #     postgresql_using="ivfflat",
        #     postgresql_with={"lists": 100},
        #     postgresql_ops={"embedding": "vector_cosine_ops"}
        # ),
        # GIN index for full-text search
        Index(
            "idx_chunk_fts_gin",
            "fts_tsv",
            postgresql_using="gin"
        ),
        # Composite index for filtering + scoring
        Index("idx_chunk_document_score", "document_id", "rerank_score"),
        Index("idx_chunk_z_score", "z_score"),
        # Check constraints
        CheckConstraint("chunk_index >= 0", name="check_chunk_index_positive"),
        CheckConstraint(
            "token_count >= 0",
            name="check_token_count_positive"
        ),
        CheckConstraint(
            "rerank_score IS NULL OR (rerank_score >= 0 AND rerank_score <= 1)",
            name="check_rerank_score_range"
        ),
        CheckConstraint(
            "classification_score IS NULL OR (classification_score >= 0 AND classification_score <= 1)",
            name="check_classification_score_range"
        ),
        {"comment": "Text chunks with embeddings for vector similarity search"}
    )
    
    def __repr__(self) -> str:
        return (
            f"<Chunk(id={self.id}, document_id={self.document_id}, "
            f"chunk_index={self.chunk_index}, tokens={self.token_count})>"
        )
    
    @property
    def has_embedding(self) -> bool:
        """Check if chunk has an embedding vector."""
        return self.embedding is not None
    
    @property
    def text_preview(self, max_len: int = 100) -> str:
        """Get truncated text preview."""
        if len(self.text) <= max_len:
            return self.text
        return self.text[:max_len] + "..."
