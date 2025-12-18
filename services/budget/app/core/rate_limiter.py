"""
Rate limiting middleware for budget service
"""
from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from typing import Dict, Optional
from datetime import datetime, timedelta
import asyncio
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, max_requests: int = 100, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = defaultdict(deque)
        self.blocked_ips = {}
    
    def _cleanup_old_requests(self, client_ip: str):
        """Remove requests older than window"""
        now = datetime.now()
        cutoff = now - timedelta(seconds=self.window_seconds)
        
        while self.requests[client_ip] and self.requests[client_ip][0] < cutoff:
            self.requests[client_ip].popleft()
    
    def is_allowed(self, client_ip: str) -> bool:
        """Check if request is allowed"""
        now = datetime.now()
        
        # Check if IP is temporarily blocked
        if client_ip in self.blocked_ips:
            if now < self.blocked_ips[client_ip]:
                return False
            else:
                del self.blocked_ips[client_ip]
        
        self._cleanup_old_requests(client_ip)
        
        if len(self.requests[client_ip]) >= self.max_requests:
            # Block IP for 5 minutes on rate limit exceeded
            self.blocked_ips[client_ip] = now + timedelta(minutes=5)
            return False
        
        self.requests[client_ip].append(now)
        return True


# Global rate limiter instances
general_limiter = RateLimiter(max_requests=100, window_seconds=60)
auth_limiter = RateLimiter(max_requests=5, window_seconds=60)  # Stricter for auth endpoints


async def rate_limit_middleware(request: Request, call_next):
    """Rate limiting middleware"""
    client_ip = request.client.host
    
    # Use stricter limits for auth endpoints
    if "/auth" in str(request.url):
        limiter = auth_limiter
    else:
        limiter = general_limiter
    
    if not limiter.is_allowed(client_ip):
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": "Rate limit exceeded. Please try again later."}
        )
    
    response = await call_next(request)
    return response


def rate_limit_dependency(request: Request):
    """FastAPI dependency for rate limiting"""
    client_ip = request.client.host
    
    if not general_limiter.is_allowed(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please try again later."
        )