from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from prometheus_fastapi_instrumentator import Instrumentator
import uvicorn
from contextlib import asynccontextmanager
import os
import time
import logging

from app.api.endpoints import auth, subscriptions
from app.core.database import engine
from app.models.user import Base
from app.models.security_log import SecurityLog  # Import to register model
from app.models.user_session import UserSession  # Import to register model

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


security = HTTPBearer()


async def wait_for_database():
    """Wait for database to be ready with retry logic"""
    max_retries = 30
    retry_delay = 2
    
    for attempt in range(max_retries):
        try:
            # Test database connection with proper execution
            with engine.connect() as conn:
                from sqlalchemy import text
                result = conn.execute(text("SELECT 1"))
                result.fetchone()  # Actually execute the query
            logger.info("Database connection successful")
            return True
        except Exception as e:
            logger.warning(f"Database connection attempt {attempt + 1}/{max_retries} failed: {str(e)}")
            if attempt < max_retries - 1:
                logger.info(f"Retrying in {retry_delay} seconds...")
                time.sleep(retry_delay)
                retry_delay = min(retry_delay * 1.5, 10)  # Exponential backoff, max 10s
            else:
                logger.error("Failed to connect to database after all retries")
                return False

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup - Wait for database and create tables
    logger.info("Starting up auth service...")
    
    if not await wait_for_database():
        logger.error("Could not connect to database. Exiting.")
        raise Exception("Database connection failed")
    
    # Note: Database tables are created by init scripts (01_auth_schema.sql)
    # Base.metadata.create_all is disabled to prevent schema drift
    logger.info("Database tables managed by init scripts")
    
    yield
    # Shutdown
    logger.info("Shutting down auth service...")


app = FastAPI(
    title="FinSight Auth Service",
    description="Authentication and authorization service for FinSight personal finance assistant",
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
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)

# Add CORS middleware for web testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:3001,http://localhost:5173").split(","),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# Mount static files for avatar images BEFORE routers
os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Include routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(subscriptions.router, prefix="/api/v1/subscriptions", tags=["Subscriptions"])


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "auth-service"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)