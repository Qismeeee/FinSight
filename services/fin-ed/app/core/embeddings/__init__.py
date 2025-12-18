"""
Embedding module for FinSight RAG pipeline.

Provides:
- GemmaONNXEmbedder: ONNX-optimized embedder
- SentenceTransformerEmbedder: Base embedder using multilingual-e5-base
- CachedEmbedder: Redis-cached wrapper for embeddings
- create_embedder: Factory function with ONNX fallback
- create_cached_embedder: Factory for cached embedder
"""

# Temporarily disable due to missing onnxruntime dependency
# from .gemma_onnx_embedder import GemmaONNXEmbedder
GemmaONNXEmbedder = None
from .sentence_transformer_embedder import (
    SentenceTransformerEmbedder,
    create_embedder,
    SENTENCE_TRANSFORMERS_AVAILABLE,
)
from .cached_embedder import CachedEmbedder, create_cached_embedder

__all__ = [
    "GemmaONNXEmbedder",
    "SentenceTransformerEmbedder",
    "CachedEmbedder",
    "create_embedder",
    "create_cached_embedder",
    "SENTENCE_TRANSFORMERS_AVAILABLE",
]
