"""
RAG Evaluation API Endpoints.

Provides endpoints for:
1. Running evaluations on uploaded datasets
2. Viewing evaluation runs and results
3. Aggregated metrics and analysis
4. Per-category performance breakdown
"""

import logging
import json
import asyncpg
from typing import List, Dict, Any, Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, UploadFile, File, Query, Depends
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.rag.evaluation import RAGEvaluator
from app.core.rag.engine import get_rag_engine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/fin-ed/eval", tags=["RAG Evaluation"])


# ==================== Request/Response Models ====================

class EvaluationExample(BaseModel):
    """Single evaluation example."""
    query: str = Field(..., description="User query")
    expected_chunk_ids: List[int] = Field(..., description="Ground truth relevant chunk IDs")
    expected_answer: Optional[str] = Field(None, description="Expected answer text")
    category: Optional[str] = Field(None, description="Query category")


class EvaluationRequest(BaseModel):
    """Request to run evaluation."""
    examples: List[EvaluationExample] = Field(..., description="Evaluation examples")
    run_id: Optional[str] = Field(None, description="Custom run ID")


class EvaluationMetrics(BaseModel):
    """Metrics for a single query."""
    query: str
    category: Optional[str]
    ndcg_at_5: float
    ndcg_at_10: float
    mrr_at_10: float
    recall_at_5: float
    recall_at_10: float
    precision_at_5: float
    precision_at_10: float
    retrieved_chunks: int
    expected_chunks: int
    relevant_in_top5: int
    relevant_in_top10: int
    answer_similarity: Optional[float]
    retrieval_time_ms: int
    generation_time_ms: int
    total_time_ms: int


class EvaluationSummary(BaseModel):
    """Aggregated evaluation summary."""
    run_id: str
    num_queries: int
    num_successful: int
    avg_ndcg_at_5: float
    avg_ndcg_at_10: float
    avg_mrr_at_10: float
    avg_recall_at_5: float
    avg_recall_at_10: float
    avg_precision_at_5: float
    avg_precision_at_10: float
    avg_answer_similarity: Optional[float]
    avg_retrieval_time_ms: float
    avg_generation_time_ms: float
    avg_total_time_ms: float
    category_breakdown: Dict[str, Dict[str, Any]]
    created_at: datetime


class EvaluationRun(BaseModel):
    """Evaluation run metadata."""
    run_id: str
    num_queries: int
    created_at: datetime
    avg_ndcg_at_5: Optional[float]
    avg_mrr_at_10: Optional[float]


# ==================== Helper Functions ====================

async def get_db_pool():
    """Get database connection pool."""
    settings = get_settings()
    pool = await asyncpg.create_pool(
        settings.DATABASE_URL,
        min_size=2,
        max_size=10,
        command_timeout=60
    )
    return pool


# ==================== Endpoints ====================

@router.post("/run", response_model=EvaluationSummary)
async def run_evaluation(request: EvaluationRequest) -> EvaluationSummary:
    """
    Run evaluation on provided dataset.
    
    Executes RAG queries and computes metrics (NDCG, MRR, Recall, etc.)
    for each example. Results are stored in database.
    
    **Example Request:**
    ```json
    {
        "examples": [
            {
                "query": "Làm thế nào để lập ngân sách?",
                "expected_chunk_ids": [1, 5, 12],
                "expected_answer": "Để lập ngân sách...",
                "category": "budgeting"
            }
        ],
        "run_id": "eval_2024_01_01"
    }
    ```
    
    Returns aggregated metrics across all queries.
    """
    logger.info(f"Starting evaluation run with {len(request.examples)} examples")
    
    # Get RAG engine
    rag_engine = get_rag_engine()
    
    # Initialize evaluator
    settings = get_settings()
    evaluator = RAGEvaluator(
        rag_engine=rag_engine,
        database_url=settings.DATABASE_URL
    )
    
    try:
        await evaluator.connect()
        
        # Convert request examples to dict format
        dataset = [
            {
                'query': ex.query,
                'expected_chunk_ids': ex.expected_chunk_ids,
                'expected_answer': ex.expected_answer,
                'category': ex.category
            }
            for ex in request.examples
        ]
        
        # Run evaluation
        summary = await evaluator.run_batch_evaluation(
            dataset=dataset,
            run_id=request.run_id
        )
        
        # Convert to response model
        return EvaluationSummary(
            run_id=summary['run_id'],
            num_queries=summary['num_queries'],
            num_successful=summary['num_successful'],
            avg_ndcg_at_5=summary['avg_ndcg@5'],
            avg_ndcg_at_10=summary['avg_ndcg@10'],
            avg_mrr_at_10=summary['avg_mrr@10'],
            avg_recall_at_5=summary['avg_recall@5'],
            avg_recall_at_10=summary['avg_recall@10'],
            avg_precision_at_5=summary['avg_precision@5'],
            avg_precision_at_10=summary['avg_precision@10'],
            avg_answer_similarity=summary.get('avg_answer_similarity'),
            avg_retrieval_time_ms=summary['avg_retrieval_time_ms'],
            avg_generation_time_ms=summary['avg_generation_time_ms'],
            avg_total_time_ms=summary['avg_total_time_ms'],
            category_breakdown=summary['category_breakdown'],
            created_at=datetime.utcnow()
        )
        
    except Exception as e:
        logger.error(f"Evaluation failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Evaluation failed: {str(e)}")
    
    finally:
        await evaluator.close()


@router.post("/run/upload", response_model=EvaluationSummary)
async def run_evaluation_upload(
    file: UploadFile = File(..., description="JSONL file with evaluation examples"),
    run_id: Optional[str] = Query(None, description="Custom run ID")
) -> EvaluationSummary:
    """
    Run evaluation from uploaded JSONL file.
    
    **File Format (JSONL):**
    Each line is a JSON object:
    ```json
    {"query": "...", "expected_chunk_ids": [1,2,3], "category": "budgeting"}
    {"query": "...", "expected_chunk_ids": [4,5], "expected_answer": "..."}
    ```
    """
    logger.info(f"Processing uploaded evaluation file: {file.filename}")
    
    # Read and parse JSONL
    content = await file.read()
    lines = content.decode('utf-8').split('\n')
    
    examples = []
    for line_num, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
        
        try:
            data = json.loads(line)
            examples.append(EvaluationExample(**data))
        except json.JSONDecodeError as e:
            logger.error(f"Line {line_num}: Invalid JSON - {e}")
            raise HTTPException(status_code=400, detail=f"Invalid JSON at line {line_num}")
        except Exception as e:
            logger.error(f"Line {line_num}: Validation error - {e}")
            raise HTTPException(status_code=400, detail=f"Invalid example at line {line_num}: {str(e)}")
    
    if not examples:
        raise HTTPException(status_code=400, detail="No valid examples found in file")
    
    # Run evaluation using existing endpoint
    request = EvaluationRequest(examples=examples, run_id=run_id)
    return await run_evaluation(request)


@router.get("/runs", response_model=List[EvaluationRun])
async def list_evaluation_runs(
    limit: int = Query(50, ge=1, le=200, description="Number of runs to return"),
    offset: int = Query(0, ge=0, description="Pagination offset")
) -> List[EvaluationRun]:
    """
    List all evaluation runs.
    
    Returns metadata for recent evaluation runs, sorted by creation time.
    """
    pool = await get_db_pool()
    
    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT 
                    run_id,
                    COUNT(*) as num_queries,
                    MIN(created_at) as created_at,
                    AVG(ndcg_at_5) as avg_ndcg_at_5,
                    AVG(mrr_at_10) as avg_mrr_at_10
                FROM fin_ed.rag_evaluations
                GROUP BY run_id
                ORDER BY MIN(created_at) DESC
                LIMIT $1 OFFSET $2
            """, limit, offset)
            
            runs = [
                EvaluationRun(
                    run_id=row['run_id'],
                    num_queries=row['num_queries'],
                    created_at=row['created_at'],
                    avg_ndcg_at_5=row['avg_ndcg_at_5'],
                    avg_mrr_at_10=row['avg_mrr_at_10']
                )
                for row in rows
            ]
            
            return runs
    
    finally:
        await pool.close()


@router.get("/runs/{run_id}", response_model=Dict[str, Any])
async def get_evaluation_run(run_id: str) -> Dict[str, Any]:
    """
    Get detailed results for a specific evaluation run.
    
    Returns individual query metrics and aggregated summary.
    """
    pool = await get_db_pool()
    
    try:
        async with pool.acquire() as conn:
            # Get all evaluations for this run
            rows = await conn.fetch("""
                SELECT 
                    query,
                    category,
                    ndcg_at_5,
                    ndcg_at_10,
                    mrr_at_10,
                    recall_at_5,
                    recall_at_10,
                    precision_at_5,
                    precision_at_10,
                    num_retrieved,
                    num_expected,
                    num_relevant_top5,
                    num_relevant_top10,
                    answer_similarity,
                    retrieval_time_ms,
                    generation_time_ms,
                    total_time_ms,
                    created_at
                FROM fin_ed.rag_evaluations
                WHERE run_id = $1
                ORDER BY created_at ASC
            """, run_id)
            
            if not rows:
                raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
            
            # Convert to metrics list
            metrics = []
            for row in rows:
                metrics.append({
                    'query': row['query'],
                    'category': row['category'],
                    'ndcg_at_5': float(row['ndcg_at_5']) if row['ndcg_at_5'] is not None else None,
                    'ndcg_at_10': float(row['ndcg_at_10']) if row['ndcg_at_10'] is not None else None,
                    'mrr_at_10': float(row['mrr_at_10']) if row['mrr_at_10'] is not None else None,
                    'recall_at_5': float(row['recall_at_5']) if row['recall_at_5'] is not None else None,
                    'recall_at_10': float(row['recall_at_10']) if row['recall_at_10'] is not None else None,
                    'precision_at_5': float(row['precision_at_5']) if row['precision_at_5'] is not None else None,
                    'precision_at_10': float(row['precision_at_10']) if row['precision_at_10'] is not None else None,
                    'retrieved_chunks': row['num_retrieved'],
                    'expected_chunks': row['num_expected'],
                    'relevant_in_top5': row['num_relevant_top5'],
                    'relevant_in_top10': row['num_relevant_top10'],
                    'answer_similarity': float(row['answer_similarity']) if row['answer_similarity'] is not None else None,
                    'retrieval_time_ms': row['retrieval_time_ms'],
                    'generation_time_ms': row['generation_time_ms'],
                    'total_time_ms': row['total_time_ms']
                })
            
            # Compute aggregated summary
            def safe_avg(values):
                filtered = [v for v in values if v is not None]
                return sum(filtered) / len(filtered) if filtered else 0.0
            
            summary = {
                'run_id': run_id,
                'num_queries': len(metrics),
                'created_at': rows[0]['created_at'].isoformat(),
                'avg_ndcg_at_5': safe_avg([m['ndcg_at_5'] for m in metrics]),
                'avg_ndcg_at_10': safe_avg([m['ndcg_at_10'] for m in metrics]),
                'avg_mrr_at_10': safe_avg([m['mrr_at_10'] for m in metrics]),
                'avg_recall_at_5': safe_avg([m['recall_at_5'] for m in metrics]),
                'avg_recall_at_10': safe_avg([m['recall_at_10'] for m in metrics]),
                'avg_precision_at_5': safe_avg([m['precision_at_5'] for m in metrics]),
                'avg_precision_at_10': safe_avg([m['precision_at_10'] for m in metrics]),
                'avg_answer_similarity': safe_avg([m['answer_similarity'] for m in metrics]),
                'avg_retrieval_time_ms': safe_avg([m['retrieval_time_ms'] for m in metrics]),
                'avg_generation_time_ms': safe_avg([m['generation_time_ms'] for m in metrics]),
                'avg_total_time_ms': safe_avg([m['total_time_ms'] for m in metrics])
            }
            
            return {
                'summary': summary,
                'metrics': metrics
            }
    
    finally:
        await pool.close()


@router.get("/summary", response_model=Dict[str, Any])
async def get_evaluation_summary(
    run_ids: Optional[List[str]] = Query(None, description="Filter by run IDs"),
    category: Optional[str] = Query(None, description="Filter by category"),
    limit_runs: int = Query(10, ge=1, le=100, description="Number of recent runs to include")
) -> Dict[str, Any]:
    """
    Get aggregated evaluation metrics across multiple runs.
    
    Useful for tracking performance over time and comparing different
    configurations.
    """
    pool = await get_db_pool()
    
    try:
        async with pool.acquire() as conn:
            # Build query
            where_clauses = []
            params = []
            param_idx = 1
            
            if run_ids:
                where_clauses.append(f"run_id = ANY(${param_idx})")
                params.append(run_ids)
                param_idx += 1
            else:
                # Get most recent runs
                recent_runs = await conn.fetch("""
                    SELECT DISTINCT run_id
                    FROM fin_ed.rag_evaluations
                    ORDER BY MIN(created_at) DESC
                    LIMIT $1
                """, limit_runs)
                
                if recent_runs:
                    run_id_list = [r['run_id'] for r in recent_runs]
                    where_clauses.append(f"run_id = ANY(${param_idx})")
                    params.append(run_id_list)
                    param_idx += 1
            
            if category:
                where_clauses.append(f"category = ${param_idx}")
                params.append(category)
                param_idx += 1
            
            where_clause = " AND ".join(where_clauses) if where_clauses else "1=1"
            
            # Aggregate metrics
            row = await conn.fetchrow(f"""
                SELECT 
                    COUNT(*) as total_queries,
                    AVG(ndcg_at_5) as avg_ndcg_at_5,
                    AVG(ndcg_at_10) as avg_ndcg_at_10,
                    AVG(mrr_at_10) as avg_mrr_at_10,
                    AVG(recall_at_5) as avg_recall_at_5,
                    AVG(recall_at_10) as avg_recall_at_10,
                    AVG(precision_at_5) as avg_precision_at_5,
                    AVG(precision_at_10) as avg_precision_at_10,
                    AVG(answer_similarity) as avg_answer_similarity,
                    AVG(retrieval_time_ms) as avg_retrieval_time_ms,
                    AVG(generation_time_ms) as avg_generation_time_ms,
                    AVG(total_time_ms) as avg_total_time_ms
                FROM fin_ed.rag_evaluations
                WHERE {where_clause}
            """, *params)
            
            return {
                'total_queries': row['total_queries'],
                'avg_ndcg_at_5': float(row['avg_ndcg_at_5']) if row['avg_ndcg_at_5'] else 0.0,
                'avg_ndcg_at_10': float(row['avg_ndcg_at_10']) if row['avg_ndcg_at_10'] else 0.0,
                'avg_mrr_at_10': float(row['avg_mrr_at_10']) if row['avg_mrr_at_10'] else 0.0,
                'avg_recall_at_5': float(row['avg_recall_at_5']) if row['avg_recall_at_5'] else 0.0,
                'avg_recall_at_10': float(row['avg_recall_at_10']) if row['avg_recall_at_10'] else 0.0,
                'avg_precision_at_5': float(row['avg_precision_at_5']) if row['avg_precision_at_5'] else 0.0,
                'avg_precision_at_10': float(row['avg_precision_at_10']) if row['avg_precision_at_10'] else 0.0,
                'avg_answer_similarity': float(row['avg_answer_similarity']) if row['avg_answer_similarity'] else None,
                'avg_retrieval_time_ms': float(row['avg_retrieval_time_ms']) if row['avg_retrieval_time_ms'] else 0.0,
                'avg_generation_time_ms': float(row['avg_generation_time_ms']) if row['avg_generation_time_ms'] else 0.0,
                'avg_total_time_ms': float(row['avg_total_time_ms']) if row['avg_total_time_ms'] else 0.0
            }
    
    finally:
        await pool.close()


@router.get("/categories", response_model=Dict[str, Dict[str, Any]])
async def get_category_performance(
    run_id: Optional[str] = Query(None, description="Filter by specific run")
) -> Dict[str, Dict[str, Any]]:
    """
    Get per-category performance breakdown.
    
    Shows how well the RAG system performs on different types of queries
    (budgeting, investing, loans, etc.)
    """
    pool = await get_db_pool()
    
    try:
        async with pool.acquire() as conn:
            where_clause = "WHERE run_id = $1" if run_id else ""
            params = [run_id] if run_id else []
            
            rows = await conn.fetch(f"""
                SELECT 
                    COALESCE(category, 'unknown') as category,
                    COUNT(*) as num_queries,
                    AVG(ndcg_at_5) as avg_ndcg_at_5,
                    AVG(ndcg_at_10) as avg_ndcg_at_10,
                    AVG(mrr_at_10) as avg_mrr_at_10,
                    AVG(recall_at_5) as avg_recall_at_5,
                    AVG(recall_at_10) as avg_recall_at_10,
                    AVG(precision_at_5) as avg_precision_at_5,
                    AVG(precision_at_10) as avg_precision_at_10,
                    AVG(answer_similarity) as avg_answer_similarity
                FROM fin_ed.rag_evaluations
                {where_clause}
                GROUP BY category
                ORDER BY num_queries DESC
            """, *params)
            
            result = {}
            for row in rows:
                result[row['category']] = {
                    'num_queries': row['num_queries'],
                    'avg_ndcg_at_5': float(row['avg_ndcg_at_5']) if row['avg_ndcg_at_5'] else 0.0,
                    'avg_ndcg_at_10': float(row['avg_ndcg_at_10']) if row['avg_ndcg_at_10'] else 0.0,
                    'avg_mrr_at_10': float(row['avg_mrr_at_10']) if row['avg_mrr_at_10'] else 0.0,
                    'avg_recall_at_5': float(row['avg_recall_at_5']) if row['avg_recall_at_5'] else 0.0,
                    'avg_recall_at_10': float(row['avg_recall_at_10']) if row['avg_recall_at_10'] else 0.0,
                    'avg_precision_at_5': float(row['avg_precision_at_5']) if row['avg_precision_at_5'] else 0.0,
                    'avg_precision_at_10': float(row['avg_precision_at_10']) if row['avg_precision_at_10'] else 0.0,
                    'avg_answer_similarity': float(row['avg_answer_similarity']) if row['avg_answer_similarity'] else None
                }
            
            return result
    
    finally:
        await pool.close()
