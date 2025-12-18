"""
Rate limiting middleware using Redis sliding window algorithm.
"""

import logging
import time
from typing import Optional, Callable

from fastapi import Request, HTTPException
from fastapi.responses import Response
from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

SKIP_PATHS = {"/health", "/", "/docs", "/redoc", "/openapi.json"}


class RateLimiter:
    """
    Redis-based rate limiter using sliding window algorithm.
    
    Provides:
    - Per-user or per-IP rate limiting
    - Sliding window for accurate rate tracking
    - Graceful degradation when Redis is unavailable
    - X-RateLimit-* headers in responses
    """
    
    def __init__(
        self,
        redis_url: str,
        requests_per_minute: int = 30,
        enabled: bool = True
    ):
        """
        Initialize rate limiter.
        
        Args:
            redis_url: Redis connection URL
            requests_per_minute: Maximum requests allowed per minute
            enabled: Whether rate limiting is enabled
        """
        self.redis_url = redis_url
        self.requests_per_minute = requests_per_minute
        self.enabled = enabled
        self._redis: Optional[Redis] = None
        self._connection_failed = False
    
    async def _get_redis(self) -> Optional[Redis]:
        """Get or create Redis connection."""
        if self._redis is None and not self._connection_failed:
            try:
                self._redis = Redis.from_url(
                    self.redis_url,
                    decode_responses=True,
                    socket_connect_timeout=2,
                    socket_timeout=2
                )
                await self._redis.ping()
                logger.info("Rate limiter connected to Redis")
            except RedisError as e:
                logger.warning(f"Rate limiter Redis connection failed: {e}")
                self._connection_failed = True
                self._redis = None
        return self._redis
    
    async def check_rate_limit(self, key: str) -> tuple[bool, int, int]:
        """
        Check if request is within rate limit using sliding window.
        
        Args:
            key: Unique identifier (user_id or IP)
            
        Returns:
            Tuple of (allowed, remaining, reset_time)
        """
        redis = await self._get_redis()
        
        if redis is None:
            return True, self.requests_per_minute, 60
        
        try:
            now = time.time()
            window_start = now - 60
            rate_key = f"rate_limit:{key}"
            
            pipe = redis.pipeline()
            pipe.zremrangebyscore(rate_key, 0, window_start)
            pipe.zcard(rate_key)
            pipe.zadd(rate_key, {str(now): now})
            pipe.expire(rate_key, 120)
            
            results = await pipe.execute()
            request_count = results[1]
            
            remaining = max(0, self.requests_per_minute - request_count - 1)
            reset_time = int(now + 60)
            
            if request_count >= self.requests_per_minute:
                await redis.zrem(rate_key, str(now))
                return False, 0, reset_time
            
            return True, remaining, reset_time
            
        except RedisError as e:
            logger.warning(f"Rate limit check failed: {e}")
            return True, self.requests_per_minute, int(time.time()) + 60
    
    def _get_client_key(self, request: Request) -> str:
        """
        Get unique client identifier from request.
        
        Prioritizes user_id from state, falls back to IP.
        """
        if hasattr(request.state, "user_id") and request.state.user_id:
            return f"user:{request.state.user_id}"
        
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            ip = forwarded.split(",")[0].strip()
        else:
            ip = request.client.host if request.client else "unknown"
        
        return f"ip:{ip}"
    
    async def get_middleware(self) -> Callable:
        """
        Get rate limiting middleware function.
        
        Returns:
            Middleware function for FastAPI
        """
        async def rate_limit_middleware(request: Request, call_next) -> Response:
            if not self.enabled:
                return await call_next(request)
            
            if request.url.path in SKIP_PATHS:
                return await call_next(request)
            
            client_key = self._get_client_key(request)
            allowed, remaining, reset_time = await self.check_rate_limit(client_key)
            
            if not allowed:
                logger.warning(f"Rate limit exceeded for {client_key}")
                raise HTTPException(
                    status_code=429,
                    detail="Rate limit exceeded. Please try again later.",
                    headers={
                        "X-RateLimit-Limit": str(self.requests_per_minute),
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": str(reset_time),
                        "Retry-After": "60"
                    }
                )
            
            response = await call_next(request)
            
            response.headers["X-RateLimit-Limit"] = str(self.requests_per_minute)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            response.headers["X-RateLimit-Reset"] = str(reset_time)
            
            return response
        
        return rate_limit_middleware
    
    async def close(self) -> None:
        """Close Redis connection."""
        if self._redis:
            await self._redis.close()
            self._redis = None
