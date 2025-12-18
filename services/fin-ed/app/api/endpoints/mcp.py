from fastapi import APIRouter, Depends, HTTPException, Header
from typing import Dict, Any, Optional
from pydantic import BaseModel
import logging

# Temporarily disable due to missing onnxruntime dependency
# from app.core.rag_engine_production import ProductionRAGEngine, production_rag_engine
ProductionRAGEngine = None
production_rag_engine = None
from app.schemas.education import EducationQuery

logger = logging.getLogger(__name__)

router = APIRouter()


class MCPToolRequest(BaseModel):
    tool: str
    args: Dict[str, Any]
    trace_id: str
    user_id: str


# MCP Tool Definitions
MCP_TOOLS = [
    {
        "name": "rag.ask",
        "description": "Ask a financial education question using RAG system",
        "parameters": {
            "question": "str - Required",
            "user_id": "UUID - Required",
            "top_k": "int - Optional (default 5)"
        }
    },
    {
        "name": "rag.search",
        "description": "Search financial knowledge base",
        "parameters": {
            "query": "str - Required",
            "category": "str - Optional",
            "limit": "int - Optional (default 10)"
        }
    },
    {
        "name": "content.get_by_topic",
        "description": "Get educational content by topic",
        "parameters": {
            "topic": "str - Required",
            "difficulty_level": "str - Optional (beginner/intermediate/advanced)"
        }
    }
]


# Global RAG engine instance (will be injected)
_rag_engine: Optional[ProductionRAGEngine] = None


def set_rag_engine(engine: ProductionRAGEngine):
    global _rag_engine
    _rag_engine = engine


@router.get("/tools")
async def get_mcp_tools():
    """Return available MCP tools"""
    return MCP_TOOLS


@router.post("/call")
async def call_mcp_tool(
    request: MCPToolRequest,
    x_trace_id: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None)
):
    """Execute MCP tool call"""
    
    logger.info(f"[{request.trace_id}] MCP call: {request.tool}")
    
    try:
        if request.tool == "rag.ask":
            return await _rag_ask(request.args)
        
        elif request.tool == "rag.search":
            return await _rag_search(request.args)
        
        elif request.tool == "content.get_by_topic":
            return await _get_content_by_topic(request.args)
        
        else:
            raise HTTPException(status_code=404, detail=f"Tool not found: {request.tool}")
    
    except Exception as e:
        logger.error(f"Error executing tool {request.tool}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def _rag_ask(args: Dict[str, Any]) -> Dict[str, Any]:
    """Ask question using Production RAG"""
    try:
        question = args["question"]
        
        if not production_rag_engine.is_initialized:
            return {
                "answer": "Xin lỗi, hệ thống RAG chưa được khởi tạo.",
                "citations": [],
                "confidence": 0.0
            }
        
        # Create query and get response from production RAG
        query = EducationQuery(question=question)
        response = await production_rag_engine.query(query)

        return {
            "answer": response.answer,
            "citations": [
                {
                    "title": citation.title,
                    "content": citation.content[:200] + "..." if len(citation.content) > 200 else citation.content,
                    "score": round(citation.score, 2)
                } for citation in response.citations
            ],
            "confidence": round(response.confidence_score, 2)
        }

    except Exception as e:
        logger.error(f"Error in RAG ask: {e}", exc_info=True)
        return {
            "answer": "Xin lỗi, đã xảy ra lỗi khi xử lý câu hỏi của bạn. Vui lòng thử lại sau.",
            "citations": [],
            "confidence": 0.1
        }


async def _rag_search(args: Dict[str, Any]) -> Dict[str, Any]:
    """Search knowledge base"""
    query = args["query"]
    category = args.get("category")
    limit = args.get("limit", 10)
    
    # Mock search results
    return {
        "results": [
            {
                "title": "Cơ bản về Quản lý Tài chính",
                "category": "budgeting",
                "excerpt": "Quản lý tài chính cá nhân là kỹ năng quan trọng...",
                "relevance_score": 0.85
            }
        ],
        "total": 1
    }


async def _get_content_by_topic(args: Dict[str, Any]) -> Dict[str, Any]:
    """Get content by topic"""
    topic = args["topic"]
    difficulty = args.get("difficulty_level", "beginner")
    
    # Mock content
    return {
        "topic": topic,
        "difficulty": difficulty,
        "content": [
            {
                "title": f"Giới thiệu về {topic}",
                "summary": f"Nội dung giáo dục về {topic}",
                "reading_time": 5
            }
        ]
    }
