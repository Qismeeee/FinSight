"""
RAG Engine module - Production-ready RAG orchestration.

This module exports the main RAG engine and singleton accessor.
"""

from app.core.rag.engine import RAGEngine, get_rag_engine, LLMClient

__all__ = [
    "RAGEngine",
    "get_rag_engine",
    "LLMClient"
]
