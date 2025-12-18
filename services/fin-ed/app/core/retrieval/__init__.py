"""
Retrieval module for FinSight RAG pipeline.
Contains ORM schemas and retrieval-related functionality.
"""

from app.core.retrieval.schemas import (
    Document,
    Chunk,
    SourceType,
    Language,
    DocumentStatus,
)
# Temporarily disable due to missing onnxruntime dependency
# from app.core.retrieval.pgvector_store import PgVectorStore
# from app.core.retrieval.hybrid_retriever import HybridRetriever
PgVectorStore = None
HybridRetriever = None
from app.core.retrieval.cached_hybrid_retriever import CachedHybridRetriever
from app.core.retrieval.rrf import rrf_merge
from app.core.retrieval.stats import compute_z_scores, cosine_similarity

__all__ = [
    "Document",
    "Chunk",
    "SourceType",
    "Language",
    "DocumentStatus",
    "PgVectorStore",
    "HybridRetriever",
    "CachedHybridRetriever",
    "rrf_merge",
    "compute_z_scores",
    "cosine_similarity",
]
