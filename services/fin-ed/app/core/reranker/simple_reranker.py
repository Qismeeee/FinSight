"""
Simple reranker using score normalization and lexical term matching.

NOTE: This is NOT a cross-encoder reranker. It does NOT use embeddings or any ML model.
It simply:
1. Normalizes base retrieval scores (RRF/dense) to [0,1]
2. Adds a small boost for lexical term overlap between query and document
3. Sorts by the boosted score

Use this as a lightweight fallback when you don't have a real cross-encoder model.
For production quality, consider using a proper cross-encoder (e.g., ms-marco-MiniLM).
"""

import logging
from typing import List, Dict, Any, Optional
import numpy as np

logger = logging.getLogger(__name__)


class SimpleReranker:
    """
    Lightweight reranker using score normalization + lexical term boost.
    
    WARNING: This is NOT a cross-encoder. It does not use embeddings.
    It's a simple heuristic for when no ML reranker is available.
    """
    
    def __init__(self):
        self.model = None  # No model - this is a heuristic reranker
        self.is_ml_based = False  # Flag to indicate this is not ML
    
    def load_model(self):
        """No-op for compatibility. This reranker has no model."""
        pass
    
    def rerank(
        self,
        query: str,
        documents: List[str],
        scores: Optional[List[float]] = None
    ) -> List[tuple]:
        """
        Rerank documents based on existing scores.
        
        Since we don't have a cross-encoder, we just normalize
        and boost the existing retrieval scores.
        
        Args:
            query: The query string
            documents: List of document texts
            scores: Optional existing scores from retrieval
            
        Returns:
            List of (document_text, rerank_score) tuples, sorted by score
        """
        if not documents:
            return []
        
        if scores is None:
            # Equal scores if none provided
            scores = [1.0] * len(documents)
        
        # Normalize scores to 0-1 range
        max_score = max(scores) if scores else 1.0
        min_score = min(scores) if scores else 0.0
        score_range = max_score - min_score if max_score > min_score else 1.0
        
        normalized_scores = [
            (s - min_score) / score_range for s in scores
        ]
        
        # Create result tuples
        results = list(zip(documents, normalized_scores))
        
        # Sort by score descending
        results.sort(key=lambda x: x[1], reverse=True)
        
        return results
    
    def rerank_with_metadata(
        self,
        query: str,
        candidates: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Rerank candidates using score normalization + lexical term boost.
        
        NOTE: This is a heuristic method, NOT a cross-encoder.
        It normalizes base scores and adds a small boost for query term matches.
        
        Args:
            query: The query string
            candidates: List of candidate dicts with 'text' and other metadata
            
        Returns:
            Candidates with added 'rerank_score' field, sorted by score
        """
        if not candidates:
            return []
        
        # Get existing scores (from RRF or dense search)
        scores = []
        for c in candidates:
            # Use rrf_score if available, otherwise dense_score, otherwise 0.5
            score = c.get('rrf_score', c.get('score', c.get('dense_score', 0.5)))
            scores.append(score)
        
        # Normalize scores
        max_score = max(scores) if scores else 1.0
        min_score = min(scores) if scores else 0.0
        score_range = max_score - min_score if max_score > min_score else 1.0
        
        # Apply simple boosting based on query term matches
        query_terms = set(query.lower().split())
        
        for i, candidate in enumerate(candidates):
            text = candidate.get('text', '').lower()
            
            # Count query term matches (simple lexical overlap)
            match_count = sum(1 for term in query_terms if term in text)
            match_boost = min(match_count * 0.1, 0.3)  # Max 30% boost
            
            # Normalize base score
            base_score = (scores[i] - min_score) / score_range
            
            # Apply boost
            rerank_score = min(base_score + match_boost, 1.0)
            
            candidate['rerank_score'] = rerank_score
        
        # Sort by rerank_score descending
        candidates.sort(key=lambda x: x.get('rerank_score', 0), reverse=True)
        
        logger.debug(
            f"[SimpleReranker] Reranked {len(candidates)} candidates using lexical boost. "
            f"Score range: [{min(c.get('rerank_score', 0) for c in candidates):.3f}, "
            f"{max(c.get('rerank_score', 0) for c in candidates):.3f}]"
        )
        
        return candidates
