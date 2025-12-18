from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
import uvicorn
import os
import logging
from contextlib import asynccontextmanager

from app.api.endpoints import categories, budgets, analytics, transactions, mcp, goals, goal_milestones, notifications, recurring
from app.api.endpoints import budget_analytics, recurring_analytics
from app.api.endpoints import vnpay_payment, dev_seed, internal, rag_proxy, admin_dashboard
# from app.api.endpoints import vietnam_fixed as vietnam  # Temporarily disabled to isolate import issues
from app.core.database import engine
from app.core.rate_limiter import rate_limit_middleware
from app.models.category import Base
from app.models.budget import Budget
from app.models.transaction import Transaction
from app.models.category_correction import CategoryCorrection
from app.models.recurring_transaction import RecurringTransaction
from app.ml.categorizer import CategoryPredictor
from app.core.auth import get_current_user_id
from app.core.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# API prefix for versioning
API_PREFIX = "/api/v1"

# Scheduler instance
scheduler = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global scheduler

    # Note: Database tables are created by init scripts (02_budget_schema.sql)
    # Base.metadata.create_all is disabled to prevent schema drift
    print("✅ Database tables managed by init scripts")

    # Initialize ML model
    try:
        predictor = CategoryPredictor()
        app.state.category_predictor = predictor
        await predictor.load_or_train_model()
        print("✅ ML model initialized")
    except Exception as e:
        print(f"⚠️ Could not initialize ML model: {e}")
        app.state.category_predictor = None

    # Initialize scheduler for recurring transactions
    try:
        from app.core.scheduler import init_scheduler, shutdown_scheduler
        scheduler = init_scheduler()
        print("✅ Scheduler initialized for recurring transactions")
    except Exception as e:
        print(f"⚠️ Could not initialize scheduler: {e}")
        scheduler = None

    yield

    # Shutdown
    if scheduler is not None:
        try:
            from app.core.scheduler import shutdown_scheduler
            shutdown_scheduler()
            print("✅ Scheduler shutdown complete")
        except Exception as e:
            print(f"⚠️ Error shutting down scheduler: {e}")


app = FastAPI(
    title="FinSight Budget Service",
    description="Budget management and transaction categorization service with ML prediction",
    version="1.0.0",
    lifespan=lifespan,
    swagger_ui_parameters={
        "defaultModelsExpandDepth": -1,
        "displayRequestDuration": True,
        "docExpansion": "none",
        "operationsSorter": "method",
        "showExtensions": True,
        "showCommonExtensions": True,
        "tryItOutEnabled": True,
        "deepLinking": True,
        "defaultModelExpandDepth": 0
    }
)

# Initialize Prometheus metrics
Instrumentator().instrument(app).expose(
    app, endpoint="/metrics", include_in_schema=False)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add rate limiting middleware
app.middleware("http")(rate_limit_middleware)

# Include routers
app.include_router(transactions.router,
                   prefix=f"{API_PREFIX}/transactions", tags=["Transactions"])
app.include_router(categories.router,
                   prefix=f"{API_PREFIX}/categories", tags=["Categories"])
app.include_router(
    budgets.router, prefix=f"{API_PREFIX}/budgets", tags=["Budgets"])
app.include_router(budget_analytics.router,
                   prefix=f"{API_PREFIX}/budgets", tags=["Budget Analytics"])
app.include_router(
    analytics.router, prefix=f"{API_PREFIX}/analytics", tags=["Analytics"])
app.include_router(goals.router, prefix=f"{API_PREFIX}/goals", tags=["Goals"])
app.include_router(goal_milestones.router,
                   prefix=f"{API_PREFIX}/goals", tags=["Goal Milestones"])
app.include_router(notifications.router,
                   prefix=f"{API_PREFIX}/notifications", tags=["Notifications"])
app.include_router(
    recurring.router, prefix=f"{API_PREFIX}/recurring", tags=["Recurring Transactions"])
app.include_router(
    recurring_analytics.router, prefix=f"{API_PREFIX}/recurring", tags=["Recurring Analytics"])
# app.include_router(vietnam.router, prefix="/api/v1", tags=["Vietnam Features"])  # Temporarily disabled
app.include_router(vnpay_payment.router,
                   prefix=f"{API_PREFIX}", tags=["VNPay Payment"])
# MCP endpoints re-enabled
app.include_router(mcp.router, prefix="/mcp", tags=["MCP Tools"])

# Dev endpoints (only active in development mode)
app.include_router(
    dev_seed.router, prefix=f"{API_PREFIX}/dev", tags=["Development"])

# Admin endpoints (require admin role)
app.include_router(admin_dashboard.router,
                   prefix=f"{API_PREFIX}", tags=["Admin Dashboard"])
app.include_router(rag_proxy.router, prefix=f"{API_PREFIX}", tags=[
                   "Admin RAG Proxy"])

# Internal endpoints for cross-service communication
# These are NOT exposed publicly - only for service-to-service calls
app.include_router(internal.router, prefix="/internal/ai",
                   tags=["Internal API"])


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "budget-service"}


@app.get("/scheduler/status")
async def get_scheduler_status(user_id: str = Depends(get_current_user_id)):
    """Get scheduler status and jobs - requires authentication."""
    try:
        from app.core.scheduler import get_scheduler
        sched = get_scheduler()
        if sched is None:
            return {"status": "not_initialized", "jobs": []}

        jobs = []
        for job in sched.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run": str(job.next_run_time) if job.next_run_time else None,
                "trigger": str(job.trigger)
            })

        return {
            "status": "running" if sched.running else "stopped",
            "jobs": jobs
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}


@app.post("/scheduler/run/{job_id}")
async def run_scheduler_job(job_id: str, user_id: str = Depends(get_current_user_id)):
    """Manually trigger a scheduler job - requires authentication."""
    try:
        from app.core.scheduler import run_job_now
        result = await run_job_now(job_id)
        return {"status": "success", "result": result}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)
