"""
Cache key builders for each layer of the RAG pipeline.

Key naming convention:
    <app>:<layer>:<purpose>:v<schema_version>:<dynamic_parts>

Layers:
- emb: Embedding cache (query embeddings)
- ret: Retrieval cache (hybrid retrieval results)
- llm: LLM answer cache
- meta: Metadata (corpus version, etc.)
"""

import logging
from typing import List, Optional
from .utils import canonicalize_query, sha256_hex, model_hash
from .redis_client import get_redis

logger = logging.getLogger(__name__)

# Key namespace prefix
APP_PREFIX = "finsight"

# Schema versions (bump when key structure changes)
EMBEDDING_SCHEMA_VERSION = "v1"
RETRIEVAL_SCHEMA_VERSION = "v1"
LLM_SCHEMA_VERSION = "v1"

# Corpus version key
CORPUS_VERSION_KEY = f"{APP_PREFIX}:meta:corpus_version"


def build_embedding_key(
    text: str,
    model_name: str = "intfloat/multilingual-e5-base",
    query_type: str = "q"
) -> str:
    """
    Build cache key for embedding.
    
    Format: finsight:emb:<type>:v1:<model_hash8>:<sha256(canonical_text)>
    
    Args:
        text: Query or document text
        model_name: Embedding model identifier
        query_type: "q" for query, "d" for document
        
    Returns:
        Cache key string
        
    Example:
        >>> build_embedding_key("Lãi suất là gì?", "intfloat/multilingual-e5-base")
        "finsight:emb:q:v1:3ac9f1b2:9c5d39e3..."
    """
    canonical = canonicalize_query(text)
    text_hash = sha256_hex(canonical, 32)
    m_hash = model_hash(model_name)
    
    return f"{APP_PREFIX}:emb:{query_type}:{EMBEDDING_SCHEMA_VERSION}:{m_hash}:{text_hash}"


def build_retrieval_key(
    query: str,
    top_k: int,
    corpus_version: str,
    k_dense: Optional[int] = None,
    k_fts: Optional[int] = None,
    k_rerank: Optional[int] = None
) -> str:
    """
    Build cache key for hybrid retrieval results.
    
    Format: finsight:ret:hybrid:v1:<corpus_ver>:k<top_k>:<sha256(canonical_query)>
    
    Args:
        query: Search query
        top_k: Final number of results
        corpus_version: Current corpus/index version
        k_dense: Optional dense retrieval K (included if provided)
        k_fts: Optional FTS retrieval K (included if provided)
        k_rerank: Optional rerank K (included if provided)
        
    Returns:
        Cache key string
    """
    canonical = canonicalize_query(query)
    query_hash = sha256_hex(canonical, 32)
    
    # Base key
    key = f"{APP_PREFIX}:ret:hybrid:{RETRIEVAL_SCHEMA_VERSION}:{corpus_version}:k{top_k}"
    
    # Add optional retrieval params if provided
    if k_dense is not None:
        key += f":kd{k_dense}"
    if k_fts is not None:
        key += f":kf{k_fts}"
    if k_rerank is not None:
        key += f":kr{k_rerank}"
    
    key += f":{query_hash}"
    
    return key


def build_llm_answer_key(
    question: str,
    chunk_ids: List[str],
    model: str,
    corpus_version: str
) -> str:
    """
    Build cache key for LLM answer.
    
    Format: finsight:llm:ans:v1:<corpus_ver>:<model>:<sha256(question|chunk_ids)>
    
    The key includes chunk IDs (sorted) to ensure different contexts
    produce different cache entries.
    
    Args:
        question: User's question
        chunk_ids: List of retrieved chunk IDs
        model: LLM model used
        corpus_version: Current corpus version
        
    Returns:
        Cache key string
    """
    canonical = canonicalize_query(question)
    
    # Sort chunk IDs for consistent ordering
    ids_str = ",".join(sorted(map(str, chunk_ids)))
    
    # Combine question and chunk IDs
    payload = f"{canonical}|{ids_str}"
    payload_hash = sha256_hex(payload, 32)
    
    # Sanitize model name for key (replace / with -)
    model_safe = model.replace("/", "-").replace(":", "-")
    
    return f"{APP_PREFIX}:llm:ans:{LLM_SCHEMA_VERSION}:{corpus_version}:{model_safe}:{payload_hash}"


async def get_corpus_version() -> str:
    """
    Get current corpus version from Redis.
    
    If not set, initializes to "1".
    
    Returns:
        Corpus version string
    """
    try:
        r = await get_redis()
        version = await r.get(CORPUS_VERSION_KEY)
        
        if version is None:
            # Initialize to 1 if not set
            await r.set(CORPUS_VERSION_KEY, "1")
            return "1"
        
        return version.decode("utf-8") if isinstance(version, bytes) else str(version)
    except Exception as e:
        logger.warning(f"Failed to get corpus version: {e}, using default '1'")
        return "1"


async def increment_corpus_version() -> str:
    """
    Increment corpus version (for cache invalidation).
    
    Should be called after document ingestion/updates.
    
    Returns:
        New corpus version string
    """
    try:
        r = await get_redis()
        new_version = await r.incr(CORPUS_VERSION_KEY)
        logger.info(f"Corpus version incremented to: {new_version}")
        return str(new_version)
    except Exception as e:
        logger.error(f"Failed to increment corpus version: {e}")
        raise


def build_document_embedding_key(
    doc_id: str,
    chunk_index: int,
    model_name: str = "intfloat/multilingual-e5-base"
) -> str:
    """
    Build cache key for document chunk embedding.
    
    Note: Document embeddings are typically stored in PostgreSQL/pgvector,
    not Redis. This is for optional caching during batch processing.
    
    Args:
        doc_id: Document ID
        chunk_index: Chunk index within document
        model_name: Embedding model
        
    Returns:
        Cache key string
    """
    m_hash = model_hash(model_name)
    return f"{APP_PREFIX}:emb:d:{EMBEDDING_SCHEMA_VERSION}:{m_hash}:{doc_id}:c{chunk_index}"
