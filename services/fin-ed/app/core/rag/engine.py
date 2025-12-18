"""
Production RAG Engine - Main orchestration layer for retrieval and generation.

This module integrates:
1. HybridRetriever - Retrieves relevant documents using vector + FTS + reranking
2. LLM Client - Generates answers using OpenAI API
3. Context building, citation extraction, and streaming support
"""

import logging
import time
import re
import uuid
from typing import List, Dict, Optional, AsyncGenerator, Any
from datetime import datetime

# Temporarily disable due to missing onnxruntime dependency
# from app.core.retrieval.hybrid_retriever import HybridRetriever
HybridRetriever = None
# from app.core.retrieval.pgvector_store import PgVectorStore
PgVectorStore = None
# from app.core.embeddings.gemma_onnx_embedder import GemmaONNXEmbedder
GemmaONNXEmbedder = None
# from app.core.reranker.cross_encoder_onnx import CrossEncoderONNXReranker
CrossEncoderONNXReranker = None
from app.core.config import Settings, get_settings
from app.schemas.education import EducationQuery, EducationResponse, Citation
from app.core.tasks.ingestion import ingest_pdfs

logger = logging.getLogger(__name__)


class LLMClient:
    """OpenAI LLM client for answer generation."""
    
    def __init__(self, config: Settings):
        """Initialize LLM client with configuration.
        
        Args:
            config: Application settings with API keys and model names
        """
        self.config = config
        self.client = None
        self._initialized = False
        
    async def initialize(self):
        """Initialize OpenAI client."""
        if self._initialized:
            return
            
        try:
            # Import OpenAI here to avoid import errors if not installed
            from openai import AsyncOpenAI
            
            if not self.config.OPENAI_API_KEY:
                logger.warning("OPENAI_API_KEY not set - LLM features will be limited")
                return
                
            self.client = AsyncOpenAI(
                api_key=self.config.OPENAI_API_KEY,
                base_url=self.config.OPENAI_BASE_URL
            )
            self._initialized = True
            logger.info(f"LLM client initialized with model: {self.config.PRIMARY_MODEL}")
            
        except ImportError:
            logger.error("OpenAI library not installed. Run: pip install openai")
        except Exception as e:
            logger.error(f"Failed to initialize LLM client: {e}")
    
    def _build_messages(
        self,
        query: str,
        context: str,
        complexity: str = "normal"
    ) -> List[Dict[str, str]]:
        """Build chat messages for LLM.
        
        Args:
            query: User's question
            context: Retrieved context from documents
            complexity: Query complexity level (simple/normal/advanced)
            
        Returns:
            List of chat messages
        """
        # Adjust system prompt based on complexity
        if complexity == "simple":
            system_prompt = """Bạn là trợ lý giáo dục tài chính tiếng Việt. Trả lời câu hỏi dựa trên ngữ cảnh được cung cấp.

Hướng dẫn:
- Sử dụng ngôn ngữ đơn giản, dễ hiểu
- Giải thích thuật ngữ tài chính phức tạp
- Đưa ra ví dụ thực tế khi có thể
- Giữ câu trả lời ngắn gọn (dưới 200 từ)
- Chỉ sử dụng thông tin từ ngữ cảnh
- Nếu không đủ thông tin, hãy nói rõ"""

        elif complexity == "advanced":
            system_prompt = """Bạn là chuyên gia tài chính tiếng Việt. Trả lời câu hỏi với phân tích chuyên sâu.

Hướng dẫn:
- Cung cấp phân tích chi tiết và chuyên sâu
- Sử dụng thuật ngữ tài chính chuyên ngành khi phù hợp
- Đưa ra nhiều góc nhìn và lưu ý quan trọng
- Tập trung vào dữ liệu và số liệu từ ngữ cảnh
- Giữ tính khách quan và chính xác
- Nếu không đủ thông tin, hãy nói rõ"""

        else:  # normal
            system_prompt = """Bạn là trợ lý giáo dục tài chính tiếng Việt. Trả lời câu hỏi dựa trên ngữ cảnh được cung cấp.

Hướng dẫn:
- Sử dụng ngôn ngữ rõ ràng, dễ hiểu
- Giải thích thuật ngữ tài chính khi cần thiết
- Cung cấp thông tin chính xác và hữu ích
- Giữ câu trả lời trong khoảng 250-300 từ
- Chỉ sử dụng thông tin từ ngữ cảnh
- Nếu không đủ thông tin, hãy thừa nhận hạn chế"""
        
        user_message = f"""Ngữ cảnh:
{context}

Câu hỏi: {query}

Vui lòng trả lời dựa trên ngữ cảnh trên."""
        
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ]
    
    async def generate(
        self,
        query: str,
        context: str,
        confidence: float = 0.5,
        complexity: str = "normal"
    ) -> str:
        """Generate answer using LLM.
        
        Args:
            query: User's question
            context: Retrieved context
            confidence: Retrieval confidence score
            complexity: Query complexity level
            
        Returns:
            Generated answer text
        """
        if not self._initialized or not self.client:
            return self._fallback_response(query, context, confidence)
        
        try:
            # Select model based on confidence and complexity
            model = self._select_model(confidence, complexity)
            
            # Build messages
            messages = self._build_messages(query, context, complexity)
            
            # Call OpenAI API
            response = await self.client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=self.config.LLM_TEMPERATURE,
                max_tokens=self.config.LLM_MAX_TOKENS,
                timeout=self.config.LLM_TIMEOUT
            )
            
            answer = response.choices[0].message.content.strip()
            logger.info(f"Generated answer using {model} (confidence={confidence:.2f})")
            
            return answer
            
        except Exception as e:
            logger.error(f"LLM generation failed: {e}", exc_info=True)
            return self._fallback_response(query, context, confidence)
    
    async def stream_generate(
        self,
        query: str,
        context: str,
        confidence: float = 0.5,
        complexity: str = "normal"
    ) -> AsyncGenerator[str, None]:
        """Generate answer with streaming.
        
        Args:
            query: User's question
            context: Retrieved context
            confidence: Retrieval confidence score
            complexity: Query complexity level
            
        Yields:
            Answer chunks as they are generated
        """
        if not self._initialized or not self.client:
            # Fallback to non-streaming
            answer = self._fallback_response(query, context, confidence)
            yield answer
            return
        
        try:
            # Select model and build messages
            model = self._select_model(confidence, complexity)
            messages = self._build_messages(query, context, complexity)
            
            # Stream from OpenAI
            stream = await self.client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=self.config.LLM_TEMPERATURE,
                max_tokens=self.config.LLM_MAX_TOKENS,
                timeout=self.config.LLM_TIMEOUT,
                stream=True
            )
            
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            logger.error(f"LLM streaming failed: {e}", exc_info=True)
            yield self._fallback_response(query, context, confidence)
    
    def _select_model(self, confidence: float, complexity: str) -> str:
        """Select appropriate model based on confidence and complexity.
        
        Args:
            confidence: Retrieval confidence score
            complexity: Query complexity level
            
        Returns:
            Model name to use
        """
        # Use better model for low confidence or advanced queries
        if complexity == "advanced" or confidence < 0.3:
            return self.config.SECONDARY_MODEL
        elif confidence < 0.5:
            return self.config.PRIMARY_MODEL
        else:
            return self.config.PRIMARY_MODEL
    
    def _fallback_response(
        self,
        query: str,
        context: str,
        confidence: float
    ) -> str:
        """Generate fallback response when LLM is unavailable.
        
        Args:
            query: User's question
            context: Retrieved context
            confidence: Retrieval confidence score
            
        Returns:
            Fallback answer
        """
        if not context or confidence < 0.2:
            return (
                "Xin lỗi, tôi không tìm thấy đủ thông tin để trả lời câu hỏi này. "
                "Vui lòng thử diễn đạt lại câu hỏi hoặc tham khảo ý kiến chuyên gia tài chính."
            )
        
        # Extract first 500 chars of context as simple answer
        summary = context[:500].strip()
        if len(context) > 500:
            summary += "..."
        
        return (
            f"Dựa trên thông tin có sẵn:\n\n{summary}\n\n"
            f"Lưu ý: Đây là thông tin tham khảo. Vui lòng tham khảo ý kiến chuyên gia "
            f"tài chính để được tư vấn phù hợp với tình hình cụ thể của bạn."
        )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get LLM client statistics.
        
        Returns:
            Dict with client stats
        """
        return {
            "initialized": self._initialized,
            "primary_model": self.config.PRIMARY_MODEL,
            "secondary_model": self.config.SECONDARY_MODEL,
            "has_api_key": bool(self.config.OPENAI_API_KEY)
        }


class RAGEngine:
    """Production RAG Engine - Main orchestration layer."""
    
    def __init__(self, config: Optional[Settings] = None):
        """Initialize RAG engine.
        
        Args:
            config: Optional settings (loads from env if not provided)
        """
        self.config = config or get_settings()
        self.is_initialized = False
        
        # Components (initialized lazily)
        self.vector_store: Optional[PgVectorStore] = None
        self.embedder: Optional[GemmaONNXEmbedder] = None
        self.reranker: Optional[CrossEncoderONNXReranker] = None
        self.hybrid_retriever: Optional[HybridRetriever] = None
        self.llm_client: Optional[LLMClient] = None
        
        # Stats
        self._query_count = 0
        self._total_retrieval_time = 0.0
        self._total_generation_time = 0.0
        
        logger.info("RAGEngine instance created")
    
    async def initialize(self):
        """Initialize all components.
        
        This performs:
        1. Database connection warmup
        2. ONNX model loading (lazy)
        3. Configuration validation
        4. LLM client initialization
        """
        if self.is_initialized:
            logger.info("RAGEngine already initialized")
            return
        
        try:
            logger.info("Initializing RAG engine...")
            start_time = time.time()
            
            # 1. Initialize vector store
            logger.info("Step 1/5: Initializing vector store...")
            self.vector_store = PgVectorStore(database_url=self.config.DATABASE_URL)
            
            # Test database connection
            try:
                await self.vector_store.get_document_count()
                logger.info("  ✓ Database connection verified")
            except Exception as e:
                logger.warning(f"  ⚠ Database connection test failed: {e}")
            
            # 2. Initialize embedder (lazy loading)
            logger.info("Step 2/5: Initializing embedder...")
            self.embedder = GemmaONNXEmbedder()
            logger.info("  ✓ Embedder initialized (models will load on first use)")
            
            # 3. Initialize reranker (lazy loading)
            logger.info("Step 3/5: Initializing reranker...")
            self.reranker = CrossEncoderONNXReranker()
            logger.info("  ✓ Reranker initialized (models will load on first use)")
            
            # 4. Initialize hybrid retriever
            logger.info("Step 4/5: Initializing hybrid retriever...")
            self.hybrid_retriever = HybridRetriever(
                vector_store=self.vector_store,
                embedder=self.embedder,
                reranker=self.reranker,
                config=self.config
            )
            logger.info("  ✓ Hybrid retriever initialized")
            
            # 5. Initialize LLM client
            logger.info("Step 5/5: Initializing LLM client...")
            self.llm_client = LLMClient(self.config)
            await self.llm_client.initialize()
            logger.info("  ✓ LLM client initialized")
            
            self.is_initialized = True
            duration = time.time() - start_time
            
            logger.info(f"✅ RAG engine initialized successfully in {duration:.2f}s")
            
        except Exception as e:
            logger.error(f"Failed to initialize RAG engine: {e}", exc_info=True)
            raise
    
    async def query(self, request: EducationQuery) -> EducationResponse:
        """Execute RAG query pipeline.
        
        Pipeline:
        1. Validate request
        2. Retrieve relevant chunks (hybrid retrieval)
        3. Build context from chunks
        4. Compute retrieval confidence
        5. Generate answer using LLM
        6. Extract citations
        7. Generate related topics
        8. Return response
        
        Args:
            request: Education query request
            
        Returns:
            Education response with answer, citations, and metadata
        """
        if not self.is_initialized:
            await self.initialize()
        
        start_time = time.time()
        session_id = request.session_id or str(uuid.uuid4())
        
        try:
            logger.info(f"[{session_id}] Processing query: {request.question[:100]}...")
            
            # Step 1: Validate request
            if len(request.question.strip()) < 5:
                raise ValueError("Question too short (minimum 5 characters)")
            
            # Step 2: Retrieve relevant chunks
            logger.info(f"[{session_id}] Step 1/5: Retrieving relevant chunks...")
            retrieval_start = time.time()
            
            results = await self.hybrid_retriever.retrieve(
                query=request.question,
                top_k=request.top_k
            )
            
            retrieval_time = time.time() - retrieval_start
            self._total_retrieval_time += retrieval_time
            
            logger.info(
                f"[{session_id}]   ✓ Retrieved {len(results)} chunks "
                f"in {retrieval_time:.2f}s"
            )
            
            # Step 3: Build context
            logger.info(f"[{session_id}] Step 2/5: Building context...")
            context = self._build_context(results)
            logger.info(
                f"[{session_id}]   ✓ Context built: {len(context)} chars"
            )
            
            # Step 4: Compute retrieval confidence
            logger.info(f"[{session_id}] Step 3/5: Computing confidence...")
            retrieval_confidence = self._compute_retrieval_confidence(results)
            retrieval_stats = await self.hybrid_retriever.get_retrieval_stats(results)
            logger.info(
                f"[{session_id}]   ✓ Retrieval confidence: {retrieval_confidence:.3f}"
            )
            
            # Step 5: Generate answer
            logger.info(f"[{session_id}] Step 4/5: Generating answer...")
            generation_start = time.time()
            
            answer = await self.llm_client.generate(
                query=request.question,
                context=context,
                confidence=retrieval_confidence,
                complexity=request.complexity
            )
            
            generation_time = time.time() - generation_start
            self._total_generation_time += generation_time
            
            logger.info(
                f"[{session_id}]   ✓ Answer generated in {generation_time:.2f}s"
            )
            
            # Step 6: Extract citations
            logger.info(f"[{session_id}] Step 5/5: Extracting citations...")
            citations = self._extract_citations(results)
            logger.info(f"[{session_id}]   ✓ Extracted {len(citations)} citations")
            
            # Step 7: Generate related topics
            related_topics = self._generate_related_topics(request.question)
            
            # Step 8: Build response
            response_time_ms = int((time.time() - start_time) * 1000)
            self._query_count += 1
            
            response = EducationResponse(
                answer=answer,
                citations=citations,
                confidence_score=round(retrieval_confidence, 3),
                related_topics=related_topics,
                session_id=session_id,
                response_time_ms=response_time_ms,
                model_used=self.llm_client._select_model(
                    retrieval_confidence,
                    request.complexity
                ),
                retrieval_stats=retrieval_stats
            )
            
            logger.info(
                f"[{session_id}] ✅ Query complete: "
                f"{response_time_ms}ms total, "
                f"confidence={retrieval_confidence:.3f}"
            )
            
            return response
            
        except Exception as e:
            logger.error(
                f"[{session_id}] ❌ Query failed: {e}",
                exc_info=True
            )
            
            # Return error response with low confidence
            response_time_ms = int((time.time() - start_time) * 1000)
            
            return EducationResponse(
                answer=(
                    "Xin lỗi, đã xảy ra lỗi khi xử lý câu hỏi của bạn. "
                    "Vui lòng thử lại sau hoặc liên hệ bộ phận hỗ trợ."
                ),
                citations=[],
                confidence_score=0.0,
                related_topics=[],
                session_id=session_id,
                response_time_ms=response_time_ms,
                model_used="error",
                retrieval_stats={"error": str(e)}
            )
    
    async def stream_query(
        self,
        request: EducationQuery
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Execute RAG query with streaming response.
        
        Args:
            request: Education query request
            
        Yields:
            Streaming chunks:
            - {"type": "metadata", "retrieval_stats": {...}, "citations": [...]}
            - {"type": "chunk", "delta": "..."}
            - {"type": "final", "confidence": 0.8, "response_time_ms": 1500}
        """
        if not self.is_initialized:
            await self.initialize()
        
        start_time = time.time()
        session_id = request.session_id or str(uuid.uuid4())
        
        try:
            logger.info(f"[{session_id}] Processing streaming query...")
            
            # Step 1: Retrieve relevant chunks
            retrieval_start = time.time()
            results = await self.hybrid_retriever.retrieve(
                query=request.question,
                top_k=request.top_k
            )
            retrieval_time = time.time() - retrieval_start
            
            # Step 2: Build context and compute confidence
            context = self._build_context(results)
            retrieval_confidence = self._compute_retrieval_confidence(results)
            retrieval_stats = await self.hybrid_retriever.get_retrieval_stats(results)
            citations = self._extract_citations(results)
            
            # Yield metadata first
            yield {
                "type": "metadata",
                "retrieval_stats": retrieval_stats,
                "citations": [c.dict() for c in citations],
                "confidence": retrieval_confidence,
                "retrieval_time_ms": int(retrieval_time * 1000)
            }
            
            # Step 3: Stream answer generation
            async for chunk in self.llm_client.stream_generate(
                query=request.question,
                context=context,
                confidence=retrieval_confidence,
                complexity=request.complexity
            ):
                yield {
                    "type": "chunk",
                    "delta": chunk
                }
            
            # Yield final metadata
            response_time_ms = int((time.time() - start_time) * 1000)
            yield {
                "type": "final",
                "confidence": retrieval_confidence,
                "response_time_ms": response_time_ms,
                "session_id": session_id,
                "related_topics": self._generate_related_topics(request.question)
            }
            
        except Exception as e:
            logger.error(f"[{session_id}] Streaming query failed: {e}", exc_info=True)
            yield {
                "type": "error",
                "error": str(e),
                "session_id": session_id
            }
    
    async def ingest_documents(self, file_paths: List[str]) -> Dict[str, Any]:
        """Enqueue document ingestion task.
        
        Args:
            file_paths: List of PDF file paths to ingest
            
        Returns:
            Task info: {"task_id": "...", "status": "queued", "file_count": N}
        """
        try:
            logger.info(f"Enqueueing ingestion task for {len(file_paths)} files")
            
            # Enqueue Celery task
            task = ingest_pdfs.delay(file_paths)
            
            return {
                "task_id": task.id,
                "status": "queued",
                "file_count": len(file_paths),
                "message": "Ingestion task enqueued successfully"
            }
            
        except Exception as e:
            logger.error(f"Failed to enqueue ingestion task: {e}", exc_info=True)
            return {
                "task_id": None,
                "status": "error",
                "file_count": len(file_paths),
                "error": str(e)
            }
    
    async def get_engine_stats(self) -> Dict[str, Any]:
        """Get engine statistics.
        
        Returns:
            Dict with engine stats
        """
        stats = {
            "is_initialized": self.is_initialized,
            "query_count": self._query_count,
            "total_documents": 0,
            "total_chunks": 0,
            "avg_retrieval_time_ms": 0,
            "avg_generation_time_ms": 0,
            "llm_stats": {}
        }
        
        if not self.is_initialized:
            return stats
        
        try:
            # Get database stats
            if self.vector_store:
                stats["total_documents"] = await self.vector_store.get_document_count()
                stats["total_chunks"] = await self.vector_store.get_chunk_count()
            
            # Compute averages
            if self._query_count > 0:
                stats["avg_retrieval_time_ms"] = int(
                    (self._total_retrieval_time / self._query_count) * 1000
                )
                stats["avg_generation_time_ms"] = int(
                    (self._total_generation_time / self._query_count) * 1000
                )
            
            # LLM stats
            if self.llm_client:
                stats["llm_stats"] = self.llm_client.get_stats()
            
        except Exception as e:
            logger.error(f"Failed to get engine stats: {e}")
            stats["error"] = str(e)
        
        return stats
    
    # ==================== Helper Methods ====================
    
    def _build_context(self, results: List[Dict]) -> str:
        """Build context string from retrieval results.
        
        Args:
            results: List of retrieval results
            
        Returns:
            Formatted context string
        """
        if not results:
            return ""
        
        context_parts = []
        total_chars = 0
        
        for idx, result in enumerate(results, 1):
            # Extract metadata
            title = result.get('metadata', {}).get('title', 'Unknown')
            page = result.get('metadata', {}).get('page_number')
            text = result.get('text', '').strip()
            
            # Format citation
            if page:
                citation = f"[Nguồn {idx}: {title}, trang {page}]"
            else:
                citation = f"[Nguồn {idx}: {title}]"
            
            chunk = f"{citation}\n{text}\n"
            
            # Check context limit
            if total_chars + len(chunk) > self.config.MAX_CONTEXT_CHARS:
                logger.warning(
                    f"Context limit reached at {idx}/{len(results)} chunks"
                )
                break
            
            context_parts.append(chunk)
            total_chars += len(chunk)
        
        return "\n".join(context_parts)
    
    def _compute_retrieval_confidence(self, results: List[Dict]) -> float:
        """Compute retrieval confidence score.
        
        Args:
            results: List of retrieval results with scores
            
        Returns:
            Confidence score between 0 and 1
        """
        if not results:
            return 0.0
        
        # Get average rerank score
        rerank_scores = [r.get('rerank_score', 0.0) for r in results]
        avg_rerank = sum(rerank_scores) / len(rerank_scores) if rerank_scores else 0.0
        
        # Get average z-score
        z_scores = [r.get('z_score', 0.0) for r in results]
        avg_z = sum(z_scores) / len(z_scores) if z_scores else 0.0
        
        # Compute confidence
        # Formula: weighted combination of rerank score, z-score, and result count
        result_ratio = len(results) / 8  # Assume top_k=8 as baseline
        
        confidence = (
            0.5 * avg_rerank +  # 50% weight on rerank score
            0.3 * min(avg_z / 2.0, 1.0) +  # 30% weight on normalized z-score
            0.2 * min(result_ratio, 1.0)  # 20% weight on result count
        )
        
        # Clamp to [0.1, 0.95]
        confidence = max(0.1, min(0.95, confidence))
        
        return confidence
    
    def _extract_citations(self, results: List[Dict]) -> List[Citation]:
        """Extract citations from retrieval results.
        
        Args:
            results: List of retrieval results
            
        Returns:
            List of Citation objects
        """
        citations = []
        
        for result in results:
            metadata = result.get('metadata', {})
            
            citation = Citation(
                id=str(result.get('id', '')),
                title=metadata.get('title', 'Unknown Document'),
                content=result.get('text', '')[:200] + "...",  # Preview
                page=metadata.get('page_number'),
                score=round(result.get('rerank_score', 0.0), 3),
                author=metadata.get('author'),
                source=metadata.get('source'),
                url=metadata.get('url'),
                publication_date=metadata.get('publication_date')
            )
            
            citations.append(citation)
        
        return citations
    
    def _generate_related_topics(self, query: str) -> List[str]:
        """Generate related topics based on query keywords.
        
        Args:
            query: User's question
            
        Returns:
            List of related topic suggestions
        """
        # Simple keyword-based topic generation
        query_lower = query.lower()
        
        # Topic mapping
        topic_map = {
            'lạm phát|inflation': [
                'Chỉ số giá tiêu dùng (CPI)',
                'Lãi suất thực',
                'Mua sắm thông minh'
            ],
            'đầu tư|investment|invest': [
                'Đa dạng hóa danh mục',
                'Quản lý rủi ro',
                'Phân bổ tài sản'
            ],
            'tiết kiệm|saving|save': [
                'Lập ngân sách',
                'Quỹ khẩn cấp',
                'Mục tiêu tài chính'
            ],
            'vay|loan|debt|nợ': [
                'Quản lý nợ',
                'Điểm tín dụng',
                'Lãi suất vay'
            ],
            'bảo hiểm|insurance': [
                'Bảo hiểm nhân thọ',
                'Bảo hiểm y tế',
                'Quản lý rủi ro'
            ],
            'thuế|tax': [
                'Khấu trừ thuế',
                'Hoạch định thuế',
                'Quyết toán thuế'
            ],
            'hưu trí|retirement': [
                'Kế hoạch hưu trí',
                'Quỹ hưu trí',
                'An sinh xã hội'
            ]
        }
        
        # Find matching topics
        related = []
        for pattern, topics in topic_map.items():
            if re.search(pattern, query_lower):
                related.extend(topics)
        
        # Default topics if no match
        if not related:
            related = [
                'Quản lý tài chính cá nhân',
                'Lập kế hoạch tài chính',
                'Đầu tư thông minh'
            ]
        
        # Return up to 3 unique topics
        return list(dict.fromkeys(related))[:3]
    
    async def close(self):
        """Close all connections and cleanup resources."""
        try:
            if self.vector_store:
                await self.vector_store.close()
            
            self.is_initialized = False
            logger.info("RAG engine closed successfully")
            
        except Exception as e:
            logger.error(f"Error closing RAG engine: {e}")


# ==================== Singleton Pattern ====================

_rag_engine_instance: Optional[RAGEngine] = None


def get_rag_engine() -> RAGEngine:
    """Get singleton RAG engine instance.
    
    Returns:
        RAGEngine singleton instance
    """
    global _rag_engine_instance
    
    if _rag_engine_instance is None:
        _rag_engine_instance = RAGEngine()
        logger.info("Created new RAG engine singleton instance")
    
    return _rag_engine_instance
