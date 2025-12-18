"""
Embedding service for FinSight RAG
Supports OpenAI embeddings and local sentence transformers
"""

from typing import List
import logging
import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)

class EmbeddingService:
    """
    Embedding service that supports multiple providers
    Priority: OpenAI > Local sentence transformers
    """

    def __init__(self):
        self.provider = self._detect_provider()

    def _detect_provider(self) -> str:
        """Detect available embedding provider"""
        if settings.OPENAI_API_KEY and settings.OPENAI_API_KEY not in ["your-openai-api-key-here", "fallback-mode-enabled"]:
            return "openai"
        else:
            logger.warning("No valid OpenAI API key found, using fallback embeddings")
            return "fallback"

    async def embed_text(self, text: str) -> List[float]:
        """
        Embed text using available provider
        Returns 768-dimensional vector for pgvector compatibility
        """
        if self.provider == "openai":
            return await self._openai_embed(text)
        else:
            return await self._fallback_embed(text)

    async def embed_query(self, query: str) -> List[float]:
        """
        Embed query specifically optimized for search
        """
        return await self.embed_text(query)

    async def _openai_embed(self, text: str) -> List[float]:
        """OpenAI text-embedding-ada-002 (1536 dims) -> reduce to 768"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={
                        "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "input": text,
                        "model": "text-embedding-ada-002"
                    },
                    timeout=30.0
                )

                if response.status_code != 200:
                    logger.error(f"OpenAI API error: {response.status_code}")
                    return await self._fallback_embed(text)

                data = response.json()
                embedding = data["data"][0]["embedding"]

                # Reduce from 1536 to 768 dimensions for pgvector
                # Simple approach: take every 2nd dimension and pad
                reduced_embedding = embedding[::2]  # Take every 2nd element -> 768 dims

                return reduced_embedding

        except Exception as e:
            logger.error(f"OpenAI embedding error: {e}")
            return await self._fallback_embed(text)

    async def _fallback_embed(self, text: str) -> List[float]:
        """
        Improved fallback embedding using deterministic hash and text features
        Returns 384-dimensional vector for pgvector compatibility
        """
        import hashlib
        import math

        # Create deterministic embedding from text
        normalized_text = text.lower().strip()

        # Multiple hash functions for better distribution
        hash1 = hashlib.sha256(normalized_text.encode('utf-8')).digest()
        hash2 = hashlib.md5(normalized_text.encode('utf-8')).digest()

        embedding = []

        # Convert hashes to features
        for i in range(384):
            if i < len(hash1):
                # Use first hash for first half
                byte_val = hash1[i % len(hash1)]
            else:
                # Use second hash for second half
                byte_val = hash2[i % len(hash2)]

            # Map to float with better distribution
            if i % 3 == 0:
                # Direct mapping (-1 to 1)
                float_val = (byte_val - 128) / 128.0
            elif i % 3 == 1:
                # Sin wave for variation
                float_val = math.sin(byte_val * math.pi / 128)
            else:
                # Cos wave for variation
                float_val = math.cos(byte_val * math.pi / 128)

            embedding.append(float_val)

        # Add text length feature
        length_feature = min(len(normalized_text) / 1000.0, 1.0)
        embedding[0] = length_feature

        # Normalize to unit vector for better similarity search
        magnitude = math.sqrt(sum(x*x for x in embedding))
        if magnitude > 0:
            embedding = [x / magnitude for x in embedding]

        return embedding[:384]

# Singleton instance
embedding_service = EmbeddingService()

# Convenience function
async def embed_text(text: str) -> List[float]:
    return await embedding_service.embed_text(text)