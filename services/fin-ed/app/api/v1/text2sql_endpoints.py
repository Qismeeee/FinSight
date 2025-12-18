"""
Text2SQL API endpoints for natural language to SQL conversion.
Exposes Text2SQL engine via HTTP for orchestrator service.
"""

import logging
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.core.text2sql.text2sql_engine import text2sql_engine, Text2SQLResult

logger = logging.getLogger(__name__)

router = APIRouter()


class Text2SQLRequest(BaseModel):
    question: str = Field(..., description="Natural language financial question")
    user_id: str = Field(..., description="User ID for filtering")
    use_llm: bool = Field(False, description="Use LLM for complex queries (fallback)")
    language: str = Field("vi", description="Question language (vi/en)")


class Text2SQLResponse(BaseModel):
    success: bool
    sql: Optional[str] = None
    params: Dict[str, Any]
    query_type: str
    explanation: str
    error: Optional[str] = None
    source: str = Field(..., description="Source: template, llm, or error")


@router.post("/text2sql", response_model=Text2SQLResponse)
async def convert_text_to_sql(request: Text2SQLRequest):
    """
    Convert natural language financial question to SQL query.
    
    Flow:
    1. Try template-based generation (fast, safe)
    2. If fails and use_llm=True, try LLM generation
    3. Return validated SQL with parameters
    """
    try:
        # Ensure engine is initialized
        if not text2sql_engine._initialized:
            text2sql_engine.initialize()
        
        # Generate SQL
        result: Text2SQLResult = await text2sql_engine.generate_sql(
            question=request.question,
            user_id=request.user_id,
            use_llm=request.use_llm
        )
        
        # Determine source
        source = "template"
        if result.query_type.value == "unknown" and result.success:
            source = "llm"
        elif not result.success:
            source = "error"
        
        return Text2SQLResponse(
            success=result.success,
            sql=result.sql,
            params=result.params,
            query_type=result.query_type.value,
            explanation=result.explanation,
            error=result.error,
            source=source
        )
        
    except Exception as e:
        logger.error(f"Text2SQL conversion error: {e}", exc_info=True)
        return Text2SQLResponse(
            success=False,
            sql=None,
            params={"user_id": request.user_id},
            query_type="unknown",
            explanation="Lỗi khi chuyển đổi câu hỏi sang SQL",
            error=str(e),
            source="error"
        )


@router.get("/text2sql/health")
async def text2sql_health():
    """Health check for Text2SQL service"""
    return {
        "status": "healthy",
        "initialized": text2sql_engine._initialized,
        "engine": "Text2SQLEngine"
    }

