"""
RAG Metrics Collector - Automatically collects and stores metrics for every RAG query.

Features:
- Automatic metrics collection after each query
- Stores Recall@K, MRR, latency in fin_ed.rag_evaluations
- Prometheus histogram instrumentation for latency
- Citation tracking
"""

import logging
import time
import asyncpg
from typing import Dict, Any, Optional, List
from datetime import datetime
from functools import wraps
import uuid

from app.core.config import settings

logger = logging.getLogger(__name__)

# Prometheus metrics (if prometheus_client available)
try:
    from prometheus_client import Histogram, Counter, Gauge
    PROMETHEUS_AVAILABLE = True
    
    RAG_QUERY_LATENCY = Histogram(
        'rag_query_latency_seconds',
        'RAG query latency in seconds',
        ['category', 'status'],
        buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0]
    )
    
    RAG_QUERY_COUNT = Counter(
        'rag_query_total',
        'Total number of RAG queries',
        ['category', 'status']
    )
    
    RAG_RETRIEVAL_LATENCY = Histogram(
        'rag_retrieval_latency_seconds',
        'RAG retrieval latency in seconds',
        ['category'],
        buckets=[0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0]
    )
    
    RAG_GENERATION_LATENCY = Histogram(
        'rag_generation_latency_seconds',
        'RAG LLM generation latency in seconds',
        ['category'],
        buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0]
    )
    
    RAG_CITATIONS_COUNT = Gauge(
        'rag_citations_count',
        'Number of citations per query',
        ['category']
    )
    
    RAG_AVG_RERANK_SCORE = Gauge(
        'rag_avg_rerank_score',
        'Average rerank score of retrieved chunks',
        ['category']
    )
    
    RAG_CITATIONS_AVG_RELEVANCE = Gauge(
        'rag_citations_avg_relevance',
        'Average relevance score of citations',
        ['category']
    )
    
    RAG_ANSWER_LENGTH = Histogram(
        'rag_answer_length_chars',
        'Answer length in characters',
        ['category'],
        buckets=[100, 500, 1000, 2000, 5000, 10000]
    )
    
    RAG_NO_RESULTS_RATE = Gauge(
        'rag_no_results_rate',
        'Rate of queries with no citations',
        ['category']
    )
    
    RAG_CACHE_HIT_RATE = Gauge(
        'rag_cache_hit_rate',
        'Rate of queries served from cache',
        ['category']
    )
    
except ImportError:
    PROMETHEUS_AVAILABLE = False
    logger.warning("prometheus_client not available, metrics will only be stored in DB")


class RAGMetricsCollector:
    """
    Collects and stores RAG metrics automatically.
    """
    
    def __init__(self, database_url: Optional[str] = None):
        self.database_url = database_url or settings.get_asyncpg_url()
        self.pool: Optional[asyncpg.Pool] = None
        self._initialized = False
    
    async def initialize(self):
        """Initialize database connection pool."""
        if self._initialized:
            return
        
        try:
            self.pool = await asyncpg.create_pool(
                self.database_url,
                min_size=1,
                max_size=5,
                command_timeout=30
            )
            self._initialized = True
            logger.info("RAGMetricsCollector initialized")
        except Exception as e:
            logger.error(f"Failed to initialize RAGMetricsCollector: {e}")
            self._initialized = False
    
    async def close(self):
        """Close database connection."""
        if self.pool:
            await self.pool.close()
            self.pool = None
            self._initialized = False
    
    def _extract_chunk_ids_from_citations(self, citations: List[Dict[str, Any]]) -> List[int]:
        """Extract chunk IDs from citations."""
        chunk_ids = []
        for citation in citations:
            # Try different possible fields
            chunk_id = (
                citation.get('chunk_id') or
                citation.get('id') or
                citation.get('document_id')
            )
            if chunk_id:
                try:
                    chunk_ids.append(int(chunk_id))
                except (ValueError, TypeError):
                    pass
        return chunk_ids
    
    def _compute_recall_at_k(
        self,
        relevant_chunk_ids: List[int],
        retrieved_chunk_ids: List[int],
        k: int
    ) -> float:
        """Compute Recall@K."""
        if not relevant_chunk_ids:
            return 0.0
        
        relevant_set = set(relevant_chunk_ids)
        retrieved_set = set(retrieved_chunk_ids[:k])
        
        intersection = relevant_set.intersection(retrieved_set)
        return len(intersection) / len(relevant_set)
    
    def _compute_mrr(
        self,
        relevant_chunk_ids: List[int],
        retrieved_chunk_ids: List[int],
        k: int = 10
    ) -> float:
        """Compute MRR (Mean Reciprocal Rank)."""
        if not relevant_chunk_ids or not retrieved_chunk_ids:
            return 0.0
        
        relevant_set = set(relevant_chunk_ids)
        
        for idx, chunk_id in enumerate(retrieved_chunk_ids[:k], start=1):
            if chunk_id in relevant_set:
                return 1.0 / idx
        
        return 0.0
    
    def _compute_production_metrics(
        self,
        citations: List[Any],
        confidence_score: float,
        answer_text: str,
        retrieval_stats: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Compute production metrics không cần ground truth.
        
        Returns:
            Dict with:
            - avg_rerank_score: Average rerank score of citations
            - citations_avg_relevance: Average citation relevance
            - answer_length_chars: Answer length
            - query_complexity: simple/normal/high
            - has_results: Whether has citations
            - cache_hit: Whether from cache
        """
        metrics = {}
        
        # Average rerank/relevance scores from citations
        if citations:
            citation_scores = []
            for citation in citations:
                # Citation can be dict or Citation object
                if isinstance(citation, dict):
                    score = citation.get('score', 0.0)
                else:
                    score = getattr(citation, 'score', 0.0)
                
                if score and score > 0:
                    citation_scores.append(float(score))
            
            if citation_scores:
                metrics['avg_rerank_score'] = sum(citation_scores) / len(citation_scores)
                metrics['citations_avg_relevance'] = metrics['avg_rerank_score']
            else:
                metrics['avg_rerank_score'] = None
                metrics['citations_avg_relevance'] = None
        else:
            metrics['avg_rerank_score'] = None
            metrics['citations_avg_relevance'] = None
        
        # Answer length
        metrics['answer_length_chars'] = len(answer_text) if answer_text else 0
        
        # Query complexity from retrieval_stats
        if retrieval_stats:
            complexity = retrieval_stats.get('complexity', 'normal')
            metrics['query_complexity'] = complexity
        else:
            metrics['query_complexity'] = 'normal'
        
        # Has results (has citations)
        metrics['has_results'] = len(citations) > 0
        
        # Cache hit (from retrieval_stats)
        if retrieval_stats:
            cache_hit = retrieval_stats.get('status') == 'cache_hit' or retrieval_stats.get('cache_hit', False)
            metrics['cache_hit'] = cache_hit
        else:
            metrics['cache_hit'] = False
        
        return metrics
    
    async def log_query_metrics(
        self,
        query: str,
        response: Any,
        retrieval_stats: Optional[Dict[str, Any]] = None,
        category: Optional[str] = None,
        expected_chunk_ids: Optional[List[int]] = None,
        run_id: Optional[str] = None,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> Optional[int]:
        """
        Log metrics for a RAG query.
        
        Args:
            query: User query text
            response: EducationResponse object
            retrieval_stats: Stats dict from RAG service
            category: Query category
            expected_chunk_ids: Ground truth chunk IDs (for evaluation)
            run_id: Evaluation run ID (optional)
            user_id: User ID (optional)
            session_id: Session ID (optional)
            
        Returns:
            Evaluation record ID if logged, None otherwise
        """
        if not self._initialized:
            try:
                await self.initialize()
            except Exception as e:
                logger.warning(f"Failed to initialize metrics collector: {e}")
                return None
        
        if not self.pool:
            return None
        
        try:
            # Extract data from response
            answer_text = getattr(response, 'answer', '') or ''
            citations = getattr(response, 'citations', []) or []
            confidence_score = getattr(response, 'confidence_score', None) or 0.0
            response_time_ms = getattr(response, 'response_time_ms', 0) or 0
            
            # Extract chunk IDs from citations
            retrieved_chunk_ids = self._extract_chunk_ids_from_citations(citations)
            
            # Extract timing from retrieval_stats
            retrieval_time_ms = 0
            generation_time_ms = 0
            if retrieval_stats:
                retrieval_time_ms = retrieval_stats.get('retrieval_time_ms', 0) or 0
                generation_time_ms = retrieval_stats.get('generation_time_ms', 0) or 0
            
            # If no retrieval_stats, estimate from response_time_ms
            if not retrieval_time_ms and not generation_time_ms:
                # Rough estimate: 30% retrieval, 70% generation
                retrieval_time_ms = int(response_time_ms * 0.3)
                generation_time_ms = int(response_time_ms * 0.7)
            
            # Compute metrics (if ground truth available)
            recall_at_5 = None
            recall_at_10 = None
            mrr_at_10 = None
            
            if expected_chunk_ids:
                recall_at_5 = self._compute_recall_at_k(expected_chunk_ids, retrieved_chunk_ids, k=5)
                recall_at_10 = self._compute_recall_at_k(expected_chunk_ids, retrieved_chunk_ids, k=10)
                mrr_at_10 = self._compute_mrr(expected_chunk_ids, retrieved_chunk_ids, k=10)
            
            # Compute production metrics (không cần ground truth)
            production_metrics = self._compute_production_metrics(
                citations=citations,
                confidence_score=confidence_score,
                answer_text=answer_text,
                retrieval_stats=retrieval_stats
            )
            
            # Insert into database
            async with self.pool.acquire() as conn:
                eval_id = await conn.fetchval("""
                    INSERT INTO fin_ed.rag_evaluations (
                        query,
                        query_language,
                        query_category,
                        expected_chunk_ids,
                        retrieved_chunk_ids,
                        recall_at_5,
                        recall_at_10,
                        mrr_at_10,
                        answer_text,
                        llm_confidence,
                        retrieval_time_ms,
                        llm_time_ms,
                        total_time_ms,
                        avg_rerank_score,
                        citations_avg_relevance,
                        answer_length_chars,
                        query_complexity,
                        has_results,
                        cache_hit,
                        run_id,
                        user_id,
                        session_id,
                        metadata,
                        created_at
                    ) VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23, $24
                    ) RETURNING id
                """,
                    query,
                    'vi',  # Default language, can be extracted from query
                    category,
                    expected_chunk_ids if expected_chunk_ids else [],
                    retrieved_chunk_ids if retrieved_chunk_ids else [],
                    recall_at_5,
                    recall_at_10,
                    mrr_at_10,
                    answer_text[:5000] if answer_text else None,  # Truncate if too long
                    confidence_score,
                    retrieval_time_ms,
                    generation_time_ms,
                    response_time_ms,
                    production_metrics.get('avg_rerank_score'),
                    production_metrics.get('citations_avg_relevance'),
                    production_metrics.get('answer_length_chars'),
                    production_metrics.get('query_complexity'),
                    production_metrics.get('has_results'),
                    production_metrics.get('cache_hit'),
                    run_id,
                    user_id,
                    session_id,
                    {
                        'citations_count': len(citations),
                        'chunks_retrieved': len(retrieved_chunk_ids),
                        'model_used': getattr(response, 'model_used', None),
                    },
                    datetime.utcnow()
                )
                
                logger.debug(f"Logged RAG metrics: eval_id={eval_id}, query={query[:50]}...")
                
                # Update Prometheus metrics
                if PROMETHEUS_AVAILABLE:
                    category_label = category or 'unknown'
                    status_label = 'success'
                    
                    RAG_QUERY_LATENCY.labels(category=category_label, status=status_label).observe(
                        response_time_ms / 1000.0
                    )
                    RAG_QUERY_COUNT.labels(category=category_label, status=status_label).inc()
                    
                    if retrieval_time_ms:
                        RAG_RETRIEVAL_LATENCY.labels(category=category_label).observe(
                            retrieval_time_ms / 1000.0
                        )
                    
                    if generation_time_ms:
                        RAG_GENERATION_LATENCY.labels(category=category_label).observe(
                            generation_time_ms / 1000.0
                        )
                    
                    RAG_CITATIONS_COUNT.labels(category=category_label).set(len(citations))
                    
                    # Production metrics
                    if production_metrics.get('avg_rerank_score') is not None:
                        RAG_AVG_RERANK_SCORE.labels(category=category_label).set(
                            production_metrics['avg_rerank_score']
                        )
                    
                    if production_metrics.get('citations_avg_relevance') is not None:
                        RAG_CITATIONS_AVG_RELEVANCE.labels(category=category_label).set(
                            production_metrics['citations_avg_relevance']
                        )
                    
                    RAG_ANSWER_LENGTH.labels(category=category_label).observe(
                        production_metrics.get('answer_length_chars', 0)
                    )
                
                return eval_id
                
        except Exception as e:
            logger.error(f"Failed to log RAG metrics: {e}", exc_info=True)
            return None


# Global instance
_metrics_collector: Optional[RAGMetricsCollector] = None


async def get_metrics_collector() -> RAGMetricsCollector:
    """Get or create global metrics collector instance."""
    global _metrics_collector
    
    if _metrics_collector is None:
        _metrics_collector = RAGMetricsCollector()
        await _metrics_collector.initialize()
    
    return _metrics_collector


async def log_rag_query_metrics(
    query: str,
    response: Any,
    retrieval_stats: Optional[Dict[str, Any]] = None,
    category: Optional[str] = None,
    expected_chunk_ids: Optional[List[int]] = None,
    **kwargs
) -> Optional[int]:
    """
    Convenience function to log RAG query metrics.
    
    This function is called automatically after each RAG query.
    """
    collector = await get_metrics_collector()
    return await collector.log_query_metrics(
        query=query,
        response=response,
        retrieval_stats=retrieval_stats,
        category=category,
        expected_chunk_ids=expected_chunk_ids,
        **kwargs
    )

