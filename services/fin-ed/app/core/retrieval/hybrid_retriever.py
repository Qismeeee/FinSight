"""Hybrid retrieval with RRF fusion, Z-score filtering, and classification rescue.

Pipeline:
1. Dense retrieval (vector search) + FTS retrieval
2. RRF fusion to merge results
3. Reranking (SimpleReranker - no ONNX required)
4. Z-score filtering to identify high-quality, borderline, and low-quality results
5. Classification rescue for borderline items
6. Final ranking and top-k selection
"""

import logging
from typing import List, Dict, Optional, Any

from .pgvector_store import PgVectorStore
from ..embeddings.sentence_transformer_embedder import SentenceTransformerEmbedder
from ..reranker.simple_reranker import SimpleReranker
from .rrf import rrf_merge
from .stats import compute_z_scores, cosine_similarity
from ..config import Settings

logger = logging.getLogger(__name__)


class HybridRetriever:
    """Hybrid retrieval with statistical filtering and classification rescue."""
    
    def __init__(
        self,
        vector_store: PgVectorStore,
        embedder: Any,  # SentenceTransformerEmbedder or compatible
        reranker: Any,  # SimpleReranker or compatible
        config: Optional[Settings] = None
    ):
        """Initialize hybrid retriever.
        
        Args:
            vector_store: PostgreSQL vector store (PgVectorStore)
            embedder: Embedding model with embed_query/embed_classification_* API
            reranker: Reranker with rerank_with_metadata API
            config: Optional settings (loads from env if not provided)
        """
        self.vector_store = vector_store
        self.embedder = embedder
        self.reranker = reranker
        self.config = config or Settings()
        
        logger.info(
            f"HybridRetriever initialized with config: "
            f"Z_SCORE_THRESHOLD={self.config.Z_SCORE_THRESHOLD}, "
            f"CLASSIFICATION_BORDERLINE_Z={self.config.CLASSIFICATION_BORDERLINE_Z}, "
            f"CLASSIFICATION_THRESHOLD={self.config.CLASSIFICATION_THRESHOLD}"
        )
    
    async def retrieve(
        self,
        query: str,
        top_k: int = 8,
        k_dense: Optional[int] = None,
        k_fts: Optional[int] = None,
        k_rerank: Optional[int] = None,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict]:
        """Execute hybrid retrieval pipeline.
        
        Args:
            query: Search query
            top_k: Final number of results to return
            k_dense: Number of dense results (defaults to config)
            k_fts: Number of FTS results (defaults to config)
            k_rerank: Number to rerank after fusion (defaults to config)
            filters: Optional metadata filters to apply to search
            
        Returns:
            List of result dicts with metadata: id, document_id, text, metadata,
            dense_score, fts_score, rrf_score, rerank_score, z_score,
            classification_score (if computed)
            
        Example:
            >>> retriever = HybridRetriever(store, embedder, reranker)
            >>> results = await retriever.retrieve("What is inflation?", top_k=5)
            >>> len(results) <= 5
            True
        """
        k_dense = k_dense or self.config.K_DENSE
        k_fts = k_fts or self.config.K_FTS
        k_rerank = k_rerank or self.config.K_RERANK
        
        logger.info(
            f"Starting hybrid retrieval: query='{query[:50]}...', "
            f"k_dense={k_dense}, k_fts={k_fts}, k_rerank={k_rerank}, top_k={top_k}"
        )
        
        # Step 1: Dual retrieval
        logger.info("Step 1/6: Dual retrieval (dense + FTS)")
        query_embedding = self.embedder.embed_query(query)
        
        dense_results = await self.vector_store.search_dense(
            query_embedding=query_embedding,
            k=k_dense,
            filters=filters
        )
        logger.info(f"  ✓ Dense retrieval: {len(dense_results)} results")
        
        fts_results = await self.vector_store.search_fts(
            query=query,
            k=k_fts,
            filters=filters
        )
        logger.info(f"  ✓ FTS retrieval: {len(fts_results)} results")
        
        # Step 2: RRF fusion
        logger.info("Step 2/6: RRF fusion")
        merged = rrf_merge(dense_results, fts_results, k=60)
        candidates = merged[:k_rerank]
        logger.info(f"  ✓ Merged to {len(merged)} results, took top {len(candidates)} for reranking")
        
        if not candidates:
            logger.warning("No candidates after RRF fusion")
            return []
        
        # Step 3: Reranking (type depends on reranker implementation)
        reranker_type = "cross-encoder" if getattr(self.reranker, 'is_ml_based', True) else "lexical-boost"
        logger.info(f"Step 3/6: Reranking ({reranker_type})")
        candidates = self.reranker.rerank_with_metadata(query, candidates)
        logger.info(
            f"  ✓ Reranked {len(candidates)} candidates via {reranker_type}, "
            f"score range=[{min(c['rerank_score'] for c in candidates):.3f}, "
            f"{max(c['rerank_score'] for c in candidates):.3f}]"
        )
        
        # Check config flags for pipeline simplification
        use_z = getattr(self.config, "ENABLE_Z_SCORE_FILTER", True)
        use_cls = getattr(self.config, "ENABLE_CLASSIFICATION_RESCUE", True)
        
        # Simple pipeline when both advanced features are disabled
        if not use_z and not use_cls:
            logger.info("Using simple retrieval pipeline (Z-score and classification disabled)")
            
            # Optional hard cutoff by rerank score threshold
            rerank_threshold = getattr(self.config, "RERANK_SCORE_THRESHOLD", None)
            if rerank_threshold is not None:
                candidates = [c for c in candidates if c['rerank_score'] >= rerank_threshold]
                logger.info(f"  ✓ Applied RERANK_SCORE_THRESHOLD={rerank_threshold}: {len(candidates)} remaining")
            
            # Sort by rerank_score descending and return top_k
            candidates.sort(key=lambda x: x['rerank_score'], reverse=True)
            results = candidates[:top_k]
            
            logger.info(f"  ✓ Simple pipeline complete: {len(results)} results")
            if results:
                avg_rerank = sum(r['rerank_score'] for r in results) / len(results)
                logger.info(f"Pipeline complete: avg_rerank={avg_rerank:.3f}")
            
            return results
        
        # Step 4: Z-score filtering (with safeguards)
        high_z = []
        borderline = []
        low_z = []
        
        # Safeguard: Only apply Z-score filtering if we have enough candidates
        MIN_CANDIDATES_FOR_ZSCORE = 5
        
        if use_z and len(candidates) >= MIN_CANDIDATES_FOR_ZSCORE:
            logger.info("Step 4/6: Z-score filtering")
            compute_z_scores(candidates, key="rerank_score")
            
            for item in candidates:
                z = item['z_score']
                if z >= self.config.Z_SCORE_THRESHOLD:
                    high_z.append(item)
                elif z >= self.config.CLASSIFICATION_BORDERLINE_Z:
                    borderline.append(item)
                else:
                    low_z.append(item)
            
            logger.info(
                f"  ✓ Z-score split: high={len(high_z)}, "
                f"borderline={len(borderline)}, low={len(low_z)}"
            )
            
            # Safeguard: If Z-score filtering would return empty, keep top candidates
            if len(high_z) == 0 and len(borderline) == 0:
                logger.warning("Z-score filtering too aggressive, keeping top candidates as fallback")
                high_z = candidates[:min(top_k, len(candidates))]
        elif use_z:
            logger.info(f"Step 4/6: Z-score filtering skipped (only {len(candidates)} candidates, need {MIN_CANDIDATES_FOR_ZSCORE})")
            high_z = candidates
            borderline = []
            low_z = []
        else:
            logger.info("Step 4/6: Z-score filtering disabled, treating all candidates as high_z")
            high_z = candidates
            borderline = []
            low_z = []
        
        # Step 5: Classification rescue for borderline items
        recovered = []
        if use_cls and borderline:
            logger.info("Step 5/6: Classification rescue for borderline items")
            
            # Embed query and borderline documents for classification
            q_vec = self.embedder.embed_classification_query(query)
            borderline_texts = [item['text'] for item in borderline]
            d_vecs = self.embedder.embed_classification_docs(borderline_texts)
            
            for item, d_vec in zip(borderline, d_vecs):
                score = cosine_similarity(q_vec, d_vec)
                item['classification_score'] = score
                
                if score >= self.config.CLASSIFICATION_THRESHOLD:
                    recovered.append(item)
                    logger.debug(
                        f"  ✓ Recovered chunk {item['id']}: "
                        f"z={item['z_score']:.2f}, cls={score:.3f}"
                    )
            
            logger.info(
                f"  ✓ Classification rescue: {len(recovered)}/{len(borderline)} recovered"
            )
        elif not use_cls:
            logger.info("Step 5/6: Classification rescue disabled, skipping")
        else:
            logger.info("Step 5/6: No borderline items, skipping classification rescue")
        
        # Step 6: Final ranking
        logger.info("Step 6/6: Final ranking")
        final_candidates = high_z + recovered
        
        # Sort by rerank_score descending
        final_candidates.sort(key=lambda x: x['rerank_score'], reverse=True)
        
        # Take top_k
        results = final_candidates[:top_k]
        
        logger.info(
            f"  ✓ Final results: {len(results)} items "
            f"(high_z={len(high_z)}, recovered={len(recovered)})"
        )
        
        # Log stats
        if results:
            avg_rerank = sum(r['rerank_score'] for r in results) / len(results)
            avg_z = sum(r['z_score'] for r in results) / len(results)
            logger.info(
                f"Pipeline complete: avg_rerank={avg_rerank:.3f}, avg_z={avg_z:.2f}"
            )
        
        return results
    
    async def get_retrieval_stats(self, results: List[Dict]) -> Dict:
        """Compute statistics for retrieval results.
        
        Args:
            results: List of retrieval results with score metadata
            
        Returns:
            Dict with statistics: avg_dense_score, avg_fts_score, avg_rrf_score,
            avg_rerank_score, avg_z_score, num_borderline_recovered
            
        Example:
            >>> stats = await retriever.get_retrieval_stats(results)
            >>> 'avg_rerank_score' in stats
            True
        """
        if not results:
            return {
                'avg_dense_score': 0.0,
                'avg_fts_score': 0.0,
                'avg_rrf_score': 0.0,
                'avg_rerank_score': 0.0,
                'avg_z_score': 0.0,
                'num_borderline_recovered': 0,
                'total_results': 0
            }
        
        # Compute averages
        avg_dense = sum(r.get('dense_score', 0.0) for r in results) / len(results)
        avg_fts = sum(r.get('fts_score', 0.0) for r in results) / len(results)
        avg_rrf = sum(r.get('rrf_score', 0.0) for r in results) / len(results)
        avg_rerank = sum(r.get('rerank_score', 0.0) for r in results) / len(results)
        avg_z = sum(r.get('z_score', 0.0) for r in results) / len(results)
        
        # Count borderline recovered (those with classification_score)
        num_recovered = sum(1 for r in results if 'classification_score' in r)
        
        stats = {
            'avg_dense_score': round(avg_dense, 4),
            'avg_fts_score': round(avg_fts, 4),
            'avg_rrf_score': round(avg_rrf, 4),
            'avg_rerank_score': round(avg_rerank, 4),
            'avg_z_score': round(avg_z, 4),
            'num_borderline_recovered': num_recovered,
            'total_results': len(results)
        }
        
        logger.info(f"Retrieval stats: {stats}")
        return stats
