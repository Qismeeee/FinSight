from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
import os
import uvicorn
import asyncio
import json
import logging
import time
from typing import List, Optional, AsyncGenerator
from datetime import datetime
import uuid

from app.api.endpoints import education, content, feedback, admin, topics
# Temporarily disable mcp due to missing onnxruntime dependency
# from app.api.endpoints import mcp
from app.api.v1 import eval_endpoints, rag_endpoints, documents, ai_endpoints
from app.api.v1 import admin_rag_endpoints, assistant_endpoints, voice_endpoints, text2sql_endpoints
from app.core.config import settings
from app.core.database import get_db, engine, Base
from app.models import models, vector_models
from app.core.rag_engine_production import production_rag_engine
from app.middleware.rate_limit import RateLimiter
from app.core.telemetry import setup_telemetry

logger = logging.getLogger(__name__)

# Optional test endpoints (development only)
try:
    from test_endpoints import test_router
except ModuleNotFoundError:
    test_router = None
    logger.warning("Test endpoints module not found; skipping /test routes")


# ==================== Middleware ====================

class RequestIDMiddleware(BaseHTTPMiddleware):
    """Add unique request ID to each request"""

    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id

        return response


class LoggingMiddleware(BaseHTTPMiddleware):
    """Log all requests with timing"""

    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        request_id = getattr(request.state, "request_id", "unknown")

        # Log request
        logger.info(f"[{request_id}] {request.method} {request.url.path}")

        # Process request
        response = await call_next(request)

        # Log response
        duration = time.time() - start_time
        logger.info(
            f"[{request_id}] {request.method} {request.url.path} "
            f"- {response.status_code} ({duration*1000:.2f}ms)"
        )

        return response


# Note: Database tables are created by init scripts (04_fin_ed_schema.sql)
# Base.metadata.create_all is disabled to prevent schema drift
print("Database tables managed by init scripts")

app = FastAPI(
    title="FinSight Financial Education RAG Service",
    description="RAG-powered financial education Q&A with trusted citations",
    version="1.0.0",
    openapi_url="/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Initialize Prometheus metrics
Instrumentator().instrument(app).expose(
    app, endpoint="/metrics", include_in_schema=False)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(RequestIDMiddleware)
app.add_middleware(LoggingMiddleware)

rate_limiter = RateLimiter(
    redis_url=settings.REDIS_URL,
    requests_per_minute=settings.RATE_LIMIT_REQUESTS_PER_MINUTE,
    enabled=settings.RATE_LIMIT_ENABLED
)

# Add rate limiting middleware if enabled
# We inline the rate limiting logic to avoid async initialization issues
if settings.RATE_LIMIT_ENABLED:
    class RateLimitMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next):
            # Skip health and docs endpoints
            SKIP_PATHS = {"/health", "/", "/docs", "/redoc", "/openapi.json"}
            if request.url.path in SKIP_PATHS:
                return await call_next(request)

            # Get client key
            if hasattr(request.state, "user_id") and request.state.user_id:
                client_key = f"user:{request.state.user_id}"
            else:
                forwarded = request.headers.get("X-Forwarded-For")
                if forwarded:
                    ip = forwarded.split(",")[0].strip()
                else:
                    ip = request.client.host if request.client else "unknown"
                client_key = f"ip:{ip}"

            # Check rate limit
            allowed, remaining, reset_time = await rate_limiter.check_rate_limit(client_key)

            if not allowed:
                logger.warning(f"Rate limit exceeded for {client_key}")
                from fastapi import HTTPException
                raise HTTPException(
                    status_code=429,
                    detail="Rate limit exceeded. Please try again later.",
                    headers={
                        "X-RateLimit-Limit": str(settings.RATE_LIMIT_REQUESTS_PER_MINUTE),
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": str(reset_time),
                        "Retry-After": "60"
                    }
                )

            response = await call_next(request)

            response.headers["X-RateLimit-Limit"] = str(
                settings.RATE_LIMIT_REQUESTS_PER_MINUTE)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            response.headers["X-RateLimit-Reset"] = str(reset_time)

            return response

    app.add_middleware(RateLimitMiddleware)

setup_telemetry(app, service_name=settings.SERVICE_NAME)

app.include_router(education.router, prefix="/ask", tags=["Education Q&A"])
app.include_router(content.router, prefix="/content",
                   tags=["Content Management"])
app.include_router(feedback.router, prefix="/feedback",
                   tags=["Quality Assurance"])
app.include_router(topics.router, prefix="/topics",
                   tags=["Content Management"])
app.include_router(admin.router, prefix="/admin", tags=["Admin"])
# Temporarily disable mcp router due to missing onnxruntime dependency
# app.include_router(mcp.router, prefix="/mcp", tags=["MCP Tools"])
app.include_router(eval_endpoints.router, tags=["RAG Evaluation"])

# Mount v1 API endpoints matching test_full.md
app.include_router(rag_endpoints.router, prefix="/api/v1", tags=["RAG Core"])
app.include_router(
    documents.router, prefix="/api/v1/documents", tags=["Documents"])
app.include_router(ai_endpoints.router, prefix="/api/v1", tags=["AI Services"])
app.include_router(text2sql_endpoints.router,
                   prefix="/api/v1", tags=["Text2SQL"])

# Admin RAG endpoints (protected by X-Admin-API-Key)
app.include_router(admin_rag_endpoints.router,
                   prefix="/api/v1", tags=["Admin RAG"])

# Unified Assistant API (uses CoordinatorAgent)
app.include_router(assistant_endpoints.router,
                   prefix="/api/v1", tags=["Assistant"])

# Voice API (Speech-to-Text + Voice Chat)
app.include_router(voice_endpoints.router, prefix="/api/v1", tags=["Voice"])

# Include test endpoints for debugging (temporary)
if test_router:
    app.include_router(test_router, prefix="/test", tags=["Test Endpoints"])

# Temporarily disable RAG engine for MCP due to missing onnxruntime dependency
# mcp.set_rag_engine(production_rag_engine)


@app.on_event("startup")
async def startup_event():
    print("🚀 [STARTUP] Starting FinSight Education API...")
    logger.info("🚀 Starting FinSight Education API...")

    # Rate limiting is configured via direct middleware registration before startup
    # Cannot add middleware during startup - must be done during app initialization
    if settings.RATE_LIMIT_ENABLED:
        logger.info(
            f"✅ Rate limiting enabled: {settings.RATE_LIMIT_REQUESTS_PER_MINUTE} requests/minute")

    try:
        openai_key = os.getenv("OPENAI_API_KEY")
        print(f"🔑 [STARTUP] OPENAI_API_KEY exists: {bool(openai_key)}")

        if not openai_key:
            print("⚠️ [STARTUP] OPENAI_API_KEY not found!")
            logger.warning(
                "⚠️ OPENAI_API_KEY not found - RAG engine will not be initialized")
            logger.warning(
                "⚠️ Set OPENAI_API_KEY environment variable to enable RAG features")
            logger.warning(
                "⚠️ Service will return 503 for AI endpoints until configured")
        else:
            print("🔧 [STARTUP] Initializing Production RAG engine...")
            logger.info("Initializing Production RAG engine...")
            try:
                await asyncio.wait_for(production_rag_engine.initialize(), timeout=120)
                print("✅ [STARTUP] RAG engine initialized!")
                logger.info("✅ Production RAG engine initialized successfully")
            except asyncio.TimeoutError:
                logger.error(
                    "❌ RAG engine initialization timed out after 120s")
                logger.error("⚠️ Service will run in degraded mode")
    except Exception as e:
        logger.error(
            f"❌ Failed to initialize Production RAG engine: {e}", exc_info=True)
        logger.error(
            "⚠️ Service will run in degraded mode - AI endpoints will return 503")

    # Pre-warm document parser and embedding model (runs in background)
    asyncio.create_task(_warmup_ingestion_components())

    # Initialize news crawler scheduler
    try:
        from app.core.scheduler import init_scheduler
        init_scheduler()
        logger.info("✅ News crawler scheduler initialized")
    except Exception as e:
        logger.warning(f"⚠️ Could not initialize scheduler: {e}")

    logger.info("🎉 FinSight Education API is ready!")


async def _warmup_ingestion_components():
    """
    Pre-warm heavy ingestion components in background to avoid first-request latency.
    This includes:
    - Vietnamese dictionary loading for document parser
    - SentenceTransformer embedding model loading
    """
    try:
        logger.info("🔥 Pre-warming ingestion components in background...")

        # 1. Pre-warm document parser (loads Vietnamese dictionary)
        from app.parsing.document_parser import get_parser
        await asyncio.to_thread(get_parser, True, "tesseract")
        logger.info("✅ Document parser pre-warmed")

        # 2. Pre-warm embedding model (downloads/loads ~400MB model)
        from app.core.ingestion import get_ingestion_service
        try:
            service = await asyncio.wait_for(get_ingestion_service(), timeout=180)
            if service.embedder:
                await asyncio.to_thread(service.embedder.load_model)
                logger.info("✅ Embedding model pre-warmed")
        except asyncio.TimeoutError:
            logger.warning(
                "⚠️ Embedding model warmup timed out (will load on first use)")
        except Exception as e:
            logger.warning(f"⚠️ Could not pre-warm embedding model: {e}")

        logger.info("🎉 Ingestion components pre-warmed successfully")

    except Exception as e:
        logger.warning(f"⚠️ Background warmup failed (non-critical): {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    # Shutdown scheduler
    try:
        from app.core.scheduler import shutdown_scheduler
        shutdown_scheduler()
    except Exception as e:
        logger.warning(f"Error shutting down scheduler: {e}")

    await rate_limiter.close()
    logger.info("👋 FinSight Education API shutdown complete")


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "fin-ed",
        "timestamp": datetime.utcnow(),
        "rag_initialized": getattr(production_rag_engine, 'is_initialized', False)
    }


@app.get("/")
async def root():
    return {
        "message": "FinSight Education API is running",
        "version": "1.0.0",
        "features": ["RAG chat", "Document analysis", "AI-powered insights", "News Crawler"],
        "rag_status": "initialized" if getattr(production_rag_engine, 'is_initialized', False) else "not_initialized"
    }


@app.get("/scheduler/status")
async def get_scheduler_status():
    """Get scheduler status and jobs."""
    try:
        from app.core.scheduler import get_job_status
        return get_job_status()
    except Exception as e:
        return {"status": "error", "error": str(e)}


@app.post("/scheduler/run/{job_id}")
async def run_scheduler_job(job_id: str):
    """Manually trigger a scheduler job."""
    try:
        from app.core.scheduler import run_job_now
        result = await run_job_now(job_id)
        return {"status": "success", "result": result}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8003)
