"""
API v1 routers for RAG endpoints.
"""

from app.api.v1.rag_endpoints import router as rag_router
from app.api.v1.voice_endpoints import router as voice_router

__all__ = ["rag_router", "voice_router"]
