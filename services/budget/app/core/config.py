"""
Configuration for Budget Service
"""
try:
    from pydantic_settings import BaseSettings
except ImportError:
    from pydantic import BaseSettings
from pydantic import Field, field_validator


class Settings(BaseSettings):
    """Application settings"""

    # App settings
    APP_NAME: str = Field(default="FinSight Budget Service")
    ENVIRONMENT: str = Field(default="development")
    DEBUG: bool = Field(default=True)
    API_PREFIX: str = Field(default="/api/v1")

    # Database settings - required from environment
    DATABASE_URL: str

    # Security settings - required from environment
    SECRET_KEY: str
    ALGORITHM: str = Field(default="HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=1800)

    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int = Field(default=60, ge=1, le=1000)
    
    # CORS Configuration
    CORS_ORIGINS: str = Field(
        default="http://localhost:3001,http://localhost:3000,http://localhost:5173",
        description="Comma-separated list of allowed CORS origins"
    )

    # Service URLs
    FINED_SERVICE_URL: str = Field(
        default="http://localhost:8003",
        description="Financial Education service URL"
    )
    BUDGET_SERVICE_URL: str = Field(
        default="http://localhost:8002",
        description="Budget service URL (for callbacks)"
    )

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v, info):
        env = info.data.get("ENVIRONMENT", "development")
        if env == "production" and "localhost" in v:
            raise ValueError("Cannot use localhost DB in production")
        return v

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v):
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        return v

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"


def get_settings() -> Settings:
    """Get settings instance"""
    return Settings()


# Global settings instance
settings = get_settings()
