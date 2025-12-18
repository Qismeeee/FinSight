"""Reciprocal Rank Fusion (RRF) implementation for hybrid retrieval.

RRF combines multiple ranking lists by computing:
    score = sum(1 / (k + rank_in_list))

This helps merge dense vector search and full-text search results.
"""

import logging
from typing import List, Dict

logger = logging.getLogger(__name__)


def rrf_merge(
    dense_results: List[Dict],
    fts_results: List[Dict],
    k: int = 60
) -> List[Dict]:
    """Merge dense and FTS results using Reciprocal Rank Fusion.
    
    Args:
        dense_results: Results from dense vector search with 'id' and 'score' keys
        fts_results: Results from full-text search with 'id' and 'score' keys
        k: RRF constant (default 60, standard value from literature)
    
    Returns:
        Merged list sorted by RRF score, with added 'rrf_score' key
        
    Example:
        >>> dense = [{'id': 1, 'text': 'foo', 'score': 0.9}]
        >>> fts = [{'id': 1, 'text': 'foo', 'score': 0.8}, {'id': 2, 'text': 'bar', 'score': 0.7}]
        >>> merged = rrf_merge(dense, fts, k=60)
        >>> merged[0]['rrf_score'] > merged[1]['rrf_score']
        True
    """
    # Build mapping of chunk_id -> (rank_in_dense, rank_in_fts, full_item)
    chunk_map = {}
    
    # Process dense results
    for rank, item in enumerate(dense_results, start=1):
        chunk_id = item['id']
        if chunk_id not in chunk_map:
            chunk_map[chunk_id] = {
                'item': item.copy(),
                'dense_rank': None,
                'fts_rank': None,
                'dense_score': item.get('score', 0.0),
                'fts_score': 0.0
            }
        chunk_map[chunk_id]['dense_rank'] = rank
        chunk_map[chunk_id]['dense_score'] = item.get('score', 0.0)
    
    # Process FTS results
    for rank, item in enumerate(fts_results, start=1):
        chunk_id = item['id']
        if chunk_id not in chunk_map:
            chunk_map[chunk_id] = {
                'item': item.copy(),
                'dense_rank': None,
                'fts_rank': None,
                'dense_score': 0.0,
                'fts_score': item.get('score', 0.0)
            }
        chunk_map[chunk_id]['fts_rank'] = rank
        chunk_map[chunk_id]['fts_score'] = item.get('score', 0.0)
    
    # Compute RRF scores
    results = []
    for chunk_id, data in chunk_map.items():
        rrf_score = 0.0
        
        # Add contribution from dense retrieval
        if data['dense_rank'] is not None:
            rrf_score += 1.0 / (k + data['dense_rank'])
        
        # Add contribution from FTS retrieval
        if data['fts_rank'] is not None:
            rrf_score += 1.0 / (k + data['fts_rank'])
        
        # Add scores to item
        item = data['item']
        item['rrf_score'] = rrf_score
        item['dense_score'] = data['dense_score']
        item['fts_score'] = data['fts_score']
        
        results.append(item)
    
    # Sort by RRF score descending
    results.sort(key=lambda x: x['rrf_score'], reverse=True)
    
    logger.info(
        f"RRF merged {len(dense_results)} dense + {len(fts_results)} FTS "
        f"-> {len(results)} unique results"
    )
    
    return results
