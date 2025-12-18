"""
Budget Service Database Configuration
=====================================
Uses schema-specific access with per-service database user.
Search path is configured via DB_SCHEMA environment variable.
"""
import os
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from .config import settings

# Get schema from environment (set in docker-compose.yml)
DB_SCHEMA = os.getenv("DB_SCHEMA", "budget")

# PostgreSQL configuration with connection pooling
# Enable SQL logging for debugging (can be controlled via LOG_SQL env var)
LOG_SQL = os.getenv("LOG_SQL", "false").lower() == "true"
engine = create_engine(
    settings.DATABASE_URL,
    pool_size=20,
    max_overflow=30,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=LOG_SQL or os.getenv("ENVIRONMENT") == "development"
)


@event.listens_for(engine, "connect")
def set_search_path(dbapi_conn, connection_record):
    """
    Set PostgreSQL search_path on every new connection.
    This ensures SQLAlchemy models resolve to the correct schema
    without needing explicit schema prefixes in model definitions.
    """
    cursor = dbapi_conn.cursor()
    cursor.execute(f'SET search_path TO "{DB_SCHEMA}", public')
    cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_database():
    """Database dependency for FastAPI"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db():
    """Alias for get_database (common convention)"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
