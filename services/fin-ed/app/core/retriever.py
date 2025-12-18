import logging
import numpy as np
from typing import List, Dict, Any, Tuple
from sentence_transformers import CrossEncoder
import torch

from app.core.config import settings

logger = logging.getLogger(__name__)

class CrossEncoderReranker:
    """
    Cross-encoder reranking system based on Orion architecture.
    
    Technique: MS-MARCO cross-encoder for semantic relevance scoring
    Pipeline:
    1. Batch cross-encoder scoring
    2. Z-score normalization
    3. Adaptive thresholding (Q20 percentile)
    4. File-level aggregation with shrinkage
    """
    
    def __init__(self):
        self.model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        
    async def initialize(self):
        """Initialize cross-encoder model"""
        try:
            model_name = settings.cross_encoder_model or "cross-encoder/ms-marco-MiniLM-L12-v2"
            logger.info(f"Loading cross-encoder model: {model_name}")
            
            self.model = CrossEncoder(
                model_name,
                device=self.device,
                max_length=512  # Optimize for speed
            )
            
            logger.info(f"Cross-encoder loaded on {self.device}")
            
        except Exception as e:
            logger.error(f"Failed to initialize cross-encoder: {e}")
            raise
    
    def score_pairs(
        self, 
        query: str, 
        documents: List[str], 
        batch_size: int = 32
    ) -> List[float]:
        """
        Score query-document pairs using cross-encoder.
        
        Returns raw scores (higher = more relevant).
        """
        if not self.model:
            raise RuntimeError("Cross-encoder not initialized")
        
        try:
            # Create query-document pairs
            pairs = [(query, doc) for doc in documents]
            
            # Batch prediction for efficiency
            scores = []
            for i in range(0, len(pairs), batch_size):
                batch_pairs = pairs[i:i + batch_size]
                batch_scores = self.model.predict(batch_pairs, convert_to_numpy=True)
                scores.extend(batch_scores.tolist())
            
            return scores
            
        except Exception as e:
            logger.error(f"Error in cross-encoder scoring: {e}")
            return [0.0] * len(documents)
    
    def normalize_scores(self, scores: List[float]) -> List[float]:
        """
        Z-score normalization for consistent scoring.
        
        Technique: (score - mean) / std
        """
        if not scores:
            return []
        
        scores_array = np.array(scores)
        mean_score = np.mean(scores_array)
        std_score = np.std(scores_array)
        
        # Avoid division by zero
        if std_score == 0:
            return [0.0] * len(scores)
        
        z_scores = (scores_array - mean_score) / std_score
        return z_scores.tolist()
    
    def adaptive_threshold(self, scores: List[float], percentile: float = 0.20) -> float:
        """
        Calculate adaptive threshold using percentile.
        
        Technique: Q20 percentile with bounds [-0.5, 0.0]
        """
        if not scores:
            return 0.0
        
        threshold = np.percentile(scores, percentile * 100)
        
        # Apply bounds to prevent extreme filtering
        return max(min(threshold, 0.0), -0.5)
    
    def aggregate_file_scores(
        self, 
        documents: List[Dict[str, Any]], 
        scores: List[float],
        k_top: int = 3,
        alpha: float = 0.75,
        m_shrink: int = 3
    ) -> Dict[str, float]:
        """
        Aggregate scores by file using weighted top-k + coverage + shrinkage.
        
        Technique from Orion:
        - Weighted top-k mean (1/rank weighting)
        - Coverage mean (all scores)
        - Empirical Bayes shrinkage
        """
        file_scores = {}
        file_to_scores = {}
        
        # Group scores by file
        for doc, score in zip(documents, scores):
            file_name = doc.get("metadata", {}).get("file_name", "")
            if file_name not in file_to_scores:
                file_to_scores[file_name] = []
            file_to_scores[file_name].append(score)
        
        # Calculate file scores
        for file_name, file_score_list in file_to_scores.items():
            if not file_score_list:
                continue
            
            # Weighted top-k mean
            sorted_scores = sorted(file_score_list, reverse=True)
            top_k_scores = sorted_scores[:k_top]
            weights = [1 / (i + 1) for i in range(len(top_k_scores))]
            weighted_topk = sum(w * s for w, s in zip(weights, top_k_scores)) / sum(weights)
            
            # Coverage mean
            coverage_mean = np.mean(file_score_list)
            
            # Combined score
            combined_score = alpha * weighted_topk + (1 - alpha) * coverage_mean
            
            # Empirical Bayes shrinkage
            n = len(file_score_list)
            lambda_shrink = n / (n + m_shrink)
            file_scores[file_name] = lambda_shrink * combined_score
        
        return file_scores
    
    def rerank_documents(
        self,
        query: str,
        documents: List[Dict[str, Any]],
        top_k: int = 8,
        batch_size: int = 32
    ) -> List[Tuple[Dict[str, Any], float]]:
        """
        Complete reranking pipeline.
        
        Returns: List of (document, score) tuples, sorted by relevance.
        """
        if not documents:
            return []
        
        try:
            # Extract text content
            doc_texts = [doc.get("page_content", "") for doc in documents]
            
            # Cross-encoder scoring
            raw_scores = self.score_pairs(query, doc_texts, batch_size)
            
            # Z-score normalization
            normalized_scores = self.normalize_scores(raw_scores)
            
            # Add scores to documents
            scored_docs = []
            for doc, raw_score, norm_score in zip(documents, raw_scores, normalized_scores):
                doc_with_scores = doc.copy()
                doc_with_scores["_rerank_score_raw"] = raw_score
                doc_with_scores["_rerank_score_z"] = norm_score
                scored_docs.append(doc_with_scores)
            
            # File-level aggregation
            file_scores = self.aggregate_file_scores(scored_docs, normalized_scores)
            
            # Add file scores to documents
            for doc in scored_docs:
                file_name = doc.get("metadata", {}).get("file_name", "")
                doc["_file_score"] = file_scores.get(file_name, float("-inf"))
            
            # Adaptive threshold filtering
            threshold = self.adaptive_threshold(normalized_scores)
            filtered_docs = [
                doc for doc in scored_docs 
                if doc["_rerank_score_z"] >= threshold
            ]
            
            # Sort by file score, then by individual score
            filtered_docs.sort(
                key=lambda d: (
                    -d["_file_score"],
                    d.get("metadata", {}).get("file_name", ""),
                    -d["_rerank_score_z"]
                )
            )
            
            # Return top-k results with scores
            results = []
            for doc in filtered_docs[:top_k]:
                score = doc["_rerank_score_z"]
                results.append((doc, score))
            
            logger.info(f"Reranked {len(documents)} -> {len(filtered_docs)} -> {len(results)} documents")
            return results
            
        except Exception as e:
            logger.error(f"Error in reranking: {e}")
            # Fallback: return original documents with zero scores
            return [(doc, 0.0) for doc in documents[:top_k]]


class HybridRetriever:
    """
    Advanced retrieval system with semantic search and cross-encoder reranking.
    
    Combines vector similarity with sophisticated reranking for optimal relevance.
    """
    
    def __init__(self, vector_store):
        self.vector_store = vector_store
        self.reranker = CrossEncoderReranker()
        
    async def initialize(self):
        """Initialize retrieval components"""
        await self.reranker.initialize()
        
    def retrieve(
        self, 
        query: str, 
        k: int = 8,
        use_reranking: bool = True,
        filter_metadata: Dict[str, Any] = None
    ) -> List[Tuple[Dict[str, Any], float]]:
        """
        Main retrieval method with semantic search + reranking.
        
        Pipeline:
        1. Vector similarity search (retrieval)
        2. Cross-encoder reranking (precision)
        3. Score aggregation and filtering
        """
        try:
            # 1. Semantic search
            initial_results = self.vector_store.similarity_search(
                query, 
                k * 2,  # Get more candidates for reranking
                filter_metadata
            )
            
            if not initial_results:
                logger.warning(f"No results found for query: {query}")
                return []
            
            # Convert to format expected by reranker
            documents = []
            for doc, score in initial_results:
                doc_dict = {
                    "page_content": doc.page_content,
                    "metadata": doc.metadata,
                    "_initial_score": score
                }
                documents.append(doc_dict)
            
            # 2. Reranking (if enabled)
            if use_reranking and self.reranker.model:
                results = self.reranker.rerank_documents(query, documents, k)
            else:
                # Use initial scores if no reranking
                results = [(doc, doc["_initial_score"]) for doc in documents[:k]]
            
            logger.info(f"Retrieved {len(results)} documents for query: {query}")
            return results
            
        except Exception as e:
            logger.error(f"Error in retrieval: {e}")
            return []
    
    def get_retrieval_stats(self, results: List[Tuple[Dict[str, Any], float]]) -> Dict[str, Any]:
        """Get retrieval statistics for monitoring"""
        if not results:
            return {"num_results": 0}
        
        scores = [score for _, score in results]
        files = set()
        topics = set()
        
        for doc, _ in results:
            metadata = doc.get("metadata", {})
            if "file_name" in metadata:
                files.add(metadata["file_name"])
            if "financial_topics" in metadata:
                topics.update(metadata["financial_topics"])
        
        return {
            "num_results": len(results),
            "unique_files": len(files),
            "financial_topics": list(topics),
            "avg_score": np.mean(scores) if scores else 0,
            "max_score": np.max(scores) if scores else 0,
            "min_score": np.min(scores) if scores else 0
        }