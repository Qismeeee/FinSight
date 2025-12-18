import logging
from typing import List, Dict, Any, Optional
import numpy as np
from datetime import datetime

from ragas import evaluate
from ragas.metrics import (
    faithfulness,
    answer_relevancy,
    context_precision,
    context_recall
)
from nltk.translate.bleu_score import sentence_bleu, SmoothingFunction
from rouge_score import rouge_scorer
from sklearn.metrics.pairwise import cosine_similarity

from app.core.config import settings

logger = logging.getLogger(__name__)

class RAGEvaluator:
    """Comprehensive RAG evaluation metrics"""
    
    def __init__(self):
        # Initialize ROUGE scorer
        self.rouge_scorer = rouge_scorer.RougeScorer(
            ['rouge1', 'rouge2', 'rougeL'], 
            use_stemmer=True
        )
        
        # BLEU smoothing function
        self.smoothing = SmoothingFunction().method1
        
        # Initialize RAGAS metrics
        self.ragas_metrics = [
            faithfulness,
            answer_relevancy,
            context_precision,
            context_recall
        ]
    
    def evaluate_retrieval(
        self, 
        query: str,
        retrieved_docs: List[Dict[str, Any]],
        ground_truth_docs: List[Dict[str, Any]] = None
    ) -> Dict[str, float]:
        """Evaluate retrieval quality"""
        
        metrics = {}
        
        # Basic retrieval metrics
        metrics['num_retrieved'] = len(retrieved_docs)
        
        if retrieved_docs:
            scores = [doc.get('score', 0) for doc in retrieved_docs]
            metrics['avg_retrieval_score'] = np.mean(scores)
            metrics['max_retrieval_score'] = np.max(scores)
            metrics['min_retrieval_score'] = np.min(scores)
            metrics['score_variance'] = np.var(scores)
        
        # Precision@K and Recall@K (if ground truth available)
        if ground_truth_docs:
            for k in [1, 3, 5]:
                precision_k = self._precision_at_k(retrieved_docs, ground_truth_docs, k)
                recall_k = self._recall_at_k(retrieved_docs, ground_truth_docs, k)
                
                metrics[f'precision@{k}'] = precision_k
                metrics[f'recall@{k}'] = recall_k
                
                if precision_k + recall_k > 0:
                    metrics[f'f1@{k}'] = 2 * (precision_k * recall_k) / (precision_k + recall_k)
            
            # Mean Reciprocal Rank (MRR)
            metrics['mrr'] = self._mean_reciprocal_rank(retrieved_docs, ground_truth_docs)
        
        return metrics
    
    def evaluate_generation(
        self,
        generated_answer: str,
        reference_answer: str = None,
        context: str = None
    ) -> Dict[str, float]:
        """Evaluate generation quality"""
        
        metrics = {}
        
        # Basic text metrics
        metrics['answer_length'] = len(generated_answer.split())
        metrics['answer_char_length'] = len(generated_answer)
        
        if reference_answer:
            # BLEU Score
            reference_tokens = reference_answer.lower().split()
            generated_tokens = generated_answer.lower().split()
            
            metrics['bleu_1'] = sentence_bleu(
                [reference_tokens], generated_tokens, 
                weights=(1, 0, 0, 0), smoothing_function=self.smoothing
            )
            metrics['bleu_2'] = sentence_bleu(
                [reference_tokens], generated_tokens,
                weights=(0.5, 0.5, 0, 0), smoothing_function=self.smoothing
            )
            metrics['bleu_4'] = sentence_bleu(
                [reference_tokens], generated_tokens,
                weights=(0.25, 0.25, 0.25, 0.25), smoothing_function=self.smoothing
            )
            
            # ROUGE Scores
            rouge_scores = self.rouge_scorer.score(reference_answer, generated_answer)
            metrics['rouge_1_f'] = rouge_scores['rouge1'].fmeasure
            metrics['rouge_2_f'] = rouge_scores['rouge2'].fmeasure
            metrics['rouge_L_f'] = rouge_scores['rougeL'].fmeasure
            
            # Semantic similarity (if embeddings available)
            try:
                from sentence_transformers import SentenceTransformer
                model = SentenceTransformer('all-MiniLM-L6-v2')
                
                ref_embedding = model.encode([reference_answer])
                gen_embedding = model.encode([generated_answer])
                
                similarity = cosine_similarity(ref_embedding, gen_embedding)[0][0]
                metrics['semantic_similarity'] = float(similarity)
                
            except Exception as e:
                logger.warning(f"Could not compute semantic similarity: {e}")
        
        # Context relevance (if context provided)
        if context:
            try:
                from sentence_transformers import SentenceTransformer
                model = SentenceTransformer('all-MiniLM-L6-v2')
                
                context_embedding = model.encode([context])
                answer_embedding = model.encode([generated_answer])
                
                relevance = cosine_similarity(context_embedding, answer_embedding)[0][0]
                metrics['context_relevance'] = float(relevance)
                
            except Exception as e:
                logger.warning(f"Could not compute context relevance: {e}")
        
        return metrics
    
    def evaluate_rag_pipeline(
        self,
        queries: List[str],
        generated_answers: List[str],
        retrieved_contexts: List[List[str]],
        reference_answers: List[str] = None
    ) -> Dict[str, Any]:
        """Comprehensive RAG pipeline evaluation using RAGAS"""
        
        try:
            # Prepare data for RAGAS
            dataset_dict = {
                'question': queries,
                'answer': generated_answers,
                'contexts': retrieved_contexts
            }
            
            if reference_answers:
                dataset_dict['ground_truths'] = reference_answers
            
            # Run RAGAS evaluation
            from datasets import Dataset
            dataset = Dataset.from_dict(dataset_dict)
            
            available_metrics = []
            if reference_answers:
                available_metrics = self.ragas_metrics
            else:
                # Use metrics that don't require ground truth
                available_metrics = [faithfulness, answer_relevancy]
            
            result = evaluate(dataset, metrics=available_metrics)
            
            return {
                'ragas_scores': result,
                'num_evaluated': len(queries)
            }
            
        except Exception as e:
            logger.error(f"RAGAS evaluation failed: {e}")
            return {'error': str(e)}
    
    def _precision_at_k(
        self, 
        retrieved_docs: List[Dict], 
        ground_truth_docs: List[Dict], 
        k: int
    ) -> float:
        """Calculate Precision@K"""
        
        if not retrieved_docs or k <= 0:
            return 0.0
        
        retrieved_k = retrieved_docs[:k]
        ground_truth_ids = {doc.get('id') for doc in ground_truth_docs}
        
        relevant_retrieved = sum(
            1 for doc in retrieved_k 
            if doc.get('id') in ground_truth_ids
        )
        
        return relevant_retrieved / min(k, len(retrieved_docs))
    
    def _recall_at_k(
        self, 
        retrieved_docs: List[Dict], 
        ground_truth_docs: List[Dict], 
        k: int
    ) -> float:
        """Calculate Recall@K"""
        
        if not ground_truth_docs or k <= 0:
            return 0.0
        
        retrieved_k = retrieved_docs[:k]
        retrieved_ids = {doc.get('id') for doc in retrieved_k}
        ground_truth_ids = {doc.get('id') for doc in ground_truth_docs}
        
        relevant_retrieved = len(retrieved_ids.intersection(ground_truth_ids))
        
        return relevant_retrieved / len(ground_truth_docs)
    
    def _mean_reciprocal_rank(
        self, 
        retrieved_docs: List[Dict], 
        ground_truth_docs: List[Dict]
    ) -> float:
        """Calculate Mean Reciprocal Rank"""
        
        ground_truth_ids = {doc.get('id') for doc in ground_truth_docs}
        
        for rank, doc in enumerate(retrieved_docs, 1):
            if doc.get('id') in ground_truth_ids:
                return 1.0 / rank
        
        return 0.0
    
    def evaluate_latency(self, response_times: List[float]) -> Dict[str, float]:
        """Evaluate system latency"""
        
        if not response_times:
            return {}
        
        return {
            'avg_latency': np.mean(response_times),
            'median_latency': np.median(response_times),
            'p95_latency': np.percentile(response_times, 95),
            'p99_latency': np.percentile(response_times, 99),
            'max_latency': np.max(response_times),
            'min_latency': np.min(response_times)
        }
    
    def generate_evaluation_report(
        self,
        retrieval_metrics: Dict[str, float],
        generation_metrics: Dict[str, float],
        latency_metrics: Dict[str, float],
        pipeline_metrics: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Generate comprehensive evaluation report"""
        
        report = {
            'timestamp': datetime.utcnow().isoformat(),
            'retrieval_performance': retrieval_metrics,
            'generation_quality': generation_metrics,
            'latency_performance': latency_metrics
        }
        
        if pipeline_metrics:
            report['pipeline_evaluation'] = pipeline_metrics
        
        # Overall quality score (weighted average)
        quality_scores = []
        
        # Retrieval quality (30%)
        if 'avg_retrieval_score' in retrieval_metrics:
            quality_scores.append(('retrieval', retrieval_metrics['avg_retrieval_score'], 0.3))
        
        # Generation quality (40%)
        if 'semantic_similarity' in generation_metrics:
            quality_scores.append(('generation', generation_metrics['semantic_similarity'], 0.4))
        elif 'rouge_L_f' in generation_metrics:
            quality_scores.append(('generation', generation_metrics['rouge_L_f'], 0.4))
        
        # Latency (30% - inverse score, faster is better)
        if 'avg_latency' in latency_metrics:
            # Normalize latency score (assume 1000ms is baseline)
            latency_score = max(0, 1 - (latency_metrics['avg_latency'] / 1000))
            quality_scores.append(('latency', latency_score, 0.3))
        
        if quality_scores:
            overall_score = sum(score * weight for _, score, weight in quality_scores)
            report['overall_quality_score'] = overall_score
        
        return report