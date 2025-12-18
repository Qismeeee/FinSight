from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
import os
import uvicorn
from contextlib import asynccontextmanager

from app.api.endpoints import nl2sql, reports, templates
from app.core.database import engine
from app.models.report import Base
from app.models.query_cache import QueryCache
from app.models.report_template import ReportTemplate as ReportTemplateModel
from app.services.nl_processor import NLProcessor
from app.services.sql_executor import SQLExecutor


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup - Create database tables
    Base.metadata.create_all(bind=engine)
    
    # Initialize services
    try:
        app.state.nl_processor = NLProcessor()
        app.state.sql_executor = SQLExecutor()
        print("Report service initialized successfully")
    except Exception as e:
        print(f"Warning: Could not initialize report services: {e}")
    
    yield
    # Shutdown
    pass


app = FastAPI(
    title="FinSight Report Service",
    description="Natural language to SQL analytics and report generation service",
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

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# Include routers - templates must come before reports due to catch-all route conflict
app.include_router(nl2sql.router, prefix="/reports", tags=["Natural Language Analytics"])
app.include_router(templates.router, prefix="/reports", tags=["Templates"])
app.include_router(reports.router, prefix="/reports", tags=["Report Management"])


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "report-service"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8008)