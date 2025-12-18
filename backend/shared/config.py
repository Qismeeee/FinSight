"""
Shared configuration management for all microservices.
Loads environment variables with validation and type safety.
"""
from typing import Literal, Optional
from pydantic_settings import BaseSettings
from pydantic import Field, validator
import os


class Settings(BaseSettings):
    """Application settings with environment variable support."""

    # Environment
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = False

    # AI/ML Configuration
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    cohere_api_key: Optional[str] = None

    llm_provider: Literal["openai", "anthropic", "cohere"] = "openai"
    llm_model: str = "gpt-4-turbo-preview"
    embedding_model: str = "text-embedding-3-large"
    embedding_dimension: int = 3072

    # Vector Database
    vector_db_type: Literal["qdrant", "chroma", "pinecone"] = "qdrant"
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_collection_name: str = "finsight_education"
    qdrant_api_key: Optional[str] = None

    # PostgreSQL
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "finsight"
    postgres_user: str = "finsight_user"
    postgres_password: str = ""

    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: Optional[str] = None
    redis_db: int = 0

    # JWT
    jwt_secret_key: str = Field(..., min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    jwt_refresh_token_expire_days: int = 7

    # Service Ports
    fin_ed_rag_port: int = 8007
    auth_service_port: int = 8001
    budget_service_port: int = 8002
    report_service_port: int = 8008

    # RAG Configuration
    rag_chunk_size: int = 1000
    rag_chunk_overlap: int = 200
    rag_top_k_retrieval: int = 5
    rag_relevance_threshold: float = 0.7
    rag_rerank_top_k: int = 3
    rag_max_context_length: int = 8000

    # LLM Generation
    llm_temperature: float = 0.3
    llm_max_tokens: int = 1500
    llm_top_p: float = 0.9
    llm_frequency_penalty: float = 0.0
    llm_presence_penalty: float = 0.0

    # Rate Limiting
    rate_limit_per_minute: int = 20
    rate_limit_per_hour: int = 100

    # Document Processing
    max_pdf_size_mb: int = 10
    allowed_file_types: str = "pdf,txt,md"
    document_storage_path: str = "/data/documents"

    # Monitoring
    log_level: str = "INFO"
    sentry_dsn: Optional[str] = None
    prometheus_port: int = 9090

    # CORS
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    cors_allow_credentials: bool = True

    # Feature Flags
    enable_pdf_processing: bool = True
    enable_chart_generation: bool = True
    enable_user_personalization: bool = True
    enable_citation_tracking: bool = True
    enable_streaming_responses: bool = True

    # Citation Configuration
    min_citation_relevance: float = 0.6
    max_citations_per_response: int = 5
    citation_verification_enabled: bool = True

    # Chart Generation
    chart_api_provider: Literal["plotly", "matplotlib", "d3"] = "plotly"
    chart_max_data_points: int = 1000

    @property
    def database_url(self) -> str:
        """Construct PostgreSQL connection URL."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        """Construct Redis connection URL."""
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS origins from comma-separated string."""
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def allowed_file_types_list(self) -> list[str]:
        """Parse allowed file types from comma-separated string."""
        return [ft.strip() for ft in self.allowed_file_types.split(",")]

    @validator("jwt_secret_key")
    def validate_jwt_secret(cls, v):
        """Ensure JWT secret is strong enough."""
        if len(v) < 32:
            raise ValueError("JWT secret key must be at least 32 characters")
        return v

    @validator("openai_api_key", "anthropic_api_key", "cohere_api_key")
    def validate_api_keys(cls, v, values, field):
        """Ensure the selected LLM provider has an API key."""
        llm_provider = values.get("llm_provider")
        if llm_provider == "openai" and field.name == "openai_api_key" and not v:
            raise ValueError("OpenAI API key required when using OpenAI provider")
        if llm_provider == "anthropic" and field.name == "anthropic_api_key" and not v:
            raise ValueError("Anthropic API key required when using Anthropic provider")
        if llm_provider == "cohere" and field.name == "cohere_api_key" and not v:
            raise ValueError("Cohere API key required when using Cohere provider")
        return v

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"


# Global settings instance
settings = Settings()
