"""
Fin-Ed Service Database Configuration
======================================
Uses schema-specific access with per-service database user.
Search path is configured via DB_SCHEMA environment variable.

This service owns the fin_ed schema for RAG/pgvector tables.
"""
import os
from sqlalchemy import create_engine, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# Get schema from environment (set in docker-compose.yml)
DB_SCHEMA = os.getenv("DB_SCHEMA", "fin_ed")

# Convert async URL to sync for SQLAlchemy session
db_url = settings.DATABASE_URL.replace("+asyncpg", "+psycopg2").replace("+psycopg", "+psycopg2")

# PostgreSQL configuration with connection pooling
engine = create_engine(
    db_url,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=os.getenv("ENVIRONMENT") == "development"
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

Base = declarative_base()


def get_db():
    """Database dependency for FastAPI"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db_session():
    """Alias for compatibility"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_database():
    """Alias for get_db (common convention)"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
