"""
Configuration settings for Report Service
"""

import os
from typing import Optional


class Settings:
    """Application settings"""
    
    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql://finsight:password@localhost:5432/finsight"
    )
    
    # Authentication
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "your-secret-key-here")
    JWT_ALGORITHM: str = "HS256"
    
    # Service
    SERVICE_NAME: str = "report-service"
    SERVICE_VERSION: str = "1.0.0"
    SERVICE_PORT: int = int(os.getenv("PORT", "8008"))
    
    # Query limits
    MAX_QUERY_LENGTH: int = 500
    MAX_RESULT_ROWS: int = 1000
    PREVIEW_ROWS: int = 5
    
    # Token settings
    EXECUTION_TOKEN_EXPIRY_MINUTES: int = 30
    
    # Export settings
    MAX_EXPORT_ROWS_PDF: int = 50
    MAX_EXPORT_ROWS_EXCEL: int = 100000
    
    # Security
    ALLOWED_SQL_OPERATIONS: list = [
        "SELECT", "WITH", "GROUP BY", "ORDER BY", 
        "HAVING", "LIMIT", "OFFSET", "JOIN", "WHERE"
    ]
    
    FORBIDDEN_SQL_PATTERNS: list = [
        "DELETE", "DROP", "TRUNCATE", "ALTER", "CREATE",
        "INSERT", "UPDATE", "MERGE", "EXECUTE", "EXEC"
    ]
    
    # Rate limiting
    QUERIES_PER_MINUTE: int = 10
    REPORTS_PER_HOUR: int = 50
    
    @property
    def is_development(self) -> bool:
        return os.getenv("ENVIRONMENT", "development") == "development"
    
    @property
    def is_production(self) -> bool:
        return os.getenv("ENVIRONMENT", "development") == "production"


# Global settings instance
settings = Settings()