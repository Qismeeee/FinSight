"""
Redis caching layer for FinSight RAG pipeline.

Modules:
- redis_client: Async Redis connection with pooling
- utils: Canonicalization and serialization helpers
- keys: Cache key builders for each layer
- layers: High-level cache-aside wrappers
"""

from .redis_client import get_redis, close_redis
from .utils import canonicalize_query, sha256_hex, serialize_embedding, deserialize_embedding
from .keys import (
    build_embedding_key,
    build_retrieval_key,
    build_llm_answer_key,
    get_corpus_version,
    increment_corpus_version,
)
from .layers import (
    CacheLayer,
    EmbeddingCache,
    RetrievalCache,
    LLMAnswerCache,
)

__all__ = [
    "get_redis",
    "close_redis",
    "canonicalize_query",
    "sha256_hex",
    "serialize_embedding",
    "deserialize_embedding",
    "build_embedding_key",
    "build_retrieval_key",
    "build_llm_answer_key",
    "get_corpus_version",
    "increment_corpus_version",
    "CacheLayer",
    "EmbeddingCache",
    "RetrievalCache",
    "LLMAnswerCache",
]
