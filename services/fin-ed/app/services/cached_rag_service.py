"""
Production-grade Cached RAG Service for Financial Education.

Integrates Redis caching at all layers:
- Embedding cache (7 days TTL)
- Retrieval cache (30 min TTL)
- LLM answer cache (2 hours TTL)

Uses cache-aside pattern with graceful fallback on failures.
"""

import logging
import time
from typing import Dict, List, Optional
from datetime import datetime
import uuid

from app.core.retrieval.cached_hybrid_retriever import CachedHybridRetriever
from app.core.llm.cached_client import CachedLLMClient
from app.core.llm.prompts import build_rag_prompt, build_no_context_response
from app.core.cache.layers import get_llm_cache
from app.schemas.education import EducationQuery, EducationResponse, Citation
from app.core.config import settings

logger = logging.getLogger(__name__)


class CachedRAGService:
    """
    Production RAG service with Redis caching at all layers.
    
    Pipeline:
    1. Query analysis and complexity detection
    2. Check LLM answer cache (fastest path)
    3. Hybrid retrieval (with retrieval cache)
    4. Context construction with source tracking
    5. LLM answer generation (with LLM cache)
    6. Citation extraction and relevance scoring
    
    Cache Strategy:
    - Embedding cache: Handled by CachedEmbedder in retriever
    - Retrieval cache: Handled by CachedHybridRetriever
    - LLM answer cache: Handled at this level for full response caching
    """
    
    def __init__(
        self,
        retriever: CachedHybridRetriever,
        llm_client: CachedLLMClient,
        top_k: int = 8,
        max_context_chars: int = 6000
    ):
        """
        Initialize cached RAG service.
        
        Args:
            retriever: CachedHybridRetriever instance
            llm_client: CachedLLMClient instance
            top_k: Number of chunks to retrieve
            max_context_chars: Maximum context length for LLM
        """
        self.retriever = retriever
        self.llm_client = llm_client
        self.top_k = top_k
        self.max_context_chars = max_context_chars
        
        logger.info(
            f"CachedRAGService initialized: top_k={top_k}, "
            f"max_context_chars={max_context_chars}, "
            f"embedding_cache={settings.ENABLE_EMBEDDING_CACHE}, "
            f"query_cache={settings.ENABLE_QUERY_CACHE}"
        )
    
    async def query(
        self,
        query: EducationQuery,
        stream: bool = False,
        skip_cache: bool = False
    ) -> EducationResponse:
        """
        Process a query through the cached RAG pipeline.
        
        Args:
            query: User's education query
            stream: Whether to stream the response
            skip_cache: Force bypass all caches (for testing)
            
        Returns:
            EducationResponse with answer, citations, and metadata
        """
        start_time = time.time()
        request_id = str(uuid.uuid4())
        
        logger.info(
            f"[{request_id}] Cached RAG query started: '{query.question[:100]}...'"
        )
        
        try:
            # Step 1: Analyze query complexity
            complexity = self._detect_complexity(query.question)
            logger.info(f"[{request_id}] Query complexity: {complexity}")
            
            # Step 2: Hybrid retrieval (with cache)
            retrieval_start = time.time()
            results = await self.retriever.retrieve(
                query=query.question,
                top_k=self.top_k,
                skip_cache=skip_cache
            )
            retrieval_time = time.time() - retrieval_start
            
            logger.info(
                f"[{request_id}] Retrieved {len(results)} chunks "
                f"in {retrieval_time*1000:.0f}ms"
            )
            
            # Step 3: Check if we have results
            if not results:
                logger.warning(f"[{request_id}] No results found")
                return self._build_no_context_response(query, start_time)
            
            # Step 4: Build context and calculate confidence
            context, citations, confidence = self._build_context_and_citations(
                results, request_id
            )
            
            # Extract chunk IDs for LLM cache key
            chunk_ids = [str(r.get("id", i)) for i, r in enumerate(results)]
            
            logger.info(
                f"[{request_id}] Context built: {len(context)} chars, "
                f"confidence={confidence:.3f}"
            )
            
            # Step 5: Generate answer with LLM (with cache)
            generation_start = time.time()
            answer = await self._generate_answer(
                question=query.question,
                context=context,
                confidence=confidence,
                complexity=complexity,
                chunk_ids=chunk_ids,
                skip_cache=skip_cache,
                request_id=request_id
            )
            generation_time = time.time() - generation_start
            
            logger.info(
                f"[{request_id}] Answer generated in {generation_time*1000:.0f}ms"
            )
            
            # Step 6: Generate related topics
            related_topics = self._generate_related_topics(query.question, results)
            
            # Step 7: Build response
            total_time = time.time() - start_time
            response = EducationResponse(
                answer=answer,
                citations=citations,
                confidence_score=round(confidence, 3),
                related_topics=related_topics,
                session_id=query.session_id or str(uuid.uuid4()),
                response_time_ms=int(total_time * 1000),
                model_used=self.llm_client.model_used if hasattr(self.llm_client, 'model_used') else "gpt-4o-mini",
                retrieval_stats={
                    "chunks_retrieved": len(results),
                    "retrieval_time_ms": int(retrieval_time * 1000),
                    "generation_time_ms": int(generation_time * 1000),
                    "complexity": complexity,
                    "top_rerank_score": max(r.get("rerank_score", 0) for r in results) if results else 0,
                    "cache_enabled": settings.ENABLE_QUERY_CACHE
                }
            )
            
            logger.info(
                f"[{request_id}] Cached RAG query completed in {total_time*1000:.0f}ms "
                f"(retrieval={retrieval_time*1000:.0f}ms, "
                f"generation={generation_time*1000:.0f}ms)"
            )
            
            return response
            
        except Exception as e:
            logger.error(f"[{request_id}] Cached RAG query failed: {e}", exc_info=True)
            raise
    
    def _detect_complexity(self, question: str) -> str:
        """Detect query complexity based on keywords and structure."""
        question_lower = question.lower()
        
        high_complexity_indicators = [
            "so sánh", "khác nhau", "ưu nhược điểm", "phân tích",
            "đánh giá", "lựa chọn nào tốt hơn", "khi nào nên", "chiến lược",
            "compare", "analyze", "evaluate", "versus", "vs",
            "better", "best", "should i", "how to choose"
        ]
        
        multi_part_indicators = [" và ", " hoặc ", " hay ", "?", " cũng như "]
        
        if any(ind in question_lower for ind in high_complexity_indicators):
            return "high"
        
        if sum(1 for ind in multi_part_indicators if ind in question_lower) >= 2:
            return "high"
        
        if len(question) > 150:
            return "high"
        
        return "normal"
    
    def _build_context_and_citations(
        self,
        results: List[Dict],
        request_id: str
    ) -> tuple[str, List[Citation], float]:
        """Build LLM context and extract citations from retrieval results."""
        context_parts = []
        citations = []
        total_chars = 0
        rerank_scores = []
        
        for idx, result in enumerate(results):
            if total_chars >= self.max_context_chars:
                logger.info(f"[{request_id}] Context limit reached at {idx} chunks")
                break
            
            chunk_text = result.get("text", "")
            metadata = result.get("metadata") or {}
            if isinstance(metadata, str):
                try:
                    import json
                    metadata = json.loads(metadata)
                except:
                    metadata = {}
            rerank_score = result.get("rerank_score", 0.0)
            
            rerank_scores.append(rerank_score)
            
            doc_title = result.get("title") or metadata.get("title", "Unknown Document")
            page_num = result.get("page_number") or metadata.get("page_number")
            
            source_label = f"[{idx+1}] {doc_title}"
            if page_num:
                source_label += f", trang {page_num}"
            
            context_part = f"{source_label}:\n{chunk_text}\n"
            
            if total_chars + len(context_part) > self.max_context_chars:
                remaining = self.max_context_chars - total_chars
                if remaining > 200:
                    context_part = context_part[:remaining] + "...\n"
                else:
                    break
            
            context_parts.append(context_part)
            total_chars += len(context_part)
            
            citation = Citation(
                id=str(idx + 1),
                title=doc_title,
                content=chunk_text[:500] + "..." if len(chunk_text) > 500 else chunk_text,
                page=page_num,
                score=round(rerank_score, 3),
                author="Tài liệu giáo dục tài chính",
                source=result.get("external_id") or metadata.get("file_name", doc_title)
            )
            citations.append(citation)
        
        context = "\n".join(context_parts)
        confidence = self._calculate_confidence(rerank_scores)
        
        return context, citations, confidence
    
    def _calculate_confidence(self, rerank_scores: List[float]) -> float:
        """Calculate overall confidence score from rerank scores."""
        if not rerank_scores:
            return 0.1
        
        avg_score = sum(rerank_scores) / len(rerank_scores)
        max_score = max(rerank_scores)
        
        confidence = (avg_score * 0.4) + (max_score * 0.6)
        confidence = min(0.95, max(0.1, confidence))
        
        return confidence
    
    async def _generate_answer(
        self,
        question: str,
        context: str,
        confidence: float,
        complexity: str,
        chunk_ids: List[str],
        skip_cache: bool,
        request_id: str
    ) -> str:
        """Generate answer using cached LLM client."""
        if not context.strip():
            return build_no_context_response()
        
        system_prompt, user_prompt = build_rag_prompt(
            question=question,
            context=context,
            confidence=confidence,
            complexity=complexity
        )
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        # Generate with caching
        llm_response = await self.llm_client.generate(
            messages=messages,
            stream=False,
            confidence=confidence,
            complexity=complexity,
            question=question,
            chunk_ids=chunk_ids,
            skip_cache=skip_cache
        )
        
        if not llm_response.success:
            logger.error(
                f"[{request_id}] LLM generation failed: {llm_response.error}"
            )
            return build_no_context_response()
        
        logger.info(
            f"[{request_id}] LLM response: model={llm_response.model_used}, "
            f"tokens={llm_response.tokens_used}, "
            f"latency={llm_response.latency_ms:.0f}ms"
        )
        
        return llm_response.answer
    
    def _generate_related_topics(
        self,
        question: str,
        results: List[Dict]
    ) -> List[str]:
        """Generate related topics from question and retrieval results."""
        topics_map = {
            "tiết kiệm": ["đầu tư", "ngân sách", "quỹ khẩn cấp"],
            "đầu tư": ["chứng khoán", "quỹ đầu tư", "đa dạng hóa danh mục"],
            "nghỉ hưu": ["bảo hiểm hưu trí", "quỹ hưu trí", "kế hoạch tài chính dài hạn"],
            "vay": ["lãi suất", "tín dụng", "kế hoạch trả nợ"],
            "ngân sách": ["chi tiêu", "tiết kiệm", "theo dõi tài chính"],
            "thuế": ["khấu trừ thuế", "kế hoạch thuế", "tài khoản ưu đãi thuế"],
            "bảo hiểm": ["bảo hiểm nhân thọ", "bảo hiểm y tế", "quản lý rủi ro"],
            "tín dụng": ["điểm tín dụng", "thẻ tín dụng", "vay tín chấp"],
            "saving": ["investment", "budget", "emergency fund"],
            "invest": ["stocks", "mutual funds", "portfolio diversification"],
            "retire": ["pension", "retirement fund", "long-term planning"],
            "loan": ["interest rate", "credit", "debt repayment"],
            "budget": ["spending", "saving", "expense tracking"],
            "tax": ["tax deduction", "tax planning", "tax-advantaged accounts"],
            "insurance": ["life insurance", "health insurance", "risk management"],
            "credit": ["credit score", "credit card", "personal loan"]
        }
        
        question_lower = question.lower()
        related = []
        
        for keyword, topics in topics_map.items():
            if keyword in question_lower:
                related.extend(topics[:2])
        
        if len(related) < 3 and results:
            for result in results[:3]:
                metadata = result.get("metadata") or {}
                if isinstance(metadata, str):
                    try:
                        import json
                        metadata = json.loads(metadata)
                    except:
                        metadata = {}
                topics = metadata.get("topics", []) if isinstance(metadata, dict) else []
                if topics:
                    related.extend(topics[:1])
        
        related = list(dict.fromkeys(related))[:4]
        
        return related
    
    def _build_no_context_response(
        self,
        query: EducationQuery,
        start_time: float
    ) -> EducationResponse:
        """Build response when no context is found."""
        total_time = time.time() - start_time
        
        return EducationResponse(
            answer=build_no_context_response(),
            citations=[],
            confidence_score=0.0,
            related_topics=[
                "tiết kiệm tiền",
                "đầu tư cơ bản",
                "lập ngân sách",
                "quản lý nợ"
            ],
            session_id=query.session_id or str(uuid.uuid4()),
            response_time_ms=int(total_time * 1000),
            model_used="none",
            retrieval_stats={
                "chunks_retrieved": 0,
                "retrieval_time_ms": 0,
                "generation_time_ms": 0,
                "complexity": "normal",
                "top_rerank_score": 0,
                "cache_enabled": settings.ENABLE_QUERY_CACHE
            }
        )
