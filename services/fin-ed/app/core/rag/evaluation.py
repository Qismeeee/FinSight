"""
RAG Evaluation System - Metrics and evaluation framework.

Provides:
1. Retrieval metrics: NDCG@k, MRR@k, Recall@k
2. Answer accuracy: cosine similarity, LLM-as-judge
3. RAGEvaluator class for full pipeline evaluation
4. Database logging for continuous evaluation
"""

import logging
import asyncpg
import numpy as np
from typing import List, Dict, Optional, Any
from datetime import datetime
import time
import uuid

from app.core.config import get_settings
from app.core.rag.engine import RAGEngine
# Temporarily disable due to missing onnxruntime dependency
# from app.core.embeddings.gemma_onnx_embedder import GemmaONNXEmbedder
GemmaONNXEmbedder = None

logger = logging.getLogger(__name__)


def compute_ndcg(relevant_ids: List[int], ranked_ids: List[int], k: int = 5) -> float:
    """
    Calculate Normalized Discounted Cumulative Gain at rank k.
    
    NDCG measures the quality of ranking by considering both relevance and position.
    Higher scores = better ranking of relevant items.
    
    Args:
        relevant_ids: List of document IDs that are relevant (ground truth)
        ranked_ids: List of document IDs in ranked order from retrieval
        k: Cutoff rank (default: 5)
        
    Returns:
        NDCG@k score in range [0, 1]
        
    Example:
        >>> relevant = [1, 3, 5]
        >>> ranked = [1, 2, 3, 4, 5]
        >>> compute_ndcg(relevant, ranked, k=5)
        0.8368...  # Good ranking - relevant docs appear early
    """
    if not relevant_ids or not ranked_ids:
        return 0.0
    
    # Convert to sets for fast lookup
    relevant_set = set(relevant_ids)
    
    # Compute DCG (Discounted Cumulative Gain)
    dcg = 0.0
    for i, doc_id in enumerate(ranked_ids[:k]):
        if doc_id in relevant_set:
            # Relevance = 1 (binary relevance)
            # Discount factor: 1 / log2(position + 1)
            rank = i + 1
            dcg += 1.0 / np.log2(rank + 1)
    
    # Compute IDCG (Ideal DCG) - best possible ranking
    idcg = 0.0
    for i in range(min(len(relevant_ids), k)):
        rank = i + 1
        idcg += 1.0 / np.log2(rank + 1)
    
    # Normalize
    if idcg == 0:
        return 0.0
    
    return dcg / idcg


def compute_mrr(relevant_ids: List[int], ranked_ids: List[int], k: int = 10) -> float:
    """
    Calculate Mean Reciprocal Rank at rank k.
    
    MRR measures how quickly the first relevant result appears.
    Returns 1/rank for the first relevant result, else 0.
    
    Args:
        relevant_ids: List of document IDs that are relevant
        ranked_ids: List of document IDs in ranked order
        k: Cutoff rank (default: 10)
        
    Returns:
        MRR score in range [0, 1]
        1.0 = first result is relevant
        0.5 = second result is first relevant
        0.0 = no relevant results in top-k
        
    Example:
        >>> relevant = [5, 7]
        >>> ranked = [1, 2, 5, 3]
        >>> compute_mrr(relevant, ranked, k=10)
        0.333...  # First relevant at position 3
    """
    if not relevant_ids or not ranked_ids:
        return 0.0
    
    relevant_set = set(relevant_ids)
    
    for i, doc_id in enumerate(ranked_ids[:k]):
        if doc_id in relevant_set:
            rank = i + 1
            return 1.0 / rank
    
    return 0.0


def compute_recall_at_k(relevant_ids: List[int], ranked_ids: List[int], k: int) -> float:
    """
    Calculate Recall@k.
    
    Recall = (# relevant docs in top-k) / (# total relevant docs)
    
    Args:
        relevant_ids: List of document IDs that are relevant
        ranked_ids: List of document IDs in ranked order
        k: Cutoff rank
        
    Returns:
        Recall@k score in range [0, 1]
        
    Example:
        >>> relevant = [1, 3, 5, 7]  # 4 relevant docs
        >>> ranked = [1, 2, 3, 4, 5]
        >>> compute_recall_at_k(relevant, ranked, k=5)
        0.75  # Found 3 out of 4 relevant docs
    """
    if not relevant_ids:
        return 0.0
    
    if not ranked_ids:
        return 0.0
    
    relevant_set = set(relevant_ids)
    top_k_set = set(ranked_ids[:k])
    
    intersection = relevant_set.intersection(top_k_set)
    return len(intersection) / len(relevant_set)


def compute_precision_at_k(relevant_ids: List[int], ranked_ids: List[int], k: int) -> float:
    """
    Calculate Precision@k.
    
    Precision = (# relevant docs in top-k) / k
    
    Args:
        relevant_ids: List of document IDs that are relevant
        ranked_ids: List of document IDs in ranked order
        k: Cutoff rank
        
    Returns:
        Precision@k score in range [0, 1]
    """
    if not ranked_ids or k == 0:
        return 0.0
    
    relevant_set = set(relevant_ids)
    top_k = ranked_ids[:k]
    
    num_relevant = sum(1 for doc_id in top_k if doc_id in relevant_set)
    return num_relevant / k


class RAGEvaluator:
    """
    Complete RAG pipeline evaluator.
    
    Evaluates both retrieval quality (NDCG, MRR, Recall) and answer quality
    (cosine similarity, LLM-as-judge).
    """
    
    def __init__(
        self,
        rag_engine: RAGEngine,
        database_url: str,
        embedder: Optional[GemmaONNXEmbedder] = None
    ):
        """
        Initialize evaluator.
        
        Args:
            rag_engine: RAGEngine instance for running queries
            database_url: PostgreSQL connection URL for logging
            embedder: Optional embedder for answer similarity (created if None)
        """
        self.rag_engine = rag_engine
        self.database_url = database_url
        self.pool: Optional[asyncpg.Pool] = None
        
        # Create embedder for answer similarity
        if embedder is None:
            self.embedder = GemmaONNXEmbedder()
            self.embedder.initialize()
        else:
            self.embedder = embedder
    
    async def connect(self):
        """Establish database connection for logging."""
        if not self.pool:
            self.pool = await asyncpg.create_pool(
                self.database_url,
                min_size=2,
                max_size=10,
                command_timeout=60
            )
            logger.info("RAGEvaluator database pool created")
    
    async def close(self):
        """Close database connection."""
        if self.pool:
            await self.pool.close()
            self.pool = None
    
    async def evaluate_query(
        self,
        query: str,
        expected_chunk_ids: List[int],
        expected_answer: Optional[str] = None,
        category: Optional[str] = None,
        k_values: List[int] = [5, 10]
    ) -> Dict[str, Any]:
        """
        Evaluate a single query through the full RAG pipeline.
        
        Args:
            query: User question
            expected_chunk_ids: Ground truth relevant chunk IDs
            expected_answer: Expected answer text (optional)
            category: Query category (e.g., 'budgeting', 'investing')
            k_values: Cutoff ranks for metrics (default: [5, 10])
            
        Returns:
            Dictionary with metrics:
            {
                'query': str,
                'category': str,
                'ndcg@5': float,
                'ndcg@10': float,
                'mrr@10': float,
                'recall@5': float,
                'recall@10': float,
                'precision@5': float,
                'precision@10': float,
                'retrieved_chunks': int,
                'relevant_in_top5': int,
                'relevant_in_top10': int,
                'answer_similarity': float,  # If expected_answer provided
                'answer': str,
                'retrieval_time_ms': int,
                'generation_time_ms': int,
                'total_time_ms': int
            }
        """
        logger.info(f"Evaluating query: {query[:100]}")
        
        # Time tracking
        start_time = time.time()
        retrieval_start = time.time()
        
        # Step 1: Run RAG query
        try:
            response = await self.rag_engine.query(
                query=query,
                user_id="evaluator",
                top_k=max(k_values),
                complexity="normal",
                include_citations=True
            )
        except Exception as e:
            logger.error(f"Query failed: {e}")
            return {
                'error': str(e),
                'query': query,
                'category': category
            }
        
        retrieval_time_ms = int((time.time() - retrieval_start) * 1000)
        
        # Extract retrieved chunk IDs from citations
        retrieved_chunk_ids = []
        if hasattr(response, 'citations') and response.citations:
            for citation in response.citations:
                if hasattr(citation, 'chunk_id') and citation.chunk_id:
                    retrieved_chunk_ids.append(citation.chunk_id)
        
        # If no citations, try to extract from metadata
        if not retrieved_chunk_ids and hasattr(response, 'metadata'):
            retrieved_chunks = response.metadata.get('retrieved_chunks', [])
            retrieved_chunk_ids = [c.get('id') for c in retrieved_chunks if 'id' in c]
        
        generation_time_ms = int((time.time() - start_time) * 1000) - retrieval_time_ms
        
        # Step 2: Compute retrieval metrics
        metrics = {
            'query': query,
            'category': category,
            'retrieved_chunks': len(retrieved_chunk_ids),
            'expected_chunks': len(expected_chunk_ids),
            'retrieval_time_ms': retrieval_time_ms,
            'generation_time_ms': generation_time_ms,
            'total_time_ms': int((time.time() - start_time) * 1000),
            'answer': response.answer if hasattr(response, 'answer') else str(response)
        }
        
        # Compute metrics for each k
        for k in k_values:
            metrics[f'ndcg@{k}'] = compute_ndcg(expected_chunk_ids, retrieved_chunk_ids, k=k)
            metrics[f'recall@{k}'] = compute_recall_at_k(expected_chunk_ids, retrieved_chunk_ids, k=k)
            metrics[f'precision@{k}'] = compute_precision_at_k(expected_chunk_ids, retrieved_chunk_ids, k=k)
            
            # Count relevant docs in top-k
            relevant_set = set(expected_chunk_ids)
            top_k_set = set(retrieved_chunk_ids[:k])
            metrics[f'relevant_in_top{k}'] = len(relevant_set.intersection(top_k_set))
        
        # MRR typically computed at k=10
        metrics['mrr@10'] = compute_mrr(expected_chunk_ids, retrieved_chunk_ids, k=10)
        
        # Step 3: Answer similarity (if expected answer provided)
        if expected_answer:
            try:
                # Embed both answers
                expected_emb = self.embedder.embed_text(expected_answer)
                actual_emb = self.embedder.embed_text(metrics['answer'])
                
                # Compute cosine similarity
                similarity = np.dot(expected_emb, actual_emb) / (
                    np.linalg.norm(expected_emb) * np.linalg.norm(actual_emb)
                )
                metrics['answer_similarity'] = float(similarity)
            except Exception as e:
                logger.error(f"Answer similarity computation failed: {e}")
                metrics['answer_similarity'] = None
        
        logger.info(f"Evaluation complete: NDCG@5={metrics.get('ndcg@5', 0):.3f}, "
                   f"MRR@10={metrics.get('mrr@10', 0):.3f}")
        
        return metrics
    
    async def log_evaluation(
        self,
        query: str,
        metrics: Dict[str, Any],
        run_id: str,
        expected_chunk_ids: List[int],
        retrieved_chunk_ids: List[int]
    ) -> int:
        """
        Log evaluation results to database.
        
        Args:
            query: Original query
            metrics: Metrics dictionary from evaluate_query()
            run_id: Batch evaluation ID
            expected_chunk_ids: Ground truth chunk IDs
            retrieved_chunk_ids: Retrieved chunk IDs
            
        Returns:
            Evaluation record ID
        """
        if not self.pool:
            await self.connect()
        
        async with self.pool.acquire() as conn:
            eval_id = await conn.fetchval("""
                INSERT INTO fin_ed.rag_evaluations (
                    query,
                    category,
                    expected_chunk_ids,
                    retrieved_chunk_ids,
                    ndcg_at_5,
                    ndcg_at_10,
                    mrr_at_10,
                    recall_at_5,
                    recall_at_10,
                    precision_at_5,
                    precision_at_10,
                    num_expected,
                    num_retrieved,
                    num_relevant_top5,
                    num_relevant_top10,
                    answer_text,
                    expected_answer,
                    answer_similarity,
                    retrieval_time_ms,
                    generation_time_ms,
                    total_time_ms,
                    run_id,
                    created_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23
                ) RETURNING id
            """,
            query,
            metrics.get('category'),
            expected_chunk_ids,
            retrieved_chunk_ids,
            metrics.get('ndcg@5'),
            metrics.get('ndcg@10'),
            metrics.get('mrr@10'),
            metrics.get('recall@5'),
            metrics.get('recall@10'),
            metrics.get('precision@5'),
            metrics.get('precision@10'),
            metrics.get('expected_chunks'),
            metrics.get('retrieved_chunks'),
            metrics.get('relevant_in_top5'),
            metrics.get('relevant_in_top10'),
            metrics.get('answer'),
            metrics.get('expected_answer'),
            metrics.get('answer_similarity'),
            metrics.get('retrieval_time_ms'),
            metrics.get('generation_time_ms'),
            metrics.get('total_time_ms'),
            run_id,
            datetime.utcnow()
            )
            
            logger.info(f"Logged evaluation {eval_id} for run {run_id}")
            return eval_id
    
    async def run_batch_evaluation(
        self,
        dataset: List[Dict[str, Any]],
        run_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Run evaluation on multiple queries.
        
        Args:
            dataset: List of evaluation examples, each with:
                {
                    'query': str,
                    'expected_chunk_ids': List[int],
                    'expected_answer': Optional[str],
                    'category': Optional[str]
                }
            run_id: Batch run identifier (generated if None)
            
        Returns:
            Aggregated metrics:
            {
                'run_id': str,
                'num_queries': int,
                'avg_ndcg@5': float,
                'avg_ndcg@10': float,
                'avg_mrr@10': float,
                'avg_recall@5': float,
                'avg_recall@10': float,
                'avg_answer_similarity': float,
                'avg_retrieval_time_ms': float,
                'category_breakdown': Dict[str, Dict]
            }
        """
        if run_id is None:
            run_id = f"eval_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        
        logger.info(f"Starting batch evaluation: {run_id} with {len(dataset)} queries")
        
        all_metrics = []
        category_metrics = {}
        
        for i, example in enumerate(dataset):
            logger.info(f"Processing query {i+1}/{len(dataset)}")
            
            try:
                metrics = await self.evaluate_query(
                    query=example['query'],
                    expected_chunk_ids=example['expected_chunk_ids'],
                    expected_answer=example.get('expected_answer'),
                    category=example.get('category')
                )
                
                # Extract retrieved chunk IDs from response
                # (You may need to modify based on actual response structure)
                retrieved_chunk_ids = example.get('retrieved_chunk_ids', [])
                
                # Log to database
                await self.log_evaluation(
                    query=example['query'],
                    metrics=metrics,
                    run_id=run_id,
                    expected_chunk_ids=example['expected_chunk_ids'],
                    retrieved_chunk_ids=retrieved_chunk_ids
                )
                
                all_metrics.append(metrics)
                
                # Group by category
                category = metrics.get('category', 'unknown')
                if category not in category_metrics:
                    category_metrics[category] = []
                category_metrics[category].append(metrics)
                
            except Exception as e:
                logger.error(f"Failed to evaluate query {i+1}: {e}")
                continue
        
        # Aggregate metrics
        def avg(key):
            values = [m[key] for m in all_metrics if key in m and m[key] is not None]
            return sum(values) / len(values) if values else 0.0
        
        summary = {
            'run_id': run_id,
            'num_queries': len(dataset),
            'num_successful': len(all_metrics),
            'avg_ndcg@5': avg('ndcg@5'),
            'avg_ndcg@10': avg('ndcg@10'),
            'avg_mrr@10': avg('mrr@10'),
            'avg_recall@5': avg('recall@5'),
            'avg_recall@10': avg('recall@10'),
            'avg_precision@5': avg('precision@5'),
            'avg_precision@10': avg('precision@10'),
            'avg_answer_similarity': avg('answer_similarity'),
            'avg_retrieval_time_ms': avg('retrieval_time_ms'),
            'avg_generation_time_ms': avg('generation_time_ms'),
            'avg_total_time_ms': avg('total_time_ms')
        }
        
        # Category breakdown
        summary['category_breakdown'] = {}
        for category, cat_metrics in category_metrics.items():
            summary['category_breakdown'][category] = {
                'num_queries': len(cat_metrics),
                'avg_ndcg@5': sum(m.get('ndcg@5', 0) for m in cat_metrics) / len(cat_metrics),
                'avg_mrr@10': sum(m.get('mrr@10', 0) for m in cat_metrics) / len(cat_metrics),
                'avg_recall@5': sum(m.get('recall@5', 0) for m in cat_metrics) / len(cat_metrics)
            }
        
        logger.info(f"Batch evaluation complete: {run_id}")
        logger.info(f"Average NDCG@5: {summary['avg_ndcg@5']:.3f}")
        logger.info(f"Average MRR@10: {summary['avg_mrr@10']:.3f}")
        
        return summary
