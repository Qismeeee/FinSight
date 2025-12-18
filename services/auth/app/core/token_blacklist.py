"""
Token blacklist for logout functionality
Store revoked tokens in Redis or database
"""
import redis
from datetime import datetime, timedelta
import os

# Redis connection for token blacklist
try:
    redis_client = redis.Redis(
        host=os.getenv("REDIS_HOST", "redis"),
        port=int(os.getenv("REDIS_PORT", "6379")),
        decode_responses=True,
        socket_connect_timeout=1,  # Quick timeout
        socket_timeout=1,
        retry_on_timeout=False
    )
    # Test connection
    redis_client.ping()
    REDIS_AVAILABLE = True
    print("✅ Redis connection successful")
except (redis.ConnectionError, redis.TimeoutError) as e:
    print(f"⚠️  Redis not available, token blacklist disabled: {e}")
    redis_client = None
    REDIS_AVAILABLE = False

def revoke_token(token: str, expires_in: int):
    """Add token to blacklist"""
    if REDIS_AVAILABLE and redis_client:
        try:
            redis_client.setex(f"blacklist:{token}", expires_in, "revoked")
        except (redis.ConnectionError, redis.TimeoutError):
            # Silently fail if Redis is down
            pass

def is_token_revoked(token: str) -> bool:
    """Check if token is blacklisted"""
    if not REDIS_AVAILABLE or not redis_client:
        # Without Redis, tokens are never revoked (acceptable for development)
        return False
    
    try:
        return bool(redis_client.exists(f"blacklist:{token}"))
    except (redis.ConnectionError, redis.TimeoutError):
        # If Redis is down, assume token is not revoked
        return False