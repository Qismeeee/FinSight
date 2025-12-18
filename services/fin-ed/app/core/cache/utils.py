"""
Utility functions for cache key generation and serialization.

Features:
- Unicode-safe query canonicalization (Vietnamese support)
- Secure hashing with SHA-256
- Efficient embedding serialization with msgpack
"""

import hashlib
import re
import unicodedata
from typing import List
import logging

logger = logging.getLogger(__name__)

# Try msgpack first (more efficient), fallback to JSON
try:
    import msgpack
    MSGPACK_AVAILABLE = True
except ImportError:
    MSGPACK_AVAILABLE = False
    logger.warning("msgpack not available, using JSON for serialization")

import json
import struct


def canonicalize_query(text: str) -> str:
    """
    Canonicalize query text for consistent cache key generation.
    
    Operations:
    1. Strip leading/trailing whitespace
    2. Normalize Unicode (NFKC) - important for Vietnamese diacritics
    3. Collapse multiple whitespace to single space
    4. Convert to lowercase (Vietnamese-safe)
    
    Args:
        text: Raw query text (Vietnamese or English)
        
    Returns:
        Canonicalized query string
        
    Example:
        >>> canonicalize_query("  Lãi  suất là   gì? ")
        "lãi suất là gì?"
    """
    if not text:
        return ""
    
    # Strip leading/trailing whitespace
    t = text.strip()
    
    # Normalize Unicode (NFKC for Vietnamese compatibility)
    t = unicodedata.normalize("NFKC", t)
    
    # Collapse multiple whitespace to single space
    t = re.sub(r"\s+", " ", t)
    
    # Lowercase (Vietnamese-safe with Python 3)
    t = t.lower()
    
    return t


def sha256_hex(text: str, length: int = 32) -> str:
    """
    Generate SHA-256 hash of text as hexadecimal string.
    
    Args:
        text: Text to hash
        length: Number of hex characters to return (default: 32)
        
    Returns:
        Hexadecimal hash string (truncated to length)
        
    Example:
        >>> sha256_hex("hello", 16)
        "2cf24dba5fb0a30e"
    """
    h = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return h[:length]


def model_hash(model_name: str) -> str:
    """
    Generate short hash of model name for cache key.
    
    Args:
        model_name: Model identifier (e.g., "intfloat/multilingual-e5-base")
        
    Returns:
        8-character hash of model name
    """
    return sha256_hex(model_name, 8)


def serialize_embedding(vec: List[float]) -> bytes:
    """
    Serialize embedding vector to bytes.
    
    Uses msgpack if available (more efficient), otherwise JSON.
    For 768-dim float32: ~3KB with msgpack vs ~6KB with JSON.
    
    Args:
        vec: Embedding vector (list of floats)
        
    Returns:
        Serialized bytes
    """
    if MSGPACK_AVAILABLE:
        return msgpack.packb(vec, use_bin_type=True)
    else:
        return json.dumps(vec).encode("utf-8")


def deserialize_embedding(data: bytes) -> List[float]:
    """
    Deserialize embedding vector from bytes.
    
    Automatically detects format (msgpack or JSON).
    
    Args:
        data: Serialized embedding bytes
        
    Returns:
        Embedding vector (list of floats)
    """
    if not data:
        return []
    
    if MSGPACK_AVAILABLE:
        try:
            return msgpack.unpackb(data, raw=False)
        except Exception:
            # Fallback to JSON if msgpack fails
            pass
    
    return json.loads(data.decode("utf-8"))


def serialize_json(obj: dict) -> bytes:
    """
    Serialize dictionary to JSON bytes.
    
    Args:
        obj: Dictionary to serialize
        
    Returns:
        JSON bytes
    """
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


def deserialize_json(data: bytes) -> dict:
    """
    Deserialize JSON bytes to dictionary.
    
    Args:
        data: JSON bytes
        
    Returns:
        Deserialized dictionary
    """
    if not data:
        return {}
    return json.loads(data.decode("utf-8"))


def serialize_embedding_binary(vec: List[float]) -> bytes:
    """
    Serialize embedding to raw float32 binary (most compact).
    
    768 floats * 4 bytes = 3072 bytes exactly.
    
    Args:
        vec: Embedding vector
        
    Returns:
        Raw binary bytes
    """
    return struct.pack(f"{len(vec)}f", *vec)


def deserialize_embedding_binary(data: bytes, dim: int = 768) -> List[float]:
    """
    Deserialize raw float32 binary to embedding.
    
    Args:
        data: Raw binary bytes
        dim: Embedding dimension (default: 768)
        
    Returns:
        Embedding vector
    """
    return list(struct.unpack(f"{dim}f", data))
