"""
HTTP client for Budget service.
Handles budget aggregates and transaction fetching with graceful error handling,
retry logic, and exponential backoff.

Uses internal API key for service-to-service authentication.
"""

import asyncio
import logging
import os
from typing import Optional, Dict, Any, List

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 10.0
DEFAULT_MAX_RETRIES = 2

# Internal API key for service-to-service communication
INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY", "internal-dev-key-change-in-prod")


class BudgetClient:
    """Async HTTP client for Budget service with retry and timeout support."""
    
    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES
    ):
        self.base_url = (base_url or settings.BUDGET_SERVICE_URL).rstrip("/")
        self.timeout = httpx.Timeout(timeout)
        self.max_retries = max_retries
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
                headers={
                    "Content-Type": "application/json",
                    "X-Internal-API-Key": INTERNAL_API_KEY
                }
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
                    f"Budget service timeout (attempt {attempt + 1}/{self.max_retries + 1}): {url}"
                )
            except httpx.RequestError as e:
                last_error = e
                logger.warning(
                    f"Budget service request error (attempt {attempt + 1}/{self.max_retries + 1}): {e}"
                )
            except Exception as e:
                last_error = e
                logger.error(f"Unexpected error in budget request: {e}")
                break
            
            if attempt < self.max_retries:
                backoff = 0.5 * (2 ** attempt)
                logger.debug(f"Retrying budget request in {backoff}s...")
                await asyncio.sleep(backoff)
        
        logger.warning(
            f"Budget request failed after {self.max_retries + 1} attempts: "
            f"url={url}, error={last_error}"
        )
        return None
    
    async def get_user_aggregates(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetch user budget aggregates from Budget service.
        
        Args:
            user_id: User ID to fetch aggregates for
            
        Returns:
            Aggregates dict with monthly_income, avg_expense, top_categories, budget_status
            or None if unavailable
        """
        try:
            response = await self._request_with_retry(
                "GET",
                f"/internal/ai/users/{user_id}/aggregates"
            )
            
            if response is None:
                return None
            
            if response.status_code == 200:
                data = response.json()
                logger.debug(f"Fetched aggregates for user {user_id}")
                return data
            elif response.status_code == 404:
                logger.warning(f"User aggregates not found: {user_id}")
                return None
            else:
                logger.error(
                    f"Budget service error: status={response.status_code}, "
                    f"body={response.text[:200]}"
                )
                return None
                
        except Exception as e:
            logger.error(f"Unexpected error fetching aggregates: {e}")
            return None
    
    async def get_user_transactions(
        self,
        user_id: str,
        limit: int = 50,
        time_range: str = "month"
    ) -> Optional[List[Dict[str, Any]]]:
        """
        Fetch recent user transactions from Budget service.
        
        Args:
            user_id: User ID to fetch transactions for
            limit: Maximum number of transactions to fetch
            time_range: Time range filter (day, week, month, year)
            
        Returns:
            List of transaction dicts or None if unavailable
        """
        try:
            params = {"limit": limit, "time_range": time_range}
            response = await self._request_with_retry(
                "GET",
                f"/internal/ai/users/{user_id}/transactions",
                params=params
            )
            
            if response is None:
                return None
            
            if response.status_code == 200:
                data = response.json()
                transactions = data.get("transactions", data) if isinstance(data, dict) else data
                logger.debug(f"Fetched {len(transactions)} transactions for user {user_id}")
                return transactions
            elif response.status_code == 404:
                logger.warning(f"User transactions not found: {user_id}")
                return None
            else:
                logger.error(
                    f"Budget service error: status={response.status_code}, "
                    f"body={response.text[:200]}"
                )
                return None
                
        except Exception as e:
            logger.error(f"Unexpected error fetching transactions: {e}")
            return None
    
    async def __aenter__(self) -> "BudgetClient":
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()
