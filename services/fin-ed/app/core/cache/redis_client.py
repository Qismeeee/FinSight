"""
Async Redis client with connection pooling for FinSight RAG.

Features:
- Lazy initialization with connection pooling
- Health check and reconnection
- Graceful shutdown
"""

import logging
from typing import Optional
import redis.asyncio as redis
from redis.asyncio.connection import ConnectionPool

from app.core.config import settings

logger = logging.getLogger(__name__)

# Global connection pool and client
_pool: Optional[ConnectionPool] = None
_redis: Optional[redis.Redis] = None


async def get_redis() -> redis.Redis:
    """
    Get async Redis client with connection pooling.
    
    Uses lazy initialization - connection is created on first use.
    Connection pool is reused across all requests.
    
    Returns:
        redis.Redis: Async Redis client instance
        
    Raises:
        redis.RedisError: If connection fails
    """
    global _pool, _redis
    
    if _redis is not None:
        try:
            await _redis.ping()
            return _redis
        except redis.RedisError:
            logger.warning("Redis connection lost, reconnecting...")
            _redis = None
            _pool = None
    
    if _pool is None:
        _pool = ConnectionPool.from_url(
            settings.REDIS_URL,
            max_connections=20,
            decode_responses=False,  # Keep bytes for binary data
            socket_timeout=5.0,
            socket_connect_timeout=5.0,
            retry_on_timeout=True,
        )
        logger.info(f"Redis connection pool created: {settings.REDIS_URL}")
    
    if _redis is None:
        _redis = redis.Redis(connection_pool=_pool)
        
        # Verify connection
        try:
            await _redis.ping()
            logger.info("Redis connection established successfully")
        except redis.RedisError as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
    
    return _redis


async def close_redis() -> None:
    """
    Close Redis connection and pool gracefully.
    
    Should be called during application shutdown.
    """
    global _pool, _redis
    
    if _redis is not None:
        try:
            await _redis.close()
            logger.info("Redis connection closed")
        except Exception as e:
            logger.warning(f"Error closing Redis connection: {e}")
        _redis = None
    
    if _pool is not None:
        try:
            await _pool.disconnect()
            logger.info("Redis connection pool disconnected")
        except Exception as e:
            logger.warning(f"Error disconnecting Redis pool: {e}")
        _pool = None


async def health_check() -> bool:
    """
    Check Redis connection health.
    
    Returns:
        bool: True if Redis is healthy, False otherwise
    """
    try:
        r = await get_redis()
        await r.ping()
        return True
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        return False
