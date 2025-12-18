"""
High-level cache-aside wrappers for each RAG pipeline layer.

Each cache layer provides:
- get: Retrieve from cache
- set: Store in cache
- get_or_compute: Cache-aside pattern with automatic fallback
- delete: Invalidate cache entry
- batch operations with Redis pipelines

TTL Strategy (from config.CACHE_TTL = 3600s = 1h):
- Embedding: 7 days (stable, model-dependent only)
- Retrieval: 30 minutes (index-dependent, short TTL)
- LLM Answer: 2 hours (balance cost vs freshness)
"""

import logging
from typing import List, Dict, Optional, Any, Callable, Awaitable, TypeVar
from abc import ABC, abstractmethod

from app.core.config import settings
from .redis_client import get_redis
from .utils import (
    serialize_embedding,
    deserialize_embedding,
    serialize_json,
    deserialize_json,
)
from .keys import (
    build_embedding_key,
    build_retrieval_key,
    build_llm_answer_key,
    get_corpus_version,
)

logger = logging.getLogger(__name__)

T = TypeVar("T")

# TTL calculations from base CACHE_TTL (3600s = 1h)
EMBEDDING_TTL = settings.CACHE_TTL * 24 * 7  # 7 days
RETRIEVAL_TTL = settings.CACHE_TTL // 2  # 30 minutes
LLM_ANSWER_TTL = settings.CACHE_TTL * 2  # 2 hours


class CacheLayer(ABC):
    """Abstract base class for cache layers."""
    
    @abstractmethod
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        pass
    
    @abstractmethod
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in cache."""
        pass
    
    @abstractmethod
    async def delete(self, key: str) -> bool:
        """Delete value from cache."""
        pass


class EmbeddingCache(CacheLayer):
    """
    Cache layer for query embeddings.
    
    Features:
    - Binary serialization with msgpack for efficiency
    - 7-day TTL (embeddings are model-dependent, not corpus-dependent)
    - Batch operations with Redis pipelines
    """
    
    def __init__(self, model_name: str = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL_NAME
        self.ttl = EMBEDDING_TTL
        self.enabled = settings.ENABLE_EMBEDDING_CACHE
    
    async def get(self, text: str) -> Optional[List[float]]:
        """
        Get cached embedding for query text.
        
        Args:
            text: Query text
            
        Returns:
            Embedding vector if cached, None otherwise
        """
        if not self.enabled:
            return None
        
        try:
            key = build_embedding_key(text, self.model_name)
            r = await get_redis()
            data = await r.get(key)
            
            if data is not None:
                logger.debug(f"Embedding cache HIT: {key[:50]}...")
                return deserialize_embedding(data)
            
            logger.debug(f"Embedding cache MISS: {key[:50]}...")
            return None
            
        except Exception as e:
            logger.warning(f"Embedding cache get error: {e}")
            return None
    
    async def set(self, text: str, embedding: List[float], ttl: Optional[int] = None) -> bool:
        """
        Cache embedding for query text.
        
        Args:
            text: Query text
            embedding: Embedding vector
            ttl: Optional TTL override
            
        Returns:
            True if cached successfully
        """
        if not self.enabled:
            return False
        
        try:
            key = build_embedding_key(text, self.model_name)
            r = await get_redis()
            data = serialize_embedding(embedding)
            await r.set(key, data, ex=ttl or self.ttl)
            logger.debug(f"Embedding cached: {key[:50]}...")
            return True
            
        except Exception as e:
            logger.warning(f"Embedding cache set error: {e}")
            return False
    
    async def delete(self, text: str) -> bool:
        """Delete cached embedding."""
        try:
            key = build_embedding_key(text, self.model_name)
            r = await get_redis()
            await r.delete(key)
            return True
        except Exception as e:
            logger.warning(f"Embedding cache delete error: {e}")
            return False
    
    async def get_or_compute(
        self,
        text: str,
        compute_fn: Callable[[str], Awaitable[List[float]]]
    ) -> List[float]:
        """
        Get embedding from cache, or compute and cache if miss.
        
        Args:
            text: Query text
            compute_fn: Async function to compute embedding
            
        Returns:
            Embedding vector
        """
        cached = await self.get(text)
        if cached is not None:
            return cached
        
        embedding = await compute_fn(text)
        await self.set(text, embedding)
        return embedding
    
    async def batch_get(self, texts: List[str]) -> List[Optional[List[float]]]:
        """
        Batch get embeddings using Redis pipeline.
        
        Args:
            texts: List of query texts
            
        Returns:
            List of embeddings (None for cache misses)
        """
        if not self.enabled or not texts:
            return [None] * len(texts)
        
        try:
            r = await get_redis()
            keys = [build_embedding_key(t, self.model_name) for t in texts]
            
            # Use pipeline for batch get
            pipe = r.pipeline()
            for key in keys:
                pipe.get(key)
            results = await pipe.execute()
            
            embeddings = []
            hits = 0
            for data in results:
                if data is not None:
                    embeddings.append(deserialize_embedding(data))
                    hits += 1
                else:
                    embeddings.append(None)
            
            logger.debug(f"Embedding batch get: {hits}/{len(texts)} hits")
            return embeddings
            
        except Exception as e:
            logger.warning(f"Embedding batch get error: {e}")
            return [None] * len(texts)
    
    async def batch_set(
        self,
        texts: List[str],
        embeddings: List[List[float]],
        ttl: Optional[int] = None
    ) -> int:
        """
        Batch set embeddings using Redis pipeline.
        
        Args:
            texts: List of query texts
            embeddings: Corresponding embeddings
            ttl: Optional TTL override
            
        Returns:
            Number of items cached
        """
        if not self.enabled or not texts:
            return 0
        
        try:
            r = await get_redis()
            pipe = r.pipeline()
            
            for text, emb in zip(texts, embeddings):
                key = build_embedding_key(text, self.model_name)
                data = serialize_embedding(emb)
                pipe.set(key, data, ex=ttl or self.ttl)
            
            await pipe.execute()
            logger.debug(f"Embedding batch set: {len(texts)} items")
            return len(texts)
            
        except Exception as e:
            logger.warning(f"Embedding batch set error: {e}")
            return 0


class RetrievalCache(CacheLayer):
    """
    Cache layer for hybrid retrieval results.
    
    Features:
    - JSON serialization for retrieval result dicts
    - 30-minute TTL (corpus-dependent, short TTL)
    - Corpus version in key for automatic invalidation
    """
    
    def __init__(self):
        self.ttl = RETRIEVAL_TTL
        self.enabled = settings.ENABLE_QUERY_CACHE
    
    async def get(
        self,
        query: str,
        top_k: int,
        k_dense: Optional[int] = None,
        k_fts: Optional[int] = None,
        k_rerank: Optional[int] = None
    ) -> Optional[List[Dict]]:
        """
        Get cached retrieval results.
        
        Args:
            query: Search query
            top_k: Number of results
            k_dense, k_fts, k_rerank: Optional retrieval params
            
        Returns:
            List of result dicts if cached, None otherwise
        """
        if not self.enabled:
            return None
        
        try:
            corpus_ver = await get_corpus_version()
            key = build_retrieval_key(query, top_k, corpus_ver, k_dense, k_fts, k_rerank)
            
            r = await get_redis()
            data = await r.get(key)
            
            if data is not None:
                logger.info(f"Retrieval cache HIT: query='{query[:30]}...'")
                return deserialize_json(data)
            
            logger.debug(f"Retrieval cache MISS: query='{query[:30]}...'")
            return None
            
        except Exception as e:
            logger.warning(f"Retrieval cache get error: {e}")
            return None
    
    async def set(
        self,
        query: str,
        top_k: int,
        results: List[Dict],
        k_dense: Optional[int] = None,
        k_fts: Optional[int] = None,
        k_rerank: Optional[int] = None,
        ttl: Optional[int] = None
    ) -> bool:
        """
        Cache retrieval results.
        
        Args:
            query: Search query
            top_k: Number of results
            results: Retrieval result dicts
            k_dense, k_fts, k_rerank: Optional retrieval params
            ttl: Optional TTL override
            
        Returns:
            True if cached successfully
        """
        if not self.enabled:
            return False
        
        try:
            corpus_ver = await get_corpus_version()
            key = build_retrieval_key(query, top_k, corpus_ver, k_dense, k_fts, k_rerank)
            
            r = await get_redis()
            data = serialize_json(results)
            await r.set(key, data, ex=ttl or self.ttl)
            
            logger.info(f"Retrieval cached: query='{query[:30]}...', {len(results)} results")
            return True
            
        except Exception as e:
            logger.warning(f"Retrieval cache set error: {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete cached retrieval result."""
        try:
            r = await get_redis()
            await r.delete(key)
            return True
        except Exception as e:
            logger.warning(f"Retrieval cache delete error: {e}")
            return False
    
    async def get_or_compute(
        self,
        query: str,
        top_k: int,
        compute_fn: Callable[[], Awaitable[List[Dict]]],
        k_dense: Optional[int] = None,
        k_fts: Optional[int] = None,
        k_rerank: Optional[int] = None
    ) -> List[Dict]:
        """
        Get retrieval results from cache, or compute and cache if miss.
        
        Args:
            query: Search query
            top_k: Number of results
            compute_fn: Async function to compute retrieval
            k_dense, k_fts, k_rerank: Optional retrieval params
            
        Returns:
            List of retrieval result dicts
        """
        cached = await self.get(query, top_k, k_dense, k_fts, k_rerank)
        if cached is not None:
            return cached
        
        results = await compute_fn()
        await self.set(query, top_k, results, k_dense, k_fts, k_rerank)
        return results


class LLMAnswerCache(CacheLayer):
    """
    Cache layer for LLM-generated answers.
    
    Features:
    - JSON serialization for answer + metadata
    - 2-hour TTL (balance cost vs freshness)
    - Keyed by question + chunk IDs + model + corpus version
    """
    
    def __init__(self):
        self.ttl = LLM_ANSWER_TTL
        self.enabled = settings.ENABLE_QUERY_CACHE
    
    async def get(
        self,
        question: str,
        chunk_ids: List[str],
        model: str
    ) -> Optional[Dict]:
        """
        Get cached LLM answer.
        
        Args:
            question: User's question
            chunk_ids: IDs of retrieved chunks used for context
            model: LLM model identifier
            
        Returns:
            Answer dict if cached, None otherwise
        """
        if not self.enabled:
            return None
        
        try:
            corpus_ver = await get_corpus_version()
            key = build_llm_answer_key(question, chunk_ids, model, corpus_ver)
            
            r = await get_redis()
            data = await r.get(key)
            
            if data is not None:
                logger.info(f"LLM answer cache HIT: question='{question[:30]}...'")
                return deserialize_json(data)
            
            logger.debug(f"LLM answer cache MISS: question='{question[:30]}...'")
            return None
            
        except Exception as e:
            logger.warning(f"LLM answer cache get error: {e}")
            return None
    
    async def set(
        self,
        question: str,
        chunk_ids: List[str],
        model: str,
        answer_data: Dict,
        ttl: Optional[int] = None
    ) -> bool:
        """
        Cache LLM answer.
        
        Args:
            question: User's question
            chunk_ids: IDs of retrieved chunks
            model: LLM model identifier
            answer_data: Answer dict (answer, tokens_used, latency, etc.)
            ttl: Optional TTL override
            
        Returns:
            True if cached successfully
        """
        if not self.enabled:
            return False
        
        try:
            corpus_ver = await get_corpus_version()
            key = build_llm_answer_key(question, chunk_ids, model, corpus_ver)
            
            r = await get_redis()
            data = serialize_json(answer_data)
            await r.set(key, data, ex=ttl or self.ttl)
            
            logger.info(f"LLM answer cached: question='{question[:30]}...'")
            return True
            
        except Exception as e:
            logger.warning(f"LLM answer cache set error: {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete cached LLM answer."""
        try:
            r = await get_redis()
            await r.delete(key)
            return True
        except Exception as e:
            logger.warning(f"LLM answer cache delete error: {e}")
            return False
    
    async def get_or_compute(
        self,
        question: str,
        chunk_ids: List[str],
        model: str,
        compute_fn: Callable[[], Awaitable[Dict]]
    ) -> Dict:
        """
        Get LLM answer from cache, or compute and cache if miss.
        
        Args:
            question: User's question
            chunk_ids: IDs of retrieved chunks
            model: LLM model identifier
            compute_fn: Async function to generate answer
            
        Returns:
            Answer dict
        """
        cached = await self.get(question, chunk_ids, model)
        if cached is not None:
            return cached
        
        answer_data = await compute_fn()
        await self.set(question, chunk_ids, model, answer_data)
        return answer_data


# Singleton instances
_embedding_cache: Optional[EmbeddingCache] = None
_retrieval_cache: Optional[RetrievalCache] = None
_llm_cache: Optional[LLMAnswerCache] = None


def get_embedding_cache() -> EmbeddingCache:
    """Get singleton EmbeddingCache instance."""
    global _embedding_cache
    if _embedding_cache is None:
        _embedding_cache = EmbeddingCache()
    return _embedding_cache


def get_retrieval_cache() -> RetrievalCache:
    """Get singleton RetrievalCache instance."""
    global _retrieval_cache
    if _retrieval_cache is None:
        _retrieval_cache = RetrievalCache()
    return _retrieval_cache


def get_llm_cache() -> LLMAnswerCache:
    """Get singleton LLMAnswerCache instance."""
    global _llm_cache
    if _llm_cache is None:
        _llm_cache = LLMAnswerCache()
    return _llm_cache
