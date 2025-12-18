"""
HTTP client for Auth service.
Handles user profile fetching with graceful error handling,
retry logic, and exponential backoff.
"""

import asyncio
import logging
from typing import Optional, Dict, Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 10.0
DEFAULT_MAX_RETRIES = 2


class AuthClient:
    """Async HTTP client for Auth service with retry and timeout support."""
    
    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES
    ):
        self.base_url = (base_url or settings.AUTH_SERVICE_URL).rstrip("/")
        self.timeout = httpx.Timeout(timeout)
        self.max_retries = max_retries
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
                headers={"Content-Type": "application/json"}
            )
        return self._client
    
    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None
    
    async def _request_with_retry(
        self,
        method: str,
        url: str,
        **kwargs
    ) -> Optional[httpx.Response]:
        """
        Execute HTTP request with retry logic and exponential backoff.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            url: URL path
            **kwargs: Additional arguments for httpx request
            
        Returns:
            httpx.Response or None if all retries failed
        """
        last_error: Optional[Exception] = None
        
        for attempt in range(self.max_retries + 1):
            try:
                client = await self._get_client()
                response = await client.request(method, url, **kwargs)
                return response
                
            except httpx.TimeoutException as e:
                last_error = e
                logger.warning(
                    f"Auth service timeout (attempt {attempt + 1}/{self.max_retries + 1}): {url}"
                )
            except httpx.RequestError as e:
                last_error = e
                logger.warning(
                    f"Auth service request error (attempt {attempt + 1}/{self.max_retries + 1}): {e}"
                )
            except Exception as e:
                last_error = e
                logger.error(f"Unexpected error in auth request: {e}")
                break
            
            if attempt < self.max_retries:
                backoff = 0.5 * (2 ** attempt)
                logger.debug(f"Retrying auth request in {backoff}s...")
                await asyncio.sleep(backoff)
        
        logger.warning(
            f"Auth request failed after {self.max_retries + 1} attempts: "
            f"url={url}, error={last_error}"
        )
        return None
    
    async def get_user_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetch user profile from Auth service.
        
        Args:
            user_id: User ID to fetch profile for
            
        Returns:
            User profile dict or None if unavailable
        """
        try:
            response = await self._request_with_retry(
                "GET",
                f"/internal/users/{user_id}/profile"
            )
            
            if response is None:
                return None
            
            if response.status_code == 200:
                data = response.json()
                logger.debug(f"Fetched profile for user {user_id}")
                return data
            elif response.status_code == 404:
                logger.warning(f"User profile not found: {user_id}")
                return None
            else:
                logger.error(
                    f"Auth service error: status={response.status_code}, "
                    f"body={response.text[:200]}"
                )
                return None
                
        except Exception as e:
            logger.error(f"Unexpected error fetching user profile: {e}")
            return None
    
    async def __aenter__(self) -> "AuthClient":
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()
