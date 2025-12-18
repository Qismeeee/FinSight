"""
RAG System Evaluation
Implements Section 5.2: RAG SYSTEM EVALUATION

Metrics:
- Recall@K (K=5, 10)
- MRR@10
- Human Rating (1-5 scale)
- Comparison: Direct LLM vs RAG
"""

import asyncio
import logging
import time
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
import numpy as np

from app.core.evaluation.framework import (
    EvaluationFramework, EvaluationConfig, EvaluationComponent,
    RAGEvaluationMetrics
)
from dataclasses import asdict
from app.core.rag.evaluation import (
    compute_recall_at_k, compute_mrr, compute_ndcg
)
from app.core.rag_engine_production import production_rag_engine
from app.core.llm.client import llm_client

logger = logging.getLogger(__name__)


@dataclass
class RAGTestExample:
    """Single RAG test example"""
    query: str
    expected_chunk_ids: List[int]
    expected_answer: Optional[str] = None
    category: Optional[str] = None
    language: str = "vi"


class RAGEvaluator:
    """RAG system evaluator"""
    
    def __init__(self, config: EvaluationConfig):
        self.config = config
        self.framework = EvaluationFramework(config)
        self.results: List[RAGEvaluationMetrics] = []
    
    async def evaluate_query(
        self,
        example: RAGTestExample,
        compare_with_baseline: bool = True
    ) -> Dict[str, Any]:
        """
        Evaluate single query through RAG pipeline.
        
        Returns:
            {
                'rag_metrics': RAGEvaluationMetrics,
                'baseline_metrics': Optional[RAGEvaluationMetrics],  # Direct LLM
                'comparison': Dict  # RAG vs Baseline comparison
            }
        """
        logger.info(f"Evaluating query: {example.query[:100]}")
        
        # Run RAG query
        start_time = time.time()
        retrieval_start = time.time()
        
        try:
            # Initialize RAG engine if not already initialized
            if not production_rag_engine.is_initialized:
                logger.info("Initializing RAG engine...")
                await production_rag_engine.initialize()
            
            from app.schemas.education import EducationQuery
            query = EducationQuery(question=example.query)
            
            response = await production_rag_engine.query(query)
            
            retrieval_time = (time.time() - retrieval_start) * 1000
            generation_time = (time.time() - start_time) * 1000 - retrieval_time
            total_time = (time.time() - start_time) * 1000
            
            # Extract retrieved chunk IDs
            retrieved_chunk_ids = []
            if hasattr(response, 'citations') and response.citations:
                retrieved_chunk_ids = [
                    c.chunk_id for c in response.citations 
                    if hasattr(c, 'chunk_id') and c.chunk_id
                ]
            
            # Compute retrieval metrics
            recall_5 = compute_recall_at_k(
                example.expected_chunk_ids, retrieved_chunk_ids, k=5
            )
            recall_10 = compute_recall_at_k(
                example.expected_chunk_ids, retrieved_chunk_ids, k=10
            )
            mrr_10 = compute_mrr(
                example.expected_chunk_ids, retrieved_chunk_ids, k=10
            )
            ndcg_5 = compute_ndcg(
                example.expected_chunk_ids, retrieved_chunk_ids, k=5
            )
            ndcg_10 = compute_ndcg(
                example.expected_chunk_ids, retrieved_chunk_ids, k=10
            )
            
            rag_metrics = RAGEvaluationMetrics(
                recall_at_5=recall_5,
                recall_at_10=recall_10,
                mrr_at_10=mrr_10,
                ndcg_at_5=ndcg_5,
                ndcg_at_10=ndcg_10,
                retrieval_time_ms=retrieval_time,
                generation_time_ms=generation_time,
                total_time_ms=total_time,
                query=example.query,
                category=example.category,
                model_used=getattr(response, 'model_used', None)
            )
            
        except Exception as e:
            logger.error(f"RAG evaluation failed: {e}")
            rag_metrics = RAGEvaluationMetrics(
                recall_at_5=0.0,
                recall_at_10=0.0,
                mrr_at_10=0.0,
                ndcg_at_5=0.0,
                ndcg_at_10=0.0,
                query=example.query,
                category=example.category
            )
        
        # Compare with baseline (direct LLM)
        baseline_metrics = None
        comparison = {}
        
        if compare_with_baseline:
            baseline_metrics = await self._evaluate_baseline(example)
            
            # Comparison metrics
            comparison = {
                'recall_improvement': rag_metrics.recall_at_10 - baseline_metrics.recall_at_10,
                'mrr_improvement': rag_metrics.mrr_at_10 - baseline_metrics.mrr_at_10,
                'answer_quality_diff': (
                    (rag_metrics.answer_quality_score or 0) - 
                    (baseline_metrics.answer_quality_score or 0)
                )
            }
        
        return {
            'rag_metrics': rag_metrics,
            'baseline_metrics': baseline_metrics,
            'comparison': comparison
        }
    
    async def _evaluate_baseline(self, example: RAGTestExample) -> RAGEvaluationMetrics:
        """Evaluate using direct LLM (no RAG) as baseline"""
        start_time = time.time()
        
        try:
            response = await llm_client.generate(
                prompt=example.query,
                language=example.language,
                max_tokens=1000
            )
            
            generation_time = (time.time() - start_time) * 1000
            
            # Baseline has no retrieval, so metrics are 0
            return RAGEvaluationMetrics(
                recall_at_5=0.0,
                recall_at_10=0.0,
                mrr_at_10=0.0,
                ndcg_at_5=0.0,
                ndcg_at_10=0.0,
                generation_time_ms=generation_time,
                total_time_ms=generation_time,
                query=example.query,
                category=example.category,
                model_used=response.model_used
            )
        except Exception as e:
            logger.error(f"Baseline evaluation failed: {e}")
            return RAGEvaluationMetrics(
                recall_at_5=0.0,
                recall_at_10=0.0,
                mrr_at_10=0.0,
                ndcg_at_5=0.0,
                ndcg_at_10=0.0,
                query=example.query
            )
    
    async def run_batch_evaluation(
        self,
        dataset: List[RAGTestExample],
        human_evaluation_sample_size: int = 20
    ) -> Dict[str, Any]:
        """
        Run batch evaluation on dataset.
        
        Args:
            dataset: List of test examples
            human_evaluation_sample_size: Number of queries for human evaluation
        
        Returns:
            Aggregated metrics and results
        """
        logger.info(f"Starting batch evaluation: {len(dataset)} queries")
        
        all_results = []
        rag_metrics_list = []
        baseline_metrics_list = []
        
        for i, example in enumerate(dataset):
            logger.info(f"Processing {i+1}/{len(dataset)}")
            
            result = await self.evaluate_query(example, compare_with_baseline=True)
            all_results.append(result)
            
            rag_metrics_list.append(result['rag_metrics'])
            if result['baseline_metrics']:
                baseline_metrics_list.append(result['baseline_metrics'])
        
        # Aggregate metrics
        def avg_metric(metrics_list: List, field: str) -> float:
            values = [getattr(m, field, 0) for m in metrics_list]
            return np.mean(values) if values else 0.0
        
        summary = {
            'num_queries': len(dataset),
            'rag_metrics': {
                'avg_recall_at_5': avg_metric(rag_metrics_list, 'recall_at_5'),
                'avg_recall_at_10': avg_metric(rag_metrics_list, 'recall_at_10'),
                'avg_mrr_at_10': avg_metric(rag_metrics_list, 'mrr_at_10'),
                'avg_ndcg_at_5': avg_metric(rag_metrics_list, 'ndcg_at_5'),
                'avg_ndcg_at_10': avg_metric(rag_metrics_list, 'ndcg_at_10'),
                'avg_total_time_ms': avg_metric(rag_metrics_list, 'total_time_ms'),
            },
            'baseline_metrics': {
                'avg_total_time_ms': avg_metric(baseline_metrics_list, 'total_time_ms'),
            } if baseline_metrics_list else {},
            'comparison': {
                'avg_recall_improvement': avg_metric(
                    [r['comparison'] for r in all_results if 'comparison' in r],
                    'recall_improvement'
                ) if all_results else 0.0
            }
        }
        
        # Human evaluation (sample)
        if human_evaluation_sample_size > 0:
            sample_indices = np.random.choice(
                len(dataset),
                min(human_evaluation_sample_size, len(dataset)),
                replace=False
            )
            summary['human_evaluation_sample'] = [
                {
                    'query': dataset[i].query,
                    'rag_answer': rag_metrics_list[i].query,  # Placeholder
                    'baseline_answer': baseline_metrics_list[i].query if i < len(baseline_metrics_list) else None
                }
                for i in sample_indices
            ]
        
        # Save raw outputs
        self.framework.save_raw_outputs([
            {
                'query': r['rag_metrics'].query,
                'rag_metrics': asdict(r['rag_metrics']),
                'baseline_metrics': asdict(r['baseline_metrics']) if r['baseline_metrics'] else None,
                'comparison': r['comparison']
            }
            for r in all_results
        ])
        
        self.framework.results = summary
        return summary

