"""
Cached LLM Client with Redis caching layer.

Wraps LLMClient with transparent caching:
- LLM responses cached for 2 hours
- Cache key includes question + chunk IDs + model + corpus version
- Graceful fallback on cache failures
"""

import logging
import time
from typing import List, Dict, Union, AsyncGenerator, Optional, Any

from .client import LLMClient, LLMResponse
from .prompts import FALLBACK_MESSAGE_VI
from ..cache.layers import get_llm_cache, LLMAnswerCache
from ..config import settings

logger = logging.getLogger(__name__)


class CachedLLMClient:
    """
    LLM Client with Redis caching layer.
    
    Wraps LLMClient and adds caching for generated answers.
    Cache key includes question + chunk IDs to ensure different
    contexts produce different cache entries.
    
    Features:
    - Transparent cache-aside pattern
    - Corpus version tracking for invalidation
    - Configurable via ENABLE_QUERY_CACHE
    - Preserves streaming capability (cache bypass for streams)
    - Graceful degradation on cache failures
    """
    
    def __init__(self, llm_client: Optional[LLMClient] = None):
        """
        Initialize cached LLM client.
        
        Args:
            llm_client: Optional underlying LLM client (creates new if None)
        """
        self._client = llm_client
        self._cache: Optional[LLMAnswerCache] = None
        
        logger.info("CachedLLMClient initialized")
    
    @property
    def client(self) -> LLMClient:
        """Get underlying LLM client."""
        if self._client is None:
            self._client = LLMClient()
        return self._client
    
    @property
    def cache(self) -> LLMAnswerCache:
        """Get LLM answer cache instance."""
        if self._cache is None:
            self._cache = get_llm_cache()
        return self._cache
    
    @property
    def model_used(self) -> str:
        """Get last model used."""
        return getattr(self.client, 'model_used', 'unknown')
    
    @property
    def primary_model(self) -> str:
        """Get primary model."""
        return self.client.primary_model
    
    @property
    def secondary_model(self) -> str:
        """Get secondary model."""
        return self.client.secondary_model
    
    def _select_model(self, confidence: float, complexity: str) -> str:
        """Select model based on confidence and complexity."""
        return self.client._select_model(confidence, complexity)
    
    async def generate(
        self,
        prompt: str = None,
        messages: List[Dict] = None,
        stream: bool = False,
        confidence: float = 1.0,
        complexity: str = "normal",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        chunk_ids: Optional[List[str]] = None,
        question: Optional[str] = None,
        skip_cache: bool = False
    ) -> Union[LLMResponse, AsyncGenerator[str, None]]:
        """
        Generate response with caching.
        
        Cache is bypassed for:
        - Streaming responses
        - When skip_cache=True
        - When chunk_ids or question not provided
        
        Args:
            prompt: Single prompt string
            messages: List of message dicts
            stream: Whether to stream response (cache bypassed)
            confidence: Retrieval confidence (0-1)
            complexity: Query complexity ("normal" or "high")
            temperature: Override default temperature
            max_tokens: Override default max tokens
            chunk_ids: IDs of retrieved chunks (for cache key)
            question: Original user question (for cache key)
            skip_cache: Force bypass cache
            
        Returns:
            LLMResponse object or AsyncGenerator if streaming
        """
        # Bypass cache for streaming
        if stream:
            return await self.client.generate(
                prompt=prompt,
                messages=messages,
                stream=True,
                confidence=confidence,
                complexity=complexity,
                temperature=temperature,
                max_tokens=max_tokens
            )
        
        # Determine model for cache key
        selected_model = self._select_model(confidence, complexity)
        
        # Try cache if we have question and chunk_ids
        can_cache = (
            settings.ENABLE_QUERY_CACHE
            and not skip_cache
            and question is not None
            and chunk_ids is not None
            and len(chunk_ids) > 0
        )
        
        if can_cache:
            try:
                cached = await self.cache.get(
                    question=question,
                    chunk_ids=chunk_ids,
                    model=selected_model
                )
                
                if cached is not None:
                    logger.info(
                        f"LLM cache HIT: '{question[:50]}...', "
                        f"model={selected_model}"
                    )
                    # Reconstruct LLMResponse from cached data
                    return LLMResponse(
                        answer=cached.get("answer", ""),
                        model_used=cached.get("model_used", selected_model),
                        tokens_used=cached.get("tokens_used", 0),
                        confidence_adjusted=cached.get("confidence_adjusted", confidence),
                        latency_ms=cached.get("latency_ms", 0),
                        success=True,
                        error=None
                    )
                    
            except Exception as e:
                logger.warning(f"LLM cache get failed: {e}")
        
        # Cache miss - generate response
        start_time = time.time()
        
        response = await self.client.generate(
            prompt=prompt,
            messages=messages,
            stream=False,
            confidence=confidence,
            complexity=complexity,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        # Cache successful responses
        if can_cache and response.success:
            try:
                cache_data = {
                    "answer": response.answer,
                    "model_used": response.model_used,
                    "tokens_used": response.tokens_used,
                    "confidence_adjusted": response.confidence_adjusted,
                    "latency_ms": response.latency_ms
                }
                
                await self.cache.set(
                    question=question,
                    chunk_ids=chunk_ids,
                    model=selected_model,
                    answer_data=cache_data
                )
                
            except Exception as e:
                logger.warning(f"LLM cache set failed: {e}")
        
        return response
    
    def build_messages(
        self,
        system_prompt: str,
        user_prompt: str,
        history: Optional[List[Dict]] = None
    ) -> List[Dict]:
        """Build message list for chat API."""
        return self.client.build_messages(system_prompt, user_prompt, history)


def create_cached_llm_client(
    llm_client: Optional[LLMClient] = None
) -> CachedLLMClient:
    """
    Factory function to create cached LLM client.
    
    Args:
        llm_client: Optional underlying client
        
    Returns:
        CachedLLMClient instance
    """
    return CachedLLMClient(llm_client=llm_client)
