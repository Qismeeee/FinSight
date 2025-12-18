"""Statistical utilities for retrieval scoring and filtering.

Provides Z-score computation for outlier detection and cosine similarity.
"""

import logging
import math
from typing import List, Dict

logger = logging.getLogger(__name__)


def compute_z_scores(items: List[Dict], key: str = "rerank_score") -> None:
    """Compute Z-scores for items based on specified score key.
    
    Modifies items in-place by adding a 'z_score' field.
    
    Args:
        items: List of dicts containing scores
        key: Key name for the score to compute Z-scores from
        
    Example:
        >>> items = [
        ...     {'id': 1, 'rerank_score': 0.9},
        ...     {'id': 2, 'rerank_score': 0.5},
        ...     {'id': 3, 'rerank_score': 0.3}
        ... ]
        >>> compute_z_scores(items, key='rerank_score')
        >>> items[0]['z_score'] > items[1]['z_score']
        True
    """
    if not items:
        logger.warning("Cannot compute z-scores for empty list")
        return
    
    # Extract scores
    scores = [item.get(key, 0.0) for item in items]
    
    # Compute mean
    mean = sum(scores) / len(scores)
    
    # Compute standard deviation
    if len(scores) == 1:
        stddev = 0.0
    else:
        variance = sum((x - mean) ** 2 for x in scores) / len(scores)
        stddev = math.sqrt(variance)
    
    # Compute Z-scores
    if stddev == 0.0:
        # All scores are identical, set z-score to 0
        for item in items:
            item['z_score'] = 0.0
        logger.debug(f"All {key} scores identical (stddev=0), z_scores set to 0.0")
    else:
        for item, score in zip(items, scores):
            z_score = (score - mean) / stddev
            item['z_score'] = z_score
    
    logger.info(
        f"Computed z-scores: mean={mean:.4f}, stddev={stddev:.4f}, "
        f"range=[{min(item['z_score'] for item in items):.2f}, "
        f"{max(item['z_score'] for item in items):.2f}]"
    )


def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """Compute cosine similarity between two vectors.
    
    Args:
        vec1: First embedding vector
        vec2: Second embedding vector
        
    Returns:
        Cosine similarity in range [-1, 1] (typically [0, 1] for normalized embeddings)
        
    Raises:
        ValueError: If vectors have different lengths
        
    Example:
        >>> v1 = [1.0, 0.0, 0.0]
        >>> v2 = [1.0, 0.0, 0.0]
        >>> cosine_similarity(v1, v2)
        1.0
        >>> v3 = [0.0, 1.0, 0.0]
        >>> cosine_similarity(v1, v3)
        0.0
    """
    if len(vec1) != len(vec2):
        raise ValueError(
            f"Vectors must have same length: {len(vec1)} != {len(vec2)}"
        )
    
    if len(vec1) == 0:
        return 0.0
    
    # Compute dot product
    dot_product = sum(a * b for a, b in zip(vec1, vec2))
    
    # Compute magnitudes
    magnitude1 = math.sqrt(sum(a * a for a in vec1))
    magnitude2 = math.sqrt(sum(b * b for b in vec2))
    
    # Avoid division by zero
    if magnitude1 == 0.0 or magnitude2 == 0.0:
        return 0.0
    
    # Compute cosine similarity
    similarity = dot_product / (magnitude1 * magnitude2)
    
    # Clamp to [-1, 1] to handle floating point errors
    similarity = max(-1.0, min(1.0, similarity))
    
    return similarity
