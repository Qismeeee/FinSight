"""
Cached Production RAG Engine with Redis caching at all layers.

Extends ProductionRAGEngine with:
- Embedding cache (7 days TTL)
- Retrieval cache (30 min TTL)
- LLM answer cache (2 hours TTL)

Uses cache-aside pattern with graceful fallback on failures.
"""

import logging
import time
from typing import Dict, Any, Optional
from datetime import datetime

from app.core.retrieval.pgvector_store import PgVectorStore
from app.core.embeddings.cached_embedder import create_cached_embedder, CachedEmbedder
from app.core.reranker.simple_reranker import SimpleReranker
from app.core.retrieval.cached_hybrid_retriever import CachedHybridRetriever
from app.core.llm.cached_client import CachedLLMClient, create_cached_llm_client
from app.core.llm.client import LLMClient
from app.services.cached_rag_service import CachedRAGService
from app.core.cache.redis_client import get_redis, close_redis, health_check as redis_health_check
from app.core.cache.keys import get_corpus_version, increment_corpus_version
from app.schemas.education import EducationQuery, EducationResponse
from app.core.config import settings

logger = logging.getLogger(__name__)


class CachedProductionRAGEngine:
    """
    Production RAG engine with Redis caching at all layers.
    
    Components:
    - PgVectorStore: PostgreSQL with pgvector extension
    - CachedEmbedder: Embedding with Redis cache (7-day TTL)
    - SimpleReranker: Cross-encoder reranker
    - CachedHybridRetriever: Retrieval with Redis cache (30-min TTL)
    - CachedLLMClient: LLM with Redis cache (2-hour TTL)
    - CachedRAGService: End-to-end cached RAG pipeline
    
    Cache Strategy:
    - Embedding: Cache query embeddings, skip document embeddings (stored in pgvector)
    - Retrieval: Cache hybrid retrieval results, keyed by query + params + corpus_version
    - LLM: Cache answers, keyed by question + chunk_ids + model + corpus_version
    - Invalidation: Bump corpus_version after document updates
    """
    
    def __init__(self):
        """Initialize engine (components created during initialize())."""
        self.vector_store: Optional[PgVectorStore] = None
        self.embedder: Optional[CachedEmbedder] = None
        self.reranker: Optional[SimpleReranker] = None
        self.retriever: Optional[CachedHybridRetriever] = None
        self.llm_client: Optional[CachedLLMClient] = None
        self.rag_service: Optional[CachedRAGService] = None
        self.is_initialized = False
        
        logger.info("CachedProductionRAGEngine instance created")
    
    async def initialize(self):
        """
        Initialize all cached RAG components.
        
        Steps:
        1. Connect to Redis cache
        2. Connect to PostgreSQL vector store
        3. Load cached embedding service
        4. Load reranker model
        5. Create cached hybrid retriever
        6. Initialize cached LLM client
        7. Create cached RAG service
        """
        if self.is_initialized:
            logger.warning("Cached RAG engine already initialized")
            return
        
        try:
            start_time = time.time()
            logger.info("=" * 60)
            logger.info("Initializing Cached Production RAG Engine")
            logger.info("=" * 60)
            
            # Step 1: Connect to Redis
            logger.info("[1/7] Connecting to Redis cache...")
            redis_start = time.time()
            
            try:
                redis = await get_redis()
                await redis.ping()
                corpus_ver = await get_corpus_version()
                logger.info(
                    f"✅ Redis connected in {time.time() - redis_start:.2f}s "
                    f"(corpus_version={corpus_ver})"
                )
            except Exception as e:
                logger.warning(f"⚠️ Redis connection failed: {e}. Caching disabled.")
            
            # Step 2: Initialize vector store
            logger.info("[2/7] Connecting to PostgreSQL vector store...")
            vector_start = time.time()
            
            database_url = settings.get_asyncpg_url()
            logger.info(f"Database URL scheme: {database_url.split('://')[0]}")
            
            from app.core.retrieval.pgvector_store import create_pgvector_store_from_settings
            self.vector_store = create_pgvector_store_from_settings(database_url, settings)
            await self.vector_store.connect()
            await self.vector_store._ensure_tables()
            
            logger.info(
                f"✅ Vector store connected in {time.time() - vector_start:.2f}s"
            )
            
            # Step 3: Load cached embedding service
            logger.info("[3/7] Loading cached embedding service...")
            embed_start = time.time()
            
            try:
                allow_remote = getattr(settings, 'EMBEDDING_ALLOW_REMOTE', True)
                self.embedder = create_cached_embedder(
                    model_name=settings.EMBEDDING_MODEL_NAME,
                    device=settings.EMBEDDING_DEVICE,
                    allow_remote=allow_remote
                )
                self.embedder.load_model()
                
                logger.info(
                    f"✅ Cached embedder loaded in {time.time() - embed_start:.2f}s "
                    f"(dim={settings.EMBEDDING_DIM}, cache_enabled={settings.ENABLE_EMBEDDING_CACHE})"
                )
            except Exception as e:
                logger.error(f"❌ Failed to load embedding model: {e}", exc_info=True)
                self.embedder = None
                logger.warning("⚠️ Embedding-based retrieval will be disabled. RAG will use LLM-only mode.")
            
            # Step 4: Load reranker
            logger.info("[4/7] Loading reranker model...")
            rerank_start = time.time()
            
            self.reranker = SimpleReranker()
            
            logger.info(
                f"✅ Reranker loaded in {time.time() - rerank_start:.2f}s"
            )
            
            # Step 5: Create cached hybrid retriever
            logger.info("[5/7] Initializing cached hybrid retriever...")
            
            if self.embedder is None:
                logger.warning("⚠️ Skipping hybrid retriever initialization - embedder unavailable")
                self.retriever = None
            else:
                self.retriever = CachedHybridRetriever(
                    vector_store=self.vector_store,
                    embedder=self.embedder,
                    reranker=self.reranker,
                    config=settings
                )
                
                logger.info(
                    f"✅ Cached hybrid retriever initialized "
                    f"(cache_enabled={settings.ENABLE_QUERY_CACHE})"
                )
            
            # Step 6: Initialize cached LLM client
            logger.info("[6/7] Initializing cached LLM client...")
            
            self.llm_client = create_cached_llm_client()
            
            logger.info(
                f"✅ Cached LLM client initialized "
                f"(primary={settings.PRIMARY_MODEL})"
            )
            
            # Step 7: Create cached RAG service
            logger.info("[7/7] Creating cached RAG service...")
            
            self.rag_service = CachedRAGService(
                retriever=self.retriever,
                llm_client=self.llm_client,
                top_k=settings.TOP_K,
                max_context_chars=settings.MAX_CONTEXT_CHARS
            )
            
            logger.info("✅ Cached RAG service created")
            
            self.is_initialized = True
            init_time = time.time() - start_time
            
            logger.info("=" * 60)
            logger.info(f"✅ Cached Production RAG Engine initialized in {init_time:.2f}s")
            logger.info("=" * 60)
            logger.info("Components:")
            logger.info(f"  - Redis Cache: {settings.REDIS_URL}")
            logger.info(f"  - Vector Store: PostgreSQL + pgvector")
            logger.info(f"  - Embedder: {settings.EMBEDDING_MODEL_NAME} (Cached)")
            logger.info(f"  - Reranker: {settings.RERANKER_MODEL_NAME}")
            logger.info(f"  - LLM: {settings.PRIMARY_MODEL} (Cached)")
            logger.info(f"  - Retrieval: Hybrid (dense + sparse + RRF + rerank) (Cached)")
            logger.info("Cache Configuration:")
            logger.info(f"  - Embedding TTL: 7 days")
            logger.info(f"  - Retrieval TTL: 30 minutes")
            logger.info(f"  - LLM Answer TTL: 2 hours")
            logger.info("=" * 60)
            
        except Exception as e:
            logger.error(f"Failed to initialize cached RAG engine: {e}", exc_info=True)
            self.is_initialized = False
            raise
    
    async def query(
        self,
        query: EducationQuery,
        skip_cache: bool = False
    ) -> EducationResponse:
        """
        Process a query through the cached RAG pipeline.
        
        Args:
            query: User's education query
            skip_cache: Force bypass all caches (for testing)
            
        Returns:
            EducationResponse with answer and citations
            
        Raises:
            RuntimeError: If engine not initialized or retrieval unavailable
        """
        if not self.is_initialized:
            raise RuntimeError("Cached RAG engine not initialized. Call initialize() first.")
        
        if self.retriever is None:
            raise RuntimeError("RETRIEVAL_UNAVAILABLE: Embedding model failed to load. RAG retrieval is temporarily unavailable.")
        
        return await self.rag_service.query(query, skip_cache=skip_cache)
    
    async def ingest_documents(self, file_paths: list, **kwargs) -> Dict[str, Any]:
        """
        Ingest documents into the vector store.
        
        After successful ingestion, increments corpus_version to
        invalidate retrieval and LLM caches.
        
        Args:
            file_paths: List of file paths to ingest
            
        Returns:
            Dict with ingestion results
        """
        if not self.is_initialized:
            raise RuntimeError("Cached RAG engine not initialized. Call initialize() first.")
        
        from app.parsing.document_parser import parse_document
        import hashlib
        
        start_time = time.time()
        total_chunks = 0
        processed_docs = 0
        
        for file_path in file_paths:
            try:
                logger.info(f"Processing document: {file_path}")
                
                parsed = await parse_document(file_path)
                if not parsed or not parsed.get("chunks"):
                    logger.warning(f"No chunks extracted from {file_path}")
                    continue
                
                chunks = parsed["chunks"]
                
                texts = [c.get("text", "") for c in chunks if c.get("text")]
                if not texts:
                    continue
                
                # Use cached embedder for document embeddings
                embeddings = self.embedder.embed_documents(texts)
                
                content = "".join(texts)
                content_hash = hashlib.sha256(content.encode()).hexdigest()
                
                doc_meta = {
                    "external_id": str(file_path),
                    "title": parsed.get("title", file_path.split("/")[-1] if "/" in str(file_path) else str(file_path).split("\\")[-1]),
                    "file_path": str(file_path),
                    "file_type": parsed.get("file_type", "unknown"),
                    "file_size": parsed.get("file_size", 0),
                    "total_pages": parsed.get("total_pages"),
                    "source_type": parsed.get("source_type", "pdf"),
                    "language": parsed.get("language", "vi"),
                    "status": "processing",
                    "content_hash": content_hash,
                    "metadata": parsed.get("metadata", {})
                }
                
                doc_id, content_changed = await self.vector_store.upsert_document_v2(doc_meta)
                
                if content_changed:
                    await self.vector_store.delete_chunks_for_document(doc_id)
                    
                    chunk_metadata = []
                    for i, c in enumerate(chunks):
                        chunk_metadata.append({
                            "chunk_index": i,
                            "page_number": c.get("page_number"),
                            "title": doc_meta["title"]
                        })
                    
                    await self.vector_store.insert_chunks(
                        doc_id=doc_id,
                        chunks=texts,
                        embeddings=embeddings,
                        metadata=chunk_metadata
                    )
                    
                    await self.vector_store.update_document_stats(
                        doc_id=doc_id,
                        total_chunks=len(texts),
                        total_tokens=sum(len(t.split()) for t in texts),
                        status="completed"
                    )
                
                total_chunks += len(texts)
                processed_docs += 1
                logger.info(f"✅ Ingested {len(texts)} chunks from {file_path}")
                
            except Exception as e:
                logger.error(f"Failed to ingest {file_path}: {e}", exc_info=True)
                continue
        
        # Invalidate caches by incrementing corpus version
        if processed_docs > 0:
            try:
                new_version = await increment_corpus_version()
                logger.info(f"Corpus version incremented to {new_version} (cache invalidated)")
            except Exception as e:
                logger.warning(f"Failed to increment corpus version: {e}")
        
        duration = time.time() - start_time
        
        return {
            "total_documents": processed_docs,
            "total_chunks": total_chunks,
            "duration_sec": round(duration, 2),
            "cache_invalidated": processed_docs > 0
        }
    
    async def health_check(self) -> Dict[str, Any]:
        """
        Health check for cached RAG engine components.
        
        Returns:
            Health status dict including cache status
        """
        try:
            health = {
                "status": "healthy" if self.is_initialized else "not_initialized",
                "timestamp": datetime.utcnow().isoformat(),
                "components": {}
            }
            
            if not self.is_initialized:
                return health
            
            # Check Redis cache
            try:
                redis_healthy = await redis_health_check()
                corpus_ver = await get_corpus_version() if redis_healthy else "unknown"
                health["components"]["redis_cache"] = {
                    "status": "healthy" if redis_healthy else "unhealthy",
                    "corpus_version": corpus_ver,
                    "embedding_cache": settings.ENABLE_EMBEDDING_CACHE,
                    "query_cache": settings.ENABLE_QUERY_CACHE
                }
            except Exception as e:
                health["components"]["redis_cache"] = {
                    "status": "unhealthy",
                    "error": str(e)
                }
            
            # Check vector store
            if self.vector_store and self.vector_store.pool:
                try:
                    async with self.vector_store.pool.acquire() as conn:
                        result = await conn.fetchval(
                            "SELECT COUNT(*) FROM knowledge_chunks"
                        )
                    health["components"]["vector_store"] = {
                        "status": "healthy",
                        "total_chunks": result
                    }
                except Exception as e:
                    health["components"]["vector_store"] = {
                        "status": "unhealthy",
                        "error": str(e)
                    }
            else:
                health["components"]["vector_store"] = {"status": "not_connected"}
            
            # Check embedder
            health["components"]["embedder"] = {
                "status": "healthy" if self.embedder else "not_loaded",
                "model": settings.EMBEDDING_MODEL_NAME,
                "dimension": settings.EMBEDDING_DIM,
                "cached": True
            }
            
            # Check reranker
            health["components"]["reranker"] = {
                "status": "healthy" if self.reranker else "not_loaded",
                "model": settings.RERANKER_MODEL_NAME
            }
            
            # Check LLM client
            health["components"]["llm_client"] = {
                "status": "healthy" if self.llm_client else "not_initialized",
                "primary_model": settings.PRIMARY_MODEL,
                "cached": True
            }
            
            # Overall status
            all_healthy = all(
                comp.get("status") in ["healthy", "not_loaded"]
                for comp in health["components"].values()
            )
            health["status"] = "healthy" if all_healthy else "degraded"
            
            return health
            
        except Exception as e:
            logger.error(f"Health check failed: {e}", exc_info=True)
            return {
                "status": "unhealthy",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }
    
    async def get_engine_stats(self) -> Dict[str, Any]:
        """Get comprehensive engine statistics including cache info."""
        if not self.is_initialized:
            return {"status": "not_initialized"}
        
        stats = {
            "status": "initialized",
            "cache_enabled": {
                "embedding": settings.ENABLE_EMBEDDING_CACHE,
                "retrieval": settings.ENABLE_QUERY_CACHE,
                "llm_answer": settings.ENABLE_QUERY_CACHE
            },
            "cache_ttl": {
                "embedding": "7 days",
                "retrieval": "30 minutes",
                "llm_answer": "2 hours"
            },
            "components": {
                "redis_cache": settings.REDIS_URL,
                "vector_store": "PostgreSQL + pgvector",
                "embedder": f"{settings.EMBEDDING_MODEL_NAME} (Cached)",
                "reranker": f"{settings.RERANKER_MODEL_NAME}",
                "llm": f"{settings.PRIMARY_MODEL} (Cached)",
                "retrieval": "Hybrid (dense + sparse + RRF + rerank) (Cached)"
            },
            "configuration": {
                "embedding_dim": settings.EMBEDDING_DIM,
                "top_k": settings.TOP_K,
                "k_dense": settings.K_DENSE,
                "k_fts": settings.K_FTS,
                "k_rerank": settings.K_RERANK,
                "max_context_chars": settings.MAX_CONTEXT_CHARS,
                "llm_temperature": settings.LLM_TEMPERATURE,
                "llm_max_tokens": settings.LLM_MAX_TOKENS
            }
        }
        
        # Get corpus version
        try:
            stats["corpus_version"] = await get_corpus_version()
        except:
            stats["corpus_version"] = "unknown"
        
        # Add vector store statistics
        if self.vector_store and self.vector_store.pool:
            try:
                async with self.vector_store.pool.acquire() as conn:
                    doc_count = await conn.fetchval(
                        "SELECT COUNT(*) FROM knowledge_documents"
                    )
                    chunk_count = await conn.fetchval(
                        "SELECT COUNT(*) FROM knowledge_chunks"
                    )
                    
                    stats["vector_store"] = {
                        "total_documents": doc_count,
                        "total_chunks": chunk_count,
                        "avg_chunks_per_doc": round(chunk_count / doc_count, 1) if doc_count > 0 else 0
                    }
            except Exception as e:
                logger.error(f"Failed to get vector store stats: {e}")
                stats["vector_store"] = {"error": str(e)}
        
        return stats
    
    async def invalidate_caches(self) -> Dict[str, Any]:
        """
        Manually invalidate all caches by incrementing corpus version.
        
        Returns:
            Invalidation result
        """
        try:
            old_version = await get_corpus_version()
            new_version = await increment_corpus_version()
            
            return {
                "success": True,
                "old_version": old_version,
                "new_version": new_version,
                "message": "All caches invalidated"
            }
        except Exception as e:
            logger.error(f"Failed to invalidate caches: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def close(self):
        """Close all connections and cleanup resources."""
        logger.info("Shutting down Cached Production RAG Engine...")
        
        if self.vector_store:
            await self.vector_store.close()
            logger.info("✅ Vector store closed")
        
        try:
            await close_redis()
            logger.info("✅ Redis connection closed")
        except Exception as e:
            logger.warning(f"Error closing Redis: {e}")
        
        self.is_initialized = False
        logger.info("✅ Cached Production RAG Engine shut down")


# Global instance
cached_production_rag_engine = CachedProductionRAGEngine()
