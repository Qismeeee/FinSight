"""
Database configuration and session management for FinSight RAG pipeline.
Uses SQLAlchemy 2.x async engine with asyncpg driver.
"""

from typing import AsyncGenerator, Optional
from contextlib import asynccontextmanager
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import declarative_base
from sqlalchemy.pool import NullPool, QueuePool
from sqlalchemy import event, text
import logging

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Declarative base for ORM models
Base = declarative_base()

# Global engine and session factory
_engine: Optional[AsyncEngine] = None
_async_session_factory: Optional[async_sessionmaker[AsyncSession]] = None


def get_engine() -> AsyncEngine:
    """
    Get or create the global async database engine.
    
    Returns:
        AsyncEngine: SQLAlchemy async engine instance
        
    Raises:
        RuntimeError: If engine is not initialized
    """
    global _engine
    if _engine is None:
        raise RuntimeError(
            "Database engine not initialized. Call init_db() first."
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """
    Get the global async session factory.
    
    Returns:
        async_sessionmaker: SQLAlchemy async session factory
        
    Raises:
        RuntimeError: If session factory is not initialized
    """
    global _async_session_factory
    if _async_session_factory is None:
        raise RuntimeError(
            "Session factory not initialized. Call init_db() first."
        )
    return _async_session_factory


async def init_db() -> None:
    """
    Initialize database engine and session factory.
    Should be called once during application startup.
    
    Creates:
        - Async database engine with connection pooling
        - Async session factory for creating database sessions
        - Installs pgvector extension if not exists
    """
    global _engine, _async_session_factory
    
    settings = get_settings()
    
    # Determine pool class based on environment
    pool_class = QueuePool if settings.is_production() else NullPool
    
    # Create async engine with connection pooling
    _engine = create_async_engine(
        settings.DATABASE_URL,
        echo=settings.DB_ECHO,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        pool_recycle=settings.DB_POOL_RECYCLE,
        pool_pre_ping=True,  # Verify connections before using
        poolclass=pool_class,
        connect_args={
            "server_settings": {
                "application_name": settings.APP_NAME,
                "jit": "off",  # Disable JIT for faster small queries
            },
            "command_timeout": 60,
            "timeout": 10,
        },
    )
    
    # Create async session factory
    _async_session_factory = async_sessionmaker(
        _engine,
        class_=AsyncSession,
        expire_on_commit=False,  # Don't expire objects after commit
        autoflush=False,  # Manual flush control for better performance
        autocommit=False,
    )
    
    # Register event listeners
    _register_event_listeners(_engine)
    
    # Initialize pgvector extension
    await _init_pgvector_extension()
    
    logger.info(
        "Database initialized: pool_size=%d, max_overflow=%d",
        settings.DB_POOL_SIZE,
        settings.DB_MAX_OVERFLOW,
    )


async def _init_pgvector_extension() -> None:
    """
    Initialize pgvector extension in the database.
    Silently succeeds if extension already exists.
    """
    try:
        async with get_session() as session:
            await session.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            await session.commit()
            logger.info("pgvector extension initialized")
    except Exception as e:
        logger.warning(f"Could not initialize pgvector extension: {e}")


def _register_event_listeners(engine: AsyncEngine) -> None:
    """
    Register SQLAlchemy event listeners for monitoring and debugging.
    
    Args:
        engine: AsyncEngine instance to attach listeners to
    """
    @event.listens_for(engine.sync_engine, "connect")
    def receive_connect(dbapi_conn, connection_record):
        """Log new database connections."""
        logger.debug("New database connection established")
    
    @event.listens_for(engine.sync_engine, "checkout")
    def receive_checkout(dbapi_conn, connection_record, connection_proxy):
        """Log connection checkout from pool."""
        logger.debug("Connection checked out from pool")
    
    @event.listens_for(engine.sync_engine, "checkin")
    def receive_checkin(dbapi_conn, connection_record):
        """Log connection return to pool."""
        logger.debug("Connection returned to pool")


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Async context manager for database sessions.
    Automatically handles commit/rollback and cleanup.
    
    Usage:
        async with get_session() as session:
            result = await session.execute(query)
            await session.commit()
    
    Yields:
        AsyncSession: SQLAlchemy async session
        
    Raises:
        RuntimeError: If session factory is not initialized
    """
    factory = get_session_factory()
    session = factory()
    
    try:
        yield session
        await session.commit()
    except Exception as e:
        await session.rollback()
        logger.error(f"Database session error: {e}", exc_info=True)
        raise
    finally:
        await session.close()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency injection helper for FastAPI routes.
    
    Usage:
        @app.get("/items")
        async def get_items(db: AsyncSession = Depends(get_db)):
            result = await db.execute(select(Item))
            return result.scalars().all()
    
    Yields:
        AsyncSession: SQLAlchemy async session
    """
    async with get_session() as session:
        yield session


async def close_db() -> None:
    """
    Close database engine and cleanup connections.
    Should be called during application shutdown.
    """
    global _engine, _async_session_factory
    
    if _engine is not None:
        await _engine.dispose()
        logger.info("Database engine disposed")
        _engine = None
        _async_session_factory = None


async def check_db_health() -> bool:
    """
    Check database connectivity and health.
    
    Returns:
        bool: True if database is healthy, False otherwise
    """
    try:
        async with get_session() as session:
            result = await session.execute(text("SELECT 1"))
            result.scalar()
            return True
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return False


async def get_db_stats() -> dict:
    """
    Get database connection pool statistics.
    
    Returns:
        dict: Connection pool statistics including size, overflow, etc.
    """
    engine = get_engine()
    pool = engine.pool
    
    return {
        "pool_size": pool.size(),
        "checked_in": pool.checkedin(),
        "checked_out": pool.checkedout(),
        "overflow": pool.overflow(),
        "total_connections": pool.size() + pool.overflow(),
    }


# Utility function for creating tables (mainly for testing)
async def create_all_tables() -> None:
    """
    Create all tables defined in ORM models.
    WARNING: Should only be used in development/testing.
    Use Alembic migrations for production.
    """
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("All tables created")


async def drop_all_tables() -> None:
    """
    Drop all tables defined in ORM models.
    WARNING: Destructive operation. Use with extreme caution.
    """
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    logger.warning("All tables dropped")
