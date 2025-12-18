"""
Cached Hybrid Retriever with Redis caching layer.

Wraps HybridRetriever with transparent caching:
- Retrieval results cached for 30 minutes
- Cache key includes corpus version for automatic invalidation
- Graceful fallback on cache failures
"""

import logging
from typing import List, Dict, Optional

# Temporarily disable due to missing onnxruntime dependency
# from .hybrid_retriever import HybridRetriever
# from .pgvector_store import PgVectorStore
HybridRetriever = None
PgVectorStore = None
from ..embeddings.cached_embedder import CachedEmbedder
# Temporarily disable due to missing onnxruntime dependency
# from ..reranker.cross_encoder_onnx import CrossEncoderONNXReranker
CrossEncoderONNXReranker = None
from ..cache.layers import get_retrieval_cache, RetrievalCache
from ..config import Settings, settings

logger = logging.getLogger(__name__)


class CachedHybridRetriever:
    """
    Hybrid retriever with Redis caching layer.
    
    Wraps HybridRetriever and adds caching for retrieval results.
    Cache key includes corpus version to automatically invalidate
    when documents are updated.
    
    Pipeline (with cache):
    1. Check cache for existing results
    2. On cache hit: return cached results
    3. On cache miss: run full hybrid retrieval pipeline
    4. Cache results for future queries
    
    Features:
    - Transparent cache-aside pattern
    - Corpus version tracking for invalidation
    - Configurable via ENABLE_QUERY_CACHE
    - Graceful degradation on cache failures
    """
    
    def __init__(
        self,
        vector_store: PgVectorStore,
        embedder: CachedEmbedder,
        reranker: CrossEncoderONNXReranker,
        config: Optional[Settings] = None
    ):
        """
        Initialize cached hybrid retriever.
        
        Args:
            vector_store: PostgreSQL vector store
            embedder: Cached embedding service
            reranker: Cross-encoder reranker
            config: Optional settings
        """
        self.config = config or settings
        
        # Create underlying hybrid retriever
        # Note: embedder is wrapped, so caching happens at embedding level too
        self._retriever = HybridRetriever(
            vector_store=vector_store,
            embedder=embedder,
            reranker=reranker,
            config=self.config
        )
        
        self._cache: Optional[RetrievalCache] = None
        
        logger.info(
            f"CachedHybridRetriever initialized: "
            f"cache_enabled={self.config.ENABLE_QUERY_CACHE}"
        )
    
    @property
    def cache(self) -> RetrievalCache:
        """Get retrieval cache instance."""
        if self._cache is None:
            self._cache = get_retrieval_cache()
        return self._cache
    
    @property
    def vector_store(self) -> PgVectorStore:
        """Access underlying vector store."""
        return self._retriever.vector_store
    
    @property
    def embedder(self):
        """Access underlying embedder."""
        return self._retriever.embedder
    
    @property
    def reranker(self):
        """Access underlying reranker."""
        return self._retriever.reranker
    
    async def retrieve(
        self,
        query: str,
        top_k: int = 8,
        k_dense: Optional[int] = None,
        k_fts: Optional[int] = None,
        k_rerank: Optional[int] = None,
        skip_cache: bool = False
    ) -> List[Dict]:
        """
        Execute hybrid retrieval with caching.
        
        Args:
            query: Search query
            top_k: Final number of results to return
            k_dense: Number of dense results (defaults to config)
            k_fts: Number of FTS results (defaults to config)
            k_rerank: Number to rerank after fusion (defaults to config)
            skip_cache: Force bypass cache (for testing/debugging)
            
        Returns:
            List of result dicts with metadata
        """
        k_dense = k_dense or self.config.K_DENSE
        k_fts = k_fts or self.config.K_FTS
        k_rerank = k_rerank or self.config.K_RERANK
        
        # Try cache first (unless disabled or skipped)
        if self.config.ENABLE_QUERY_CACHE and not skip_cache:
            try:
                cached = await self.cache.get(
                    query=query,
                    top_k=top_k,
                    k_dense=k_dense,
                    k_fts=k_fts,
                    k_rerank=k_rerank
                )
                
                if cached is not None:
                    logger.info(
                        f"Cache HIT for retrieval: '{query[:50]}...', "
                        f"returning {len(cached)} cached results"
                    )
                    return cached
                    
            except Exception as e:
                logger.warning(f"Cache get failed, proceeding with retrieval: {e}")
        
        # Cache miss - run full retrieval pipeline
        logger.info(f"Cache MISS for retrieval: '{query[:50]}...'")
        
        results = await self._retriever.retrieve(
            query=query,
            top_k=top_k,
            k_dense=k_dense,
            k_fts=k_fts,
            k_rerank=k_rerank
        )
        
        # Cache results
        if self.config.ENABLE_QUERY_CACHE and results:
            try:
                await self.cache.set(
                    query=query,
                    top_k=top_k,
                    results=results,
                    k_dense=k_dense,
                    k_fts=k_fts,
                    k_rerank=k_rerank
                )
            except Exception as e:
                logger.warning(f"Cache set failed: {e}")
        
        return results
    
    async def get_retrieval_stats(self, results: List[Dict]) -> Dict:
        """
        Compute statistics for retrieval results.
        
        Delegates to underlying retriever.
        
        Args:
            results: List of retrieval results
            
        Returns:
            Dict with statistics
        """
        return await self._retriever.get_retrieval_stats(results)


def create_cached_hybrid_retriever(
    vector_store: PgVectorStore,
    embedder: CachedEmbedder,
    reranker: CrossEncoderONNXReranker,
    config: Optional[Settings] = None
) -> CachedHybridRetriever:
    """
    Factory function to create cached hybrid retriever.
    
    Args:
        vector_store: PostgreSQL vector store
        embedder: Cached embedding service
        reranker: Cross-encoder reranker
        config: Optional settings
        
    Returns:
        CachedHybridRetriever instance
    """
    return CachedHybridRetriever(
        vector_store=vector_store,
        embedder=embedder,
        reranker=reranker,
        config=config
    )
