"""
Cached embedding wrapper with Redis caching layer.

Wraps SentenceTransformerEmbedder with transparent caching:
- Query embeddings cached for 7 days
- Batch operations use Redis pipelines
- Graceful fallback on cache failures
"""

import logging
from typing import List, Optional
import asyncio

from .sentence_transformer_embedder import SentenceTransformerEmbedder
from app.core.cache.layers import get_embedding_cache, EmbeddingCache
from app.core.config import settings

logger = logging.getLogger(__name__)


class CachedEmbedder:
    """
    Embedding service with Redis caching.
    
    Wraps the underlying SentenceTransformerEmbedder and adds caching layer
    for query embeddings. Document embeddings are cached during batch processing.
    
    Features:
    - Transparent cache-aside pattern
    - Batch operations with Redis pipelines
    - Graceful degradation on cache failures
    - Vietnamese language support (multilingual-e5-base)
    """
    
    def __init__(
        self,
        embedder: Optional[SentenceTransformerEmbedder] = None,
        model_name: str = None
    ):
        """
        Initialize cached embedder.
        
        Args:
            embedder: Optional underlying embedder (creates new if None)
            model_name: Model name for cache key (uses config default if None)
        """
        self.model_name = model_name or settings.EMBEDDING_MODEL_NAME
        self._embedder = embedder
        self._cache: Optional[EmbeddingCache] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        
        logger.info(f"CachedEmbedder initialized: model={self.model_name}")
    
    @property
    def embedder(self) -> SentenceTransformerEmbedder:
        """Lazy load underlying embedder."""
        if self._embedder is None:
            self._embedder = SentenceTransformerEmbedder(
                model_name=self.model_name,
                device=settings.EMBEDDING_DEVICE
            )
        return self._embedder
    
    @property
    def cache(self) -> EmbeddingCache:
        """Get embedding cache instance."""
        if self._cache is None:
            self._cache = get_embedding_cache()
        return self._cache
    
    def _get_loop(self) -> asyncio.AbstractEventLoop:
        """Get or create event loop for sync->async bridge."""
        try:
            return asyncio.get_running_loop()
        except RuntimeError:
            if self._loop is None or self._loop.is_closed():
                self._loop = asyncio.new_event_loop()
            return self._loop
    
    async def embed_query_async(self, text: str) -> List[float]:
        """
        Embed query with caching (async version).
        
        Args:
            text: Query text (Vietnamese or English)
            
        Returns:
            Embedding vector (768 dimensions)
        """
        # Try cache first
        cached = await self.cache.get(text)
        if cached is not None:
            return cached
        
        # Compute embedding
        embedding = self.embedder.embed_query(text)
        
        # Cache result (async, non-blocking)
        await self.cache.set(text, embedding)
        
        return embedding
    
    def embed_query(self, text: str) -> List[float]:
        """
        Embed query with caching (sync version).
        
        For E5 models, adds "query: " prefix automatically.
        
        Args:
            text: Query text (Vietnamese or English)
            
        Returns:
            Embedding vector (768 dimensions)
        """
        try:
            loop = self._get_loop()
            if loop.is_running():
                # Already in async context - use thread pool
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(self._embed_query_sync_with_cache, text)
                    return future.result(timeout=30)
            else:
                return loop.run_until_complete(self.embed_query_async(text))
        except Exception as e:
            logger.warning(f"Cache failed, falling back to direct embedding: {e}")
            return self.embedder.embed_query(text)
    
    def _embed_query_sync_with_cache(self, text: str) -> List[float]:
        """Sync helper for embed_query with cache."""
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(self.embed_query_async(text))
        finally:
            loop.close()
    
    async def embed_documents_async(self, texts: List[str]) -> List[List[float]]:
        """
        Embed documents with batch caching (async version).
        
        Uses Redis pipelines for efficient batch operations:
        1. Batch get all keys
        2. Compute only missing embeddings
        3. Batch set new embeddings
        
        Args:
            texts: List of document texts
            
        Returns:
            List of embedding vectors
        """
        if not texts:
            return []
        
        # Batch get from cache
        cached_results = await self.cache.batch_get(texts)
        
        # Find misses
        misses = []
        miss_indices = []
        results: List[Optional[List[float]]] = list(cached_results)
        
        for i, cached in enumerate(cached_results):
            if cached is None:
                misses.append(texts[i])
                miss_indices.append(i)
        
        # Compute missing embeddings
        if misses:
            logger.debug(f"Computing {len(misses)}/{len(texts)} missing embeddings")
            new_embeddings = self.embedder.embed_documents(misses)
            
            # Fill results and prepare for batch cache
            texts_to_cache = []
            embeddings_to_cache = []
            
            for idx, emb in zip(miss_indices, new_embeddings):
                results[idx] = emb
                texts_to_cache.append(texts[idx])
                embeddings_to_cache.append(emb)
            
            # Batch set to cache
            await self.cache.batch_set(texts_to_cache, embeddings_to_cache)
        
        return results
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Embed documents with batch caching (sync version).
        
        For E5 models, adds "passage: " prefix automatically.
        
        Args:
            texts: List of document texts
            
        Returns:
            List of embedding vectors
        """
        if not texts:
            return []
        
        try:
            loop = self._get_loop()
            if loop.is_running():
                # Already in async context - fallback to direct embedding
                return self.embedder.embed_documents(texts)
            else:
                return loop.run_until_complete(self.embed_documents_async(texts))
        except Exception as e:
            logger.warning(f"Batch cache failed, falling back to direct embedding: {e}")
            return self.embedder.embed_documents(texts)
    
    def embed_classification_query(self, text: str) -> List[float]:
        """
        Embed classification query (same as embed_query).
        
        Args:
            text: Query text for classification
            
        Returns:
            Embedding vector
        """
        return self.embed_query(text)
    
    def embed_classification_docs(self, texts: List[str]) -> List[List[float]]:
        """
        Embed classification documents.
        
        Args:
            texts: List of texts for classification
            
        Returns:
            List of embedding vectors
        """
        return self.embed_documents(texts)
    
    def load_model(self):
        """Load the underlying model."""
        self.embedder.load_model()
    
    @property
    def model(self):
        """Get underlying model (for compatibility)."""
        return self.embedder.model


def create_cached_embedder(
    model_name: str = None,
    device: str = "cpu",
    allow_remote: bool = None
) -> CachedEmbedder:
    """
    Factory function to create cached embedder.
    
    Args:
        model_name: Model identifier (default from config)
        device: Device for inference (cpu/cuda)
        allow_remote: Allow HuggingFace downloads (default from config)
        
    Returns:
        CachedEmbedder instance
    """
    model_name = model_name or settings.EMBEDDING_MODEL_NAME
    
    if allow_remote is None:
        allow_remote = getattr(settings, 'EMBEDDING_ALLOW_REMOTE', True)
    
    embedder = SentenceTransformerEmbedder(
        model_name=model_name,
        device=device,
        allow_remote=allow_remote
    )
    
    return CachedEmbedder(embedder=embedder, model_name=model_name)
