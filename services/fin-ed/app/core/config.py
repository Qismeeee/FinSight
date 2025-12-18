"""
Core configuration for FinSight RAG pipeline.
Uses pydantic-settings for environment-based configuration management.
"""

from functools import lru_cache
from typing import Optional, List
import os
from pydantic import Field, field_validator, ValidationInfo
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with validation and environment variable support."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="allow",
        env_override=True
    )

    # ==================== Core Infrastructure ====================

    DATABASE_URL: str = Field(
        ...,
        description="Async PostgreSQL database URL with asyncpg driver"
    )

    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis URL for caching and session management"
    )

    RABBITMQ_URL: str = Field(
        default="amqp://guest:guest@localhost:5672/",
        description="RabbitMQ URL for async task queuing"
    )

    # ==================== Celery / Task Queue ====================

    celery_broker_url: str = Field(
        default="redis://localhost:6379/0",
        description="Celery broker URL (Redis recommended for Windows)",
        alias="CELERY_BROKER_URL",
    )
    celery_result_backend: str = Field(
        default="redis://localhost:6379/0",
        description="Celery result backend URL (e.g. Redis)",
        alias="CELERY_RESULT_BACKEND",
    )

    # ==================== Database Connection Pool ====================

    DB_POOL_SIZE: int = Field(default=20, ge=1, le=100)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0, le=50)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1)
    DB_POOL_RECYCLE: int = Field(default=3600, ge=60)
    DB_ECHO: bool = Field(default=False)

    # AsyncPG Pool Settings (for pgvector_store)
    ASYNCPG_MIN_POOL_SIZE: int = Field(
        default=1, ge=1, le=10, description="Minimum asyncpg pool size")
    ASYNCPG_MAX_POOL_SIZE: int = Field(
        default=20, ge=5, le=100, description="Maximum asyncpg pool size")
    ASYNCPG_COMMAND_TIMEOUT: int = Field(
        default=60, ge=10, le=300, description="AsyncPG command timeout in seconds")
    ASYNCPG_CONNECTION_TIMEOUT: int = Field(
        default=30, ge=5, le=120, description="AsyncPG connection timeout in seconds")

    # ==================== Embedding Configuration ====================

    EMBEDDING_DIM: int = Field(
        default=768,
        description="Dimension of embedding vectors (768 for multilingual-e5-base)"
    )

    EMBEDDING_MODEL_PATH: str = Field(
        default="./app/models/embedding-model.onnx",
        description="Path to ONNX embedding model"
    )

    EMBEDDING_MODEL_NAME: str = Field(
        default="intfloat/multilingual-e5-base",
        description="Embedding model identifier"
    )

    EMBEDDING_DEVICE: str = Field(
        default="cpu",
        description="Device for embedding inference (cpu/cuda)"
    )

    EMBEDDING_ALLOW_REMOTE: bool = Field(
        default=True,
        description="Allow downloading embedding model from HuggingFace at runtime. Set to False for offline/Docker environments."
    )

    EMBEDDING_BATCH_SIZE: int = Field(default=32, ge=1, le=256)
    EMBEDDING_MAX_LENGTH: int = Field(default=512, ge=64, le=2048)

    # ==================== Reranker Configuration ====================

    RERANKER_MODEL_PATH: str = Field(
        default="./app/models/reranker-model.onnx",
        description="Path to ONNX reranker model"
    )

    RERANKER_MODEL_NAME: str = Field(
        default="BAAI/bge-reranker-base",
        description="Reranker model identifier"
    )

    RERANKER_MAX_LENGTH: int = Field(
        default=512,
        ge=128,
        le=1024,
        description="Max token length for reranker input"
    )

    RERANKER_BATCH_SIZE: int = Field(default=16, ge=1, le=128)

    # ==================== Retrieval Parameters ====================

    TOP_K: int = Field(
        default=8,
        ge=1,
        le=50,
        description="Final number of chunks to return to LLM"
    )

    K_DENSE: int = Field(
        default=50,
        ge=10,
        le=200,
        description="Number of candidates from dense vector search"
    )

    K_FTS: int = Field(
        default=30,
        ge=10,
        le=200,
        description="Number of candidates from full-text search"
    )

    K_RERANK: int = Field(
        default=20,
        ge=5,
        le=100,
        description="Number of chunks to rerank after hybrid fusion"
    )

    # ==================== News & Time Filters ====================

    NEWS_RECENT_DAYS: int = Field(
        default=3,
        ge=1,
        le=30,
        description="Default lookback window in days when user asks for 'latest' news"
    )

    NEWS_MAX_AGE_DAYS: int = Field(
        default=365,
        ge=30,
        le=3650,
        description="Max age of news articles in days for time-filtered queries"
    )

    NEWS_CRAWL_MAX_ARTICLES: int = Field(
        default=100,
        ge=10,
        le=1000,
        description="Maximum articles to crawl per news crawl job"
    )

    # ==================== Scheduler Configuration ====================

    SCHEDULER_TIMEZONE: str = Field(
        default="Asia/Ho_Chi_Minh",
        description="Timezone for scheduler jobs"
    )

    NEWS_CRAWL_HOURS: str = Field(
        default="0,6,12,18",
        description="Comma-separated hours for news crawl job (0-23)"
    )

    NEWS_CRAWL_MINUTE: int = Field(
        default=5,
        ge=0,
        le=59,
        description="Minute of hour for news crawl job"
    )

    MARKET_UPDATE_HOUR: int = Field(
        default=9,
        ge=0,
        le=23,
        description="Hour for market data update job"
    )

    MARKET_UPDATE_MINUTE: int = Field(
        default=15,
        ge=0,
        le=59,
        description="Minute of hour for market data update job"
    )

    CLEANUP_DAY: str = Field(
        default="sun",
        description="Day of week for cleanup job (mon, tue, wed, thu, fri, sat, sun)"
    )

    CLEANUP_HOUR: int = Field(
        default=2,
        ge=0,
        le=23,
        description="Hour for cleanup job"
    )

    CLEANUP_MINUTE: int = Field(
        default=0,
        ge=0,
        le=59,
        description="Minute of hour for cleanup job"
    )

    HEALTH_CHECK_INTERVAL_MINUTES: int = Field(
        default=30,
        ge=5,
        le=1440,
        description="Interval in minutes for health check job"
    )

    CACHE_CLEANUP_EXPIRY_DAYS: int = Field(
        default=7,
        ge=1,
        le=30,
        description="Number of days for cache cleanup expiry"
    )

    # Knowledge ingestion (curated financial documents) scheduler

    KNOWLEDGE_INGEST_ENABLED: bool = Field(
        default=True,
        description="Enable scheduled ingestion of curated financial knowledge documents"
    )

    KNOWLEDGE_INGEST_HOURS: str = Field(
        default="3",
        description="Comma-separated hours for knowledge ingestion job (0-23, e.g. '3' or '3,15')"
    )

    KNOWLEDGE_INGEST_MINUTE: int = Field(
        default=10,
        ge=0,
        le=59,
        description="Minute of hour for knowledge ingestion job"
    )

    KNOWLEDGE_INGEST_DAY_OF_WEEK: str = Field(
        default="mon,thu",
        description="Day(s) of week for knowledge ingestion (e.g. '*', 'mon-fri', 'mon,thu')"
    )

    # ==================== Pipeline Optimization Flags ====================

    ENABLE_Z_SCORE_FILTER: bool = Field(
        default=True,
        description="Enable Z-score based filtering in HybridRetriever"
    )

    ENABLE_CLASSIFICATION_RESCUE: bool = Field(
        default=True,
        description="Enable borderline classification rescue in HybridRetriever"
    )

    # ==================== Scoring Thresholds ====================

    Z_SCORE_THRESHOLD: float = Field(
        default=1.5,
        ge=0.0,
        le=5.0,
        description="Z-score threshold for outlier detection"
    )

    CLASSIFICATION_BORDERLINE_Z: float = Field(
        default=0.5,
        ge=0.0,
        le=3.0,
        description="Z-score threshold for borderline classification rescue"
    )

    CLASSIFICATION_THRESHOLD: float = Field(
        default=0.6,
        ge=0.0,
        le=1.0,
        description="Classification confidence threshold"
    )

    RERANK_SCORE_THRESHOLD: float = Field(
        default=0.3,
        ge=0.0,
        le=1.0,
        description="Minimum reranker score for inclusion"
    )

    SIMILARITY_THRESHOLD: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Minimum cosine similarity for retrieval"
    )

    # ==================== LLM Configuration ====================
    # Model priority order (comma-separated): tried in order until one succeeds
    # Available: gpt-4o, gpt-4o-mini, gemini-2.0-flash, gemini-1.5-pro, deepseek-chat, qwen3-vietnamese

    LLM_MODEL_PRIORITY: str = Field(
        default="gpt-4o,gemini-2.0-flash,deepseek-chat,gpt-4o-mini,qwen3-vietnamese",
        description="Comma-separated model priority order for fallback. qwen3-vietnamese moved to end (requires Ollama running)"
    )

    PRIMARY_MODEL: str = Field(
        default="deepseek-chat",
        description="Primary LLM for high-confidence queries"
    )

    SECONDARY_MODEL: str = Field(
        default="gemini-2.0-flash",
        description="Secondary LLM for complex/fallback queries"
    )

    TERTIARY_MODEL: str = Field(
        default="deepseek-chat",
        description="Tertiary LLM fallback"
    )

    # OpenAI
    OPENAI_API_KEY: Optional[str] = Field(
        default=None,
        description="OpenAI API key for GPT models"
    )

    OPENAI_BASE_URL: str = Field(
        default="https://api.openai.com/v1",
        description="OpenAI API base URL"
    )

    # Google Gemini
    GOOGLE_API_KEY: Optional[str] = Field(
        default=None,
        description="Google API key for Gemini"
    )

    GEMINI_API_KEY: Optional[str] = Field(
        default=None,
        description="Gemini API key (alternative to GOOGLE_API_KEY)"
    )

    # Deepseek
    DEEPSEEK_API_KEY: Optional[str] = Field(
        default=None,
        description="Deepseek API key"
    )

    # ==================== Speech-to-Text Configuration ====================

    DEEPGRAM_API_KEY: Optional[str] = Field(
        default=None,
        description="Deepgram API key for STT (better Vietnamese support)"
    )

    STT_PROVIDER: str = Field(
        default="whisper",
        description="Primary STT provider: whisper or deepgram"
    )

    # Local Vietnamese LLM (Ollama)
    VIETNAMESE_LLM_URL: str = Field(
        default="http://localhost:11434",
        description="URL for Vietnamese LLM server (Ollama)"
    )

    LLM_TEMPERATURE: float = Field(default=0.3, ge=0.0, le=2.0)
    # Higher default max tokens to giảm nguy cơ câu trả lời dài bị cắt giữa chừng.
    # Có thể tùy chỉnh qua biến môi trường LLM_MAX_TOKENS nếu cần tiết kiệm chi phí.
    LLM_MAX_TOKENS: int = Field(default=3000, ge=100, le=8000)
    LLM_TIMEOUT: int = Field(
        default=30, ge=5, le=300, description="LLM API timeout in seconds (reduced from 60s for better UX)")

    RAG_QUERY_TIMEOUT: int = Field(
        default=75, ge=30, le=120, description="RAG query timeout in seconds (retrieval + LLM generation with fallback)")

    # ==================== Context Management ====================

    MAX_CONTEXT_CHARS: int = Field(
        default=6000,
        ge=1000,
        le=30000,
        description="Maximum characters in LLM context"
    )

    MAX_CONTEXT_TOKENS: int = Field(
        default=4000,
        ge=500,
        le=8000,
        description="Maximum tokens in LLM context"
    )

    CHUNK_SIZE: int = Field(default=512, ge=128, le=2048)
    CHUNK_OVERLAP: int = Field(default=128, ge=0, le=512)

    # ==================== Caching Configuration ====================

    CACHE_TTL: int = Field(default=3600, ge=60,
                           description="Cache TTL in seconds")
    ENABLE_QUERY_CACHE: bool = Field(default=True)
    ENABLE_EMBEDDING_CACHE: bool = Field(default=True)

    # ==================== Security & Rate Limiting ====================

    SECRET_KEY: str = Field(
        ...,
        description="Secret key for JWT signing. Must be at least 32 characters."
    )
    ALGORITHM: str = Field(default="HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=1800)

    # Admin authentication
    ADMIN_API_KEY: str = Field(
        default="",
        description="Admin API key for protected endpoints. Must be set in production."
    )

    # RAG thresholds (configurable, not hardcoded)
    RAG_CONFIDENCE_LOW: float = Field(default=0.4, ge=0.0, le=1.0)
    RAG_CONFIDENCE_HIGH: float = Field(default=0.7, ge=0.0, le=1.0)
    RAG_COMPLEXITY_THRESHOLD: int = Field(default=100, ge=50, le=500)

    RATE_LIMIT_PER_MINUTE: int = Field(default=60, ge=1, le=1000)
    MAX_QUERY_LENGTH: int = Field(default=500, ge=10, le=5000)
    # Cho phép response dài hơn để phù hợp với LLM_MAX_TOKENS mới.
    MAX_RESPONSE_LENGTH: int = Field(default=3000, ge=100, le=10000)

    # Text2SQL Configuration
    TEXT2SQL_STATEMENT_TIMEOUT: int = Field(
        default=10,
        ge=1,
        le=60,
        description="SQL query timeout in seconds for Text2SQL queries"
    )

    # Rate Limiting Configuration
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(
        default=30,
        ge=1,
        le=1000,
        description="Maximum requests per minute per user/IP"
    )
    RATE_LIMIT_ENABLED: bool = Field(
        default=True,
        description="Enable/disable rate limiting middleware"
    )

    # ==================== Document Parsing (Docling) ====================

    DOCLING_ARTIFACTS_PATH: Optional[str] = Field(
        default=None,
        description="Path to Docling models (default: models/docling-full)"
    )

    DOCLING_TABLE_MODE: str = Field(
        default="accurate",
        description="TableFormer mode: 'accurate' or 'fast'"
    )

    DOCLING_DO_OCR: bool = Field(
        default=False,
        description="Enable OCR within Docling (uses RapidOCR)"
    )

    PDF_BACKEND: str = Field(
        default="auto",
        description="PDF parser backend: 'auto', 'docling', or 'pymupdf'"
    )

    # ==================== File Upload ====================

    MAX_FILE_SIZE: int = Field(
        default=10 * 1024 * 1024,
        description="Maximum file size in bytes (10MB)"
    )
    ALLOWED_EXTENSIONS: List[str] = Field(
        default=[".pdf", ".docx", ".txt", ".csv", ".xlsx", ".md"]
    )
    UPLOAD_DIRECTORY: str = Field(default="./uploads")

    # ==================== Logging ====================

    LOG_LEVEL: str = Field(default="INFO")
    LOG_FORMAT: str = Field(default="json")
    ENABLE_REQUEST_LOGGING: bool = Field(default=True)

    # ==================== Service URLs ====================

    AUTH_SERVICE_URL: str = Field(
        default="http://localhost:8001",
        description="Auth service base URL"
    )

    BUDGET_SERVICE_URL: str = Field(
        default="http://localhost:8002",
        description="Budget service base URL"
    )

    # ==================== CORS Configuration ====================

    CORS_ORIGINS: str = Field(
        default="http://localhost:3001,http://localhost:3000,http://localhost:5173",
        description="Comma-separated list of allowed CORS origins"
    )

    # ==================== Application ====================

    APP_NAME: str = Field(default="FinSight RAG Pipeline")
    APP_VERSION: str = Field(default="1.0.0")
    ENVIRONMENT: str = Field(default="development")
    DEBUG: bool = Field(default=False)

    # ==================== Telemetry / Tracing ====================

    TELEMETRY_ENABLED: bool = Field(
        default=False,
        description="Enable OpenTelemetry tracing (disabled by default)"
    )
    OTLP_ENDPOINT: Optional[str] = Field(
        default=None,
        description="OpenTelemetry collector endpoint (e.g., http://localhost:4317)"
    )
    SERVICE_NAME: str = Field(
        default="fin-ed-service",
        description="Service name for telemetry"
    )

    # ==================== Validators ====================

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        """Keep database URL as-is. Driver conversion is done at connection time."""
        return v

    def get_asyncpg_url(self) -> str:
        """Get database URL in asyncpg format for asyncpg library."""
        url = self.DATABASE_URL
        url = url.replace("postgresql+asyncpg://", "postgresql://")
        url = url.replace("postgresql+psycopg://", "postgresql://")
        url = url.replace("postgresql+psycopg2://", "postgresql://")
        return url

    @field_validator("EMBEDDING_DIM")
    @classmethod
    def validate_embedding_dim(cls, v: int) -> int:
        """Validate embedding dimension is a common size."""
        valid_dims = [384, 512, 768, 1024, 1536, 3072, 4096]
        if v not in valid_dims:
            raise ValueError(f"EMBEDDING_DIM must be one of {valid_dims}")
        return v

    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level is valid."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        v_upper = v.upper()
        if v_upper not in valid_levels:
            raise ValueError(f"LOG_LEVEL must be one of {valid_levels}")
        return v_upper

    @field_validator("ENVIRONMENT")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        """Validate environment setting."""
        valid_envs = ["development", "staging", "production"]
        v_lower = v.lower()
        if v_lower not in valid_envs:
            raise ValueError(f"ENVIRONMENT must be one of {valid_envs}")
        return v_lower

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v: str) -> str:
        """Validate SECRET_KEY is at least 32 characters."""
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        return v

    @field_validator("ADMIN_API_KEY")
    @classmethod
    def validate_admin_api_key(cls, v: str, info: ValidationInfo) -> str:
        """Validate ADMIN_API_KEY is set in production."""
        env = info.data.get("ENVIRONMENT", "development")
        if env == "production" and not v:
            raise ValueError("ADMIN_API_KEY must be set in production")
        return v

    @field_validator("DATABASE_URL", "REDIS_URL", "RABBITMQ_URL")
    @classmethod
    def validate_prod_urls(cls, v: str, info: ValidationInfo) -> str:
        """Reject localhost URLs in production environment."""
        env = info.data.get("ENVIRONMENT", "development")
        if env == "production" and "localhost" in v:
            raise ValueError("Cannot use localhost URLs in production")
        return v

    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.ENVIRONMENT == "production"

    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.ENVIRONMENT == "development"


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance.
    Uses lru_cache to ensure settings are loaded only once.
    """
    return Settings()


# Global settings instance
settings = get_settings()
