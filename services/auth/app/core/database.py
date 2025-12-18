"""
Auth Service Database Configuration
====================================
Uses schema-specific access with per-service database user.
Search path is configured via DB_SCHEMA environment variable.
"""
import os
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database configuration - PostgreSQL ONLY for consistency
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("CRITICAL: DATABASE_URL environment variable must be set!")

# Get schema from environment (set in docker-compose.yml)
DB_SCHEMA = os.getenv("DB_SCHEMA", "auth")

# Validate database URL in production
if os.getenv("ENVIRONMENT") == "production":
    if "localhost" in DATABASE_URL or "127.0.0.1" in DATABASE_URL:
        raise ValueError("CRITICAL: Production database cannot use localhost!")
    if any(pwd in DATABASE_URL for pwd in ["finsight123", "password", "postgres"]):
        raise ValueError("CRITICAL: Change default database password for production!")

# PostgreSQL configuration with connection pooling
engine = create_engine(
    DATABASE_URL,
    pool_size=20,
    max_overflow=30,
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
