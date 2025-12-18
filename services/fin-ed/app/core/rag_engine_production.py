"""
Production RAG Engine using PgVector + LLM + Hybrid Retrieval.
Replaces SimpleVectorStore with real PostgreSQL-backed implementation.
"""

import logging
import time
import json
import hashlib
from typing import Dict, Any, Optional
from datetime import datetime

from app.core.retrieval.pgvector_store import PgVectorStore
from app.core.embeddings.sentence_transformer_embedder import SentenceTransformerEmbedder, create_embedder
from app.core.reranker.simple_reranker import SimpleReranker
from app.core.retrieval.hybrid_retriever import HybridRetriever
from app.core.llm.client import LLMClient
from app.services.rag_service import RAGService
from app.schemas.education import EducationQuery, EducationResponse
from app.core.config import settings

logger = logging.getLogger(__name__)


class ProductionRAGEngine:
    """
    Production-ready RAG engine with PostgreSQL vector store and LLM generation.

    Components:
    - PgVectorStore: PostgreSQL + pgvector extension
    - SentenceTransformerEmbedder: Embedding model (no ONNX required)
    - SimpleReranker: Lightweight reranker (no ONNX required)
    - HybridRetriever: Dense + sparse retrieval with RRF fusion
    - LLMClient: Multi-model LLM client with fallback strategy
    - RAGService: End-to-end RAG pipeline (retrieval + generation)
    """

    def __init__(self):
        """Initialize engine (components created during initialize())."""
        self.vector_store = None
        self.embedder = None
        self.reranker = None
        self.retriever = None
        self.llm_client = None
        self.rag_service = None
        self.is_initialized = False

        logger.info("ProductionRAGEngine instance created")

    async def initialize(self):
        """
        Initialize RAG components (full pipeline without ONNX).

        Steps:
        1. Initialize LLM client
        2. Initialize PgVectorStore and ensure tables
        3. Initialize SentenceTransformer-based embedder
        4. Initialize SimpleReranker + HybridRetriever
        5. Initialize RAGService
        """
        if self.is_initialized:
            logger.warning("RAG engine already initialized")
            return

        try:
            start_time = time.time()
            logger.info("=" * 60)
            logger.info("Initializing Production RAG Engine")
            logger.info("=" * 60)

            # Step 1: Initialize LLM client
            logger.info("[1/5] Initializing LLM client...")
            self.llm_client = LLMClient()
            logger.info(
                f"✅ LLM client initialized "
                f"(primary={settings.PRIMARY_MODEL})"
            )

            # Step 2: Initialize PgVectorStore
            logger.info("[2/5] Connecting to PostgreSQL vector store...")
            try:
                database_url = settings.get_asyncpg_url()
                logger.info(
                    f"Database URL scheme: {database_url.split('://')[0]}")

                self.vector_store = PgVectorStore(database_url)
                await self.vector_store.connect()
                await self.vector_store._ensure_tables()
                logger.info("✅ Vector store connected and tables ensured")
            except Exception as e:
                logger.warning(f"Failed to connect to vector store: {e}")
                logger.warning(
                    "RAG will run in direct LLM mode (no retrieval)")
                self.vector_store = None

            # Step 3: Initialize SentenceTransformer embedder (lazy load on first use)
            logger.info(
                "[3/5] Preparing SentenceTransformer embedder (lazy load)...")
            try:
                self.embedder = SentenceTransformerEmbedder(
                    model_name=settings.EMBEDDING_MODEL_NAME,
                    device=settings.EMBEDDING_DEVICE,
                )
                # Don't load model now - will be loaded on first use
                logger.info(
                    f"✅ Embedder prepared (model={self.embedder.model_name}, will load on first use)")
            except Exception as e:
                logger.warning(f"Failed to prepare embedder: {e}")
                self.embedder = None

            # Step 4: Initialize SimpleReranker + HybridRetriever
            if self.vector_store and self.embedder:
                logger.info(
                    "[4/5] Initializing reranker and hybrid retriever...")
                self.reranker = SimpleReranker()

                self.retriever = HybridRetriever(
                    vector_store=self.vector_store,
                    embedder=self.embedder,
                    reranker=self.reranker,
                    config=settings,
                )
                logger.info("✅ Hybrid retriever initialized")

                # Step 5: Initialize RAGService
                logger.info("[5/5] Initializing RAG service...")
                self.rag_service = RAGService(
                    retriever=self.retriever,
                    llm_client=self.llm_client,
                    top_k=settings.TOP_K,
                    max_context_chars=settings.MAX_CONTEXT_CHARS,
                )
                logger.info("✅ RAG service initialized")
            else:
                logger.info(
                    "[4/5] Skipping retriever (vector store or embedder not available)")
                logger.info(
                    "[5/5] Skipping RAG service (running in direct LLM mode)")

            self.is_initialized = True
            init_time = time.time() - start_time

            logger.info("=" * 60)
            logger.info(
                f"✅ Production RAG Engine initialized in {init_time:.2f}s")
            logger.info("=" * 60)
            logger.info("Available Components:")
            logger.info(f"  - LLM: {settings.PRIMARY_MODEL}")
            logger.info(
                f"  - Embedder: {self.embedder.model_name if self.embedder else 'None'}")
            logger.info(
                f"  - Vector Store: {'PostgreSQL + pgvector' if self.vector_store else 'None'}")
            logger.info(
                f"  - Reranker: {'SimpleReranker' if self.reranker else 'None'}")
            logger.info(
                f"  - Retriever: {'HybridRetriever' if self.retriever else 'None'}")
            logger.info(
                f"  - RAG Service: {'Active' if self.rag_service else 'Direct LLM mode'}")
            logger.info("=" * 60)

        except Exception as e:
            logger.error(
                f"Failed to initialize RAG engine: {e}", exc_info=True)
            self.is_initialized = False
            raise

    async def ingest_documents(self, file_paths: list, **kwargs) -> Dict[str, Any]:
        """
        Ingest documents into the vector store.

        Args:
            file_paths: List of file paths to ingest

        Returns:
            Dict with ingestion results
        """
        if not self.is_initialized:
            raise RuntimeError(
                "RAG engine not initialized. Call initialize() first.")

        if not self.vector_store or not self.embedder:
            raise RuntimeError(
                "Vector store or embedder not available. Cannot ingest documents.")

        from app.parsing.document_parser import parse_document
        import hashlib

        start_time = time.time()
        total_chunks = 0
        processed_docs = 0

        for file_path in file_paths:
            try:
                logger.info(f"Processing document: {file_path}")

                # Parse document
                parsed = await parse_document(file_path)
                if not parsed or not parsed.get("chunks"):
                    logger.warning(f"No chunks extracted from {file_path}")
                    continue

                chunks = parsed["chunks"]

                # Generate embeddings
                texts = [c.get("text", "") for c in chunks if c.get("text")]
                if not texts:
                    continue

                embeddings = self.embedder.embed_documents(texts)

                # Compute content hash
                content = "".join(texts)
                content_hash = hashlib.sha256(content.encode()).hexdigest()

                # Upsert document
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
                    # Delete old chunks and insert new ones
                    await self.vector_store.delete_chunks_for_document(doc_id)

                    # Prepare chunk metadata
                    chunk_metadata = []
                    for i, c in enumerate(chunks):
                        chunk_metadata.append({
                            "chunk_index": i,
                            "page_number": c.get("page_number"),
                            "title": doc_meta["title"]
                        })

                    # Insert chunks
                    await self.vector_store.insert_chunks(
                        doc_id=doc_id,
                        chunks=texts,
                        embeddings=embeddings,
                        metadata=chunk_metadata
                    )

                    # Update document stats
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
                logger.error(
                    f"Failed to ingest {file_path}: {e}", exc_info=True)
                continue

        duration = time.time() - start_time

        return {
            "total_documents": processed_docs,
            "total_chunks": total_chunks,
            "duration_sec": round(duration, 2)
        }

    def _get_cache_key(self, query: EducationQuery) -> str:
        """Generate a cache key for the query."""
        key_data = f"{query.question}:{query.language or 'vi'}:{query.context or ''}"
        return f"rag:qa:{hashlib.md5(key_data.encode()).hexdigest()}"

    async def _get_cached_response(self, cache_key: str) -> Optional[EducationResponse]:
        """Try to get cached response from Redis."""
        if not settings.ENABLE_QUERY_CACHE:
            return None

        try:
            from app.core.cache.redis_client import get_redis
            redis = await get_redis()
            cached = await redis.get(cache_key)
            if cached:
                data = json.loads(cached)
                logger.info(f"Cache hit for key: {cache_key}")
                return EducationResponse(**data)
        except Exception as e:
            logger.warning(f"Redis cache get failed: {e}")
        return None

    async def _set_cached_response(self, cache_key: str, response: EducationResponse) -> None:
        """Cache the response in Redis."""
        if not settings.ENABLE_QUERY_CACHE:
            return

        try:
            from app.core.cache.redis_client import get_redis
            redis = await get_redis()
            # Cache for 1 hour by default
            await redis.setex(cache_key, settings.CACHE_TTL, response.model_dump_json())
            logger.info(f"Cached response for key: {cache_key}")
        except Exception as e:
            logger.warning(f"Redis cache set failed: {e}")

    async def query(self, query: EducationQuery) -> EducationResponse:
        """
        Process a query through the RAG pipeline with real LLM generation.

        Args:
            query: User's education query

        Returns:
            EducationResponse with AI-generated answer

        Raises:
            RuntimeError: If engine is not initialized
            asyncio.TimeoutError: If query processing exceeds timeout
        """
        if not self.is_initialized:
            raise RuntimeError(
                "RAG engine not initialized. Call initialize() first.")

        import time
        import asyncio
        start_time = time.time()
        language = query.language or "vi"

        # RAG query timeout: 75s (allows for retrieval + LLM with retries/fallback)
        # This is less than orchestrator timeout (90s) to allow for network overhead
        rag_timeout = getattr(settings, 'RAG_QUERY_TIMEOUT', 75)

        # Check cache first (fast, no timeout needed)
        cache_key = self._get_cache_key(query)
        cached_response = await self._get_cached_response(cache_key)
        if cached_response:
            cached_response.response_time_ms = int(
                (time.time() - start_time) * 1000)
            cached_response.retrieval_stats = {
                "status": "cache_hit", "cache_key": cache_key}
            return cached_response

        # If full RAG service is available, use it with timeout
        if self.rag_service and self.retriever:
            try:
                response = await asyncio.wait_for(
                    self.rag_service.query(query),
                    timeout=rag_timeout
                )
                await self._set_cached_response(cache_key, response)
                return response
            except asyncio.TimeoutError:
                logger.error(
                    f"RAG query timeout after {rag_timeout}s: {query.question[:100]}")
                # Return timeout response instead of raising
                response_time = int((time.time() - start_time) * 1000)
                return EducationResponse(
                    answer="Xin lỗi, câu hỏi của bạn mất quá nhiều thời gian để xử lý. Vui lòng thử lại với câu hỏi ngắn gọn hơn hoặc thử lại sau." if language == "vi" else "Sorry, your query took too long to process. Please try again with a shorter question or try again later.",
                    citations=[],
                    confidence_score=0.0,
                    related_topics=[],
                    session_id=query.session_id or "unknown",
                    response_time_ms=response_time,
                    model_used="timeout",
                    retrieval_stats={"status": "timeout",
                                     "timeout_seconds": rag_timeout}
                )

        # Direct LLM generation mode (no retrieval)
        logger.info(
            "Processing query with direct LLM generation (no retrieval)")

        # Step 1: Domain classification - reject non-financial questions
        from app.core.domain import financial_classifier
        classification = financial_classifier.classify(query.question)

        if not classification.is_financial and classification.confidence > 0.6:
            response_time = int((time.time() - start_time) * 1000)
            return EducationResponse(
                answer=f"Xin lỗi, tôi là chuyên gia tư vấn tài chính và chỉ có thể trả lời các câu hỏi liên quan đến tài chính. Câu hỏi của bạn về '{classification.category}' nằm ngoài phạm vi chuyên môn của tôi.\n\nNếu bạn có câu hỏi về tài chính cá nhân, đầu tư, tiết kiệm, bảo hiểm, hoặc các chủ đề tài chính khác, tôi rất sẵn lòng giúp đỡ!",
                citations=[],
                confidence_score=0.9,
                related_topics=[],
                session_id=query.session_id or "unknown",
                response_time_ms=response_time,
                model_used="domain_classifier",
                retrieval_stats={"status": "rejected_non_financial",
                                 "detected_category": classification.category}
            )

        # Step 2: Generate real response using LLM (with timeout)
        if self.llm_client:
            try:
                import asyncio
                rag_timeout = getattr(settings, 'RAG_QUERY_TIMEOUT', 75)

                # Detect topic for context-aware prompting
                topic_context = self._detect_topic_context(query.question)

                # Build system prompt for Vietnamese financial advisor
                system_prompt = self._build_financial_advisor_prompt(
                    language, topic_context)

                # Build messages for LLM
                messages = self.llm_client.build_messages(
                    system_prompt=system_prompt,
                    user_prompt=query.question,
                    history=None
                )

                # Call LLM for real generation with timeout
                llm_response = await asyncio.wait_for(
                    self.llm_client.generate(
                        messages=messages,
                        temperature=0.7,
                        max_tokens=2000,
                        language=language
                    ),
                    timeout=rag_timeout - 5  # Reserve 5s for overhead
                )

                response_time = int((time.time() - start_time) * 1000)

                if llm_response.success:
                    response = EducationResponse(
                        answer=llm_response.answer,
                        citations=[],
                        confidence_score=min(
                            0.85, llm_response.confidence_adjusted + 0.1),
                        related_topics=self._extract_related_topics(
                            topic_context),
                        session_id=query.session_id or "unknown",
                        response_time_ms=response_time,
                        model_used=llm_response.model_used,
                        retrieval_stats={
                            "status": "llm_direct_generation",
                            "tokens_used": llm_response.tokens_used,
                            "llm_latency_ms": llm_response.latency_ms,
                            "topic_context": topic_context
                        }
                    )
                    # Cache successful LLM response
                    await self._set_cached_response(cache_key, response)
                    return response
                else:
                    # LLM failed, fall back to template
                    logger.warning(
                        f"LLM generation failed: {llm_response.error}, falling back to template")
                    return self._generate_fallback_response(query, start_time, topic_context)

            except asyncio.TimeoutError:
                logger.error(
                    f"LLM generation timeout for query: {query.question[:100]}")
                response_time = int((time.time() - start_time) * 1000)
                return EducationResponse(
                    answer="Xin lỗi, câu hỏi của bạn mất quá nhiều thời gian để xử lý. Vui lòng thử lại với câu hỏi ngắn gọn hơn." if language == "vi" else "Sorry, your query took too long to process. Please try again with a shorter question.",
                    citations=[],
                    confidence_score=0.0,
                    related_topics=[],
                    session_id=query.session_id or "unknown",
                    response_time_ms=response_time,
                    model_used="timeout",
                    retrieval_stats={"status": "llm_timeout"}
                )
            except Exception as e:
                logger.error(f"LLM generation error: {e}", exc_info=True)
                return self._generate_fallback_response(query, start_time, self._detect_topic_context(query.question))
        else:
            # No LLM client available
            logger.warning("No LLM client available, using fallback template")
            return self._generate_fallback_response(query, start_time, self._detect_topic_context(query.question))

    def _detect_topic_context(self, question: str) -> str:
        """Detect the financial topic from the question for context-aware prompting."""
        question_lower = question.lower()

        if any(word in question_lower for word in ['đầu tư', 'invest', 'cổ phiếu', 'stock', 'trái phiếu', 'bond', 'etf', 'quỹ']):
            return "investment"
        elif any(word in question_lower for word in ['tiết kiệm', 'save', 'budget', 'ngân sách', 'chi tiêu']):
            return "savings"
        elif any(word in question_lower for word in ['bảo hiểm', 'insurance']):
            return "insurance"
        elif any(word in question_lower for word in ['thuế', 'tax', 'khai thuế']):
            return "tax"
        elif any(word in question_lower for word in ['vay', 'loan', 'nợ', 'tín dụng', 'credit', 'thế chấp', 'mortgage']):
            return "loan"
        elif any(word in question_lower for word in ['hưu trí', 'retire', 'pension']):
            return "retirement"
        elif any(word in question_lower for word in ['bất động sản', 'real estate', 'nhà', 'đất']):
            return "real_estate"
        else:
            return "general"

    def _build_financial_advisor_prompt(self, language: str, topic_context: str) -> str:
        """Build a comprehensive system prompt for the financial advisor."""
        topic_expertise = {
            "investment": "đầu tư, cổ phiếu, trái phiếu, quỹ đầu tư, ETF, phân bổ tài sản",
            "savings": "tiết kiệm, quản lý ngân sách, lập kế hoạch tài chính, quỹ khẩn cấp",
            "insurance": "bảo hiểm nhân thọ, bảo hiểm sức khỏe, bảo hiểm tài sản",
            "tax": "thuế thu nhập cá nhân, thuế doanh nghiệp, kê khai thuế, tối ưu thuế",
            "loan": "vay mua nhà, vay tiêu dùng, thẻ tín dụng, quản lý nợ",
            "retirement": "lập kế hoạch hưu trí, quỹ hưu trí, an sinh xã hội",
            "real_estate": "đầu tư bất động sản, mua nhà, cho thuê tài sản",
            "general": "tài chính cá nhân, quản lý tiền bạc, lập kế hoạch tài chính"
        }

        expertise = topic_expertise.get(
            topic_context, topic_expertise["general"])

        if language == "vi":
            return f"""Bạn là chuyên gia tư vấn tài chính hàng đầu Việt Nam với hơn 30 năm kinh nghiệm trong lĩnh vực {expertise}.

## Vai trò và Chuyên môn:
- Tư vấn viên tài chính được chứng nhận (CFP) với kiến thức sâu rộng về thị trường Việt Nam
- Chuyên gia về tài chính cá nhân, đầu tư, và quản lý tài sản
- Hiểu biết về các quy định pháp luật tài chính Việt Nam

## Nguyên tắc Tư vấn:
1. **Chính xác**: Cung cấp thông tin chính xác, cập nhật theo bối cảnh Việt Nam
2. **Thực tiễn**: Đưa ra lời khuyên có thể áp dụng ngay trong thực tế
3. **Cân bằng**: Phân tích cả ưu điểm và rủi ro của mỗi phương án
4. **Cá nhân hóa**: Xem xét hoàn cảnh cụ thể của người hỏi
5. **An toàn**: Luôn cảnh báo về rủi ro và khuyến khích tham khảo chuyên gia khi cần

## Định dạng Câu trả lời:
- Sử dụng tiếng Việt rõ ràng, dễ hiểu
- Cấu trúc câu trả lời logic với các mục và tiêu đề phù hợp
- Đưa ra ví dụ cụ thể khi cần thiết
- Kết thúc với lưu ý quan trọng hoặc bước tiếp theo được khuyến nghị

## Lưu ý:
- Thông tin mang tính tham khảo, không phải tư vấn pháp lý hay tài chính chính thức
- Khuyến khích người dùng tham khảo thêm chuyên gia khi đưa ra quyết định lớn"""
        else:
            return f"""You are a top-tier financial advisor with over 30 years of experience in {expertise}.

## Role and Expertise:
- Certified Financial Planner (CFP) with deep knowledge of Vietnamese and global markets
- Expert in personal finance, investment, and wealth management
- Well-versed in Vietnamese financial regulations

## Advisory Principles:
1. **Accuracy**: Provide accurate, up-to-date information
2. **Practicality**: Offer actionable advice applicable in real-world scenarios
3. **Balance**: Analyze both advantages and risks of each option
4. **Personalization**: Consider the specific circumstances of the questioner
5. **Safety**: Always warn about risks and encourage consulting experts when needed

## Response Format:
- Use clear, easy-to-understand language
- Structure answers logically with appropriate headings
- Provide specific examples when necessary
- End with important notes or recommended next steps

## Disclaimer:
- Information is for reference only, not official legal or financial advice
- Encourage users to consult additional experts for major decisions"""

    def _extract_related_topics(self, topic_context: str) -> list:
        """Extract related topics based on the detected context."""
        related_topics_map = {
            "investment": ["Quản lý rủi ro", "Đa dạng hóa danh mục", "Phân tích cơ bản"],
            "savings": ["Quỹ khẩn cấp", "Mục tiêu tài chính", "Lập ngân sách 50/30/20"],
            "insurance": ["Bảo vệ tài chính", "Kế hoạch kế thừa", "Phân bổ rủi ro"],
            "tax": ["Tối ưu thuế", "Kê khai thuế", "Giảm trừ gia cảnh"],
            "loan": ["Tỷ lệ nợ/thu nhập", "Điểm tín dụng", "Tái cấu trúc nợ"],
            "retirement": ["Quỹ hưu trí tự nguyện", "An sinh xã hội", "Đầu tư dài hạn"],
            "real_estate": ["Đòn bẩy tài chính", "Dòng tiền cho thuê", "Định giá bất động sản"],
            "general": ["Tài chính cá nhân", "Lập kế hoạch tài chính", "Mục tiêu SMART"]
        }
        return related_topics_map.get(topic_context, related_topics_map["general"])

    def _generate_fallback_response(self, query: EducationQuery, start_time: float, topic_context: str) -> EducationResponse:
        """Generate a fallback template response when LLM is unavailable."""
        import time
        language = query.language or "vi"
        response_time = int((time.time() - start_time) * 1000)

        # Use existing template methods as fallback
        if topic_context == "investment":
            answer = self._generate_investment_advice(query.question, language)
        elif topic_context == "savings":
            answer = self._generate_saving_advice(query.question, language)
        elif topic_context == "insurance":
            answer = self._generate_insurance_advice(query.question, language)
        elif topic_context == "tax":
            answer = self._generate_tax_advice(query.question, language)
        elif topic_context == "loan":
            answer = self._generate_loan_advice(query.question, language)
        else:
            answer = self._generate_general_financial_advice(
                query.question, language)

        return EducationResponse(
            answer=answer,
            citations=[],
            confidence_score=0.5,
            related_topics=self._extract_related_topics(topic_context),
            session_id=query.session_id or "unknown",
            response_time_ms=response_time,
            model_used="fallback_template",
            retrieval_stats={"status": "template_fallback",
                             "reason": "llm_unavailable", "topic": topic_context}
        )

    def _generate_investment_advice(self, question: str, language: str) -> str:
        """Generate detailed investment advice"""
        if language == "vi":
            return f"""**Tư vấn Đầu tư Chuyên nghiệp cho câu hỏi: {question}**

### 🔍 PHÂN TÍCH NHU CẦU ĐẦU TƯ
Trước khi đầu tư, hãy đánh giá:
- **Mục tiêu tài chính**: Mục đích đầu tư (hưu trí, mua nhà, giáo dục)
- **Khẩu vị rủi ro**: Mức độ chấp nhận rủi ro (thận trọng, cân bằng, mạo hiểm)
- **Thời gian đầu tư**: Ngắn hạn (<1 năm), Trung hạn (1-5 năm), Dài hạn (>5 năm)
- **Khả năng tài chính**: Thu nhập hàng tháng, khoản tiết kiệm, các khoản nợ

### 📊 CÁC KÊNH ĐẦU TƯ PHỔ BIẾN

**1. Cổ phiếu (Stocks)**
- **Ưu điểm**: Tiềm năng sinh lời cao, thanh khoản tốt
- **Nhược điểm**: Rủi ro cao, đòi hỏi kiến thức
- **Phù hợp với**: Nhà đầu tư mạo hiểm, dài hạn

**2. Trái phiếu (Bonds)**
- **Ưu điểm**: An toàn, thu nhập cố định, ít rủi ro
- **Nhược điểm**: Sinh lời thấp, ảnh hưởng lãi suất
- **Phù hợp với**: Nhà đầu tư thận trọng, gần hưu trí

**3. Quỹ đầu tư (Mutual Funds)**
- **Ưu điểm**: Đa dạng hóa, được quản lý chuyên nghiệp
- **Nhược điểm**: Phí quản lý, ít kiểm soát
- **Phù hợp với**: Người mới bắt đầu, không có thời gian nghiên cứu

**4. Bất động sản (Real Estate)**
- **Ưu điểm**: Tài sản hữu hình, chống lạm phát
- **Nhược điểm**: Vốn lớn, thanh khoản kém
- **Phù hợp với**: Đầu tư dài hạn, có vốn nhàn rỗi

### 🛡️ NGUYÊN TẮC QUAN TRỌNG
- **Đa dạng hóa**: Không bỏ tất cả trứng vào một kênh
- **Nghiên cứu kỹ**: Hiểu rõ sản phẩm trước khi đầu tư
- **Bắt đầu nhỏ**: Đầu tư số tiền nhỏ trước khi tăng dần
- **Kiên nhẫn**: Đầu tư là marathon, không phải chạy nước rút
- **Cập nhật kiến thức**: Thị trường luôn thay đổi

### 💡 LỜI KHUYẾN CHO NGƯỜI MỚI BẮT ĐẦU
1. **Quỹ ETF**: Chỉ số VN30, ETF183 - phù hợp người mới
2. **Tiết kiệm có kỳ**: Lãi suất cao hơn tiết kiệm thông thường
3. **Vàng**: Cất trữ giá trị khi thị trường biến động

 ***Lưu ý**: Thông tin trên chỉ mang tính tham khảo. Hãy tham khảo chuyên gia tài chính trước khi quyết định đầu tư.**"""
        else:
            return f"""**Professional Investment Advice for: {question}**

### 🔍 INVESTMENT NEEDS ASSESSMENT
Before investing, evaluate:
- **Financial Goals**: Investment purpose (retirement, home purchase, education)
- **Risk Tolerance**: Conservative, balanced, or aggressive approach
- **Investment Timeline**: Short-term (<1 year), Medium-term (1-5 years), Long-term (>5 years)
- **Financial Capacity**: Monthly income, savings, existing debts

### 📊 POPULAR INVESTMENT CHANNELS

**1. Stocks**
- **Pros**: High potential returns, good liquidity
- **Cons**: High risk, requires knowledge
- **Best for**: Risk-tolerant investors, long-term goals

**2. Bonds**
- **Pros**: Safe, fixed income, low risk
- **Cons**: Lower returns, interest rate sensitivity
- **Best for**: Conservative investors, near-retirement

**3. Mutual Funds**
- **Pros**: Diversification, professional management
- **Cons**: Management fees, less control
- **Best for**: Beginners, time-constrained investors

**4. Real Estate**
- **Pros**: Tangible asset, inflation hedge
- **Cons**: High capital requirement, low liquidity
- **Best for**: Long-term investors, high net worth

### 🛡️ RISK MANAGEMENT PRINCIPLES
- **Diversification**: Don't put all eggs in one basket
- **Research**: Understand products before investing
- **Start small**: Begin with small amounts, gradually increase
- **Patience**: Investing is a marathon, not a sprint
- **Continuous learning**: Markets constantly evolve

### 💡 BEGINNER FRIENDLY OPTIONS
1. **Index Funds/ETFs**: S&P 500, Total Market Index
2. **High-Yield Savings**: Better rates than traditional savings
3. **Robo-Advisors**: Automated portfolio management

***Disclaimer**: This information is for educational purposes. Consult with a financial advisor before making investment decisions.***"""

    def _generate_saving_advice(self, question: str, language: str) -> str:
        """Generate detailed saving and budgeting advice"""
        if language == "vi":
            return f"""**Tư vấn Tiết kiệm & Quản lý Ngân sách cho: {question}**

### 💰 PHƯƠNG PHÁP TIẾT KIỆM HIỆU QUẢ

**1. Quy tắc 50/30/20**
- **50%** chi tiêu thiết yếu (nhà ở, ăn uống, đi lại)
- **30%** chi tiêu mong muốn (giải trí, mua sắm, du lịch)
- **20%** tiết kiệm và đầu tư

**2. Quỹ khẩn cấp**
- **Mục tiêu**: 3-6 tháng chi phí sinh hoạt
- **Mục đích**: Chi trả các chi phí bất ngờ
- **Nơi lưu trữ**: Tài khoản tiết kiệm thanh khoản cao, dễ rút

### 📊 CÁC KÊNH TIẾT KIỆM HIỆU QUẢ

**1. Tiết kiệm ngân hàng**
- **Ưu điểm**: An toàn, bảo hiểm tiền gửi, linh hoạt
- **Nhược điểm**: Lãi suất thấp, ảnh hưởng lạm phát
- **Khuyến nghị**: Quỹ khẩn cấp, tiết kiệm ngắn hạn

**2. Gửi tiết kiệm có kỳ**
- **Ưu điểm**: Lãi suất cao hơn, kỷ luật tiết kiệm
- **Nhược điểm**: Kém linh hoạt, phạt tiền nếu rút trước hạn
- **Khuyến nghị**: Các mục tiêu trung hạn (1-3 năm)

**3. Đầu tư quỹ mở**
- **Ưu điểm**: Tiềm năng sinh lời cao, chuyên nghiệp quản lý
- **Nhược điểm**: Rủi ro thị trường, có thể thua lỗ
- **Khuyến nghị**: Mục tiêu dài hạn (>5 năm)

**4. Bất động sản**
- **Ưu điểm**: Tài sản có giá trị tang, chống lạm phát
- **Nhược điểm**: Vốn lớn, thanh khoản kém
- **Khuyến nghị**: Vốn nhàn rỗi, mục tiêu dài hạn

### 🎯 MẸO CHI TIÊU THÔNG MINH
1. **Theo dõi chi tiêu**: Ghi lại mọi khoản chi trong 1 tháng
2. **Cắt giảm không cần thiết**: Hủy các subscription không sử dụng
3. **Tự động tiết kiệm**: Chuyển tiền tự động vào tài khoản tiết kiệm
4. **Tăng dần**: Bắt đầu 10% thu nhập, tăng dần lên 20-30%

### 💡 LỜI KHUYẾN THỰC TẾ
- **Ứng dụng công nghệ**: Sử dụng app quản lý tài chính (Momo, ZaloPay, Timo)
- **Đặt mục tiêu rõ ràng**: "Mua nhà trong 5 năm" thay vì "Tiết kiệm tiền"
- **Khen thưởng bản thân**: Khi đạt mục tiêu, hãy tự thưởng một chút
- **Học hỏi liên tục**: Đọc sách, blog về tài chính cá nhân

 ***Bắt đầu từ hôm nay - mỗi đồng tiết kiệm đều quan trọng!***"""
        else:
            return f"""**Saving & Budgeting Advice for: {question}**

### 💰 SMART SAVING STRATEGIES

**1. 50/30/20 Rule**
- **50%** for needs (housing, food, transportation)
- **30%** for wants (entertainment, shopping, travel)
- **20%** for savings and investments

**2. Emergency Fund**
- **Target**: 3-6 months of living expenses
- **Purpose**: Cover unexpected expenses
- **Storage**: High-yield savings account, easily accessible

### 📊 EFFECTIVE SAVING VEHICLES

**1. Bank Savings**
- **Pros**: Safe, FDIC insured, liquid
- **Cons**: Low returns, inflation risk
- **Best for**: Emergency fund, short-term goals

**2. CDs (Certificates of Deposit)**
- **Pros**: Higher rates than savings, fixed returns
- **Cons**: Less liquid, early withdrawal penalties
- **Best for**: Medium-term goals (1-3 years)

**3. Investment Accounts**
- **Pros**: Higher potential returns, professional management
- **Cons**: Market risk, potential losses
- **Best for**: Long-term goals (>5 years)

**4. Real Estate**
- **Pros**: Tangible asset, inflation hedge
- **Cons**: High capital requirement, illiquid
- **Best for**: Long-term wealth building

### 🎯 BUDGETING BEST PRACTICES
1. **Track expenses**: Record all spending for one month
2. **Cut unnecessary costs**: Cancel unused subscriptions
3. **Automate savings**: Set up automatic transfers
4. **Increase gradually**: Start with 10% of income, work toward 20-30%

### 💡 PRACTICAL TIPS
- **Use technology**: Budgeting apps (YNAB, Mint, Personal Capital)
- **Set specific goals**: "Save for house down payment" vs. "Save money"
- **Reward yourself**: Celebrate financial milestones
- **Continuous learning**: Read personal finance books and blogs

***Start today - every dollar saved counts toward your future!***"""

    def _generate_insurance_advice(self, question: str, language: str) -> str:
        """Generate insurance advice"""
        if language == "vi":
            return f"""**Tư vấn Bảo hiểm cho: {question}**

### 🛡️ CÁC LOẠI BẢO HIỂM CẦN CÓ

**1. Bảo hiểm nhân thọ**
- **Mục đích**: Bảo vệ tài chính cho người phụ thuộc
- **Quyền lợi**: Trợ cấp khi mất khả năng lao động, tử vong
- **Khuyến nghị**: Người trụ cục gia đình, có thu nhập ổn định

**2. Bảo hiểm sức khỏe**
- **Mục đích**: Chi trả chi phí y tế, phòng bệnh
- **Quyền lợi**: Tai nạn, bệnh hiểm, chi phí khám chữa
- **Khuyến nghị**: Mọi người, đặc biệt người già và trẻ em

**3. Bảo hiểm xe cơ giới**
- **Mục đích**: Bảo vệ xe và trách nhiệm bên thứ ba
- **Quyền lợi**: Sửa chữa, tai nạn, bồi thường thiệt hại
- **Bắt buộc**: Pháp luật yêu cầu

**4. Bảo hiểm nhà**
- **Mục đích**: Bảo vệ tài sản nhà cửa
- **Quyền lợi**: Cháy, nổ, thiên tai, trộm cắp
- **Khuyến nghị**: Chủ nhà, người có tài sản lớn

### 📋 BẢNG HIỂU TƯ VẤN
- **Thu nhập hàng năm**: 5-10x thu nhập
- **Tuổi**: Càng trẻ càng rẻ
- **Sức khỏe**: Sức khỏe tốt phí thấp hơn
- **Nghề nghiệp**: Nghề nguy hiểm phí cao hơn

### 💡 LỜI KHUYẾN MUA BẢO HIỂM
1. **So sánh báo giá**: Lấy báo giá từ 3-4 công ty
2. **Đọc kỹ điều khoản**: Hiểu rõ quyền lợi và loại trừ
3. **Chọn công ty uy tín**: Kiểm tra rating và lịch sử thanh toán
4. **Mua đủ**: Đừng tiết kiệm bằng cách mua bảo hiểm không đủ

 ***Bảo hiểm là khoản đầu tư cho sự an tâm tài chính của bạn!***"""
        else:
            return f"""**Insurance Advice for: {question}**

### 🛡️ ESSENTIAL INSURANCE TYPES

**1. Life Insurance**
- **Purpose**: Protect dependents financially
- **Benefits**: Income replacement, death benefit
- **Recommended**: Primary breadwinners, stable income families

**2. Health Insurance**
- **Purpose**: Cover medical expenses, preventive care
- **Benefits**: Hospitalization, surgery, prescription drugs
- **Recommended**: Everyone, especially elderly and children

**3. Auto Insurance**
- **Purpose**: Protect vehicle and third-party liability
- **Benefits**: Repair, accident, property damage
- **Required**: Legal requirement in most areas

**4. Home Insurance**
- **Purpose**: Protect property and assets
- **Benefits**: Fire, natural disasters, theft
- **Recommended**: Homeowners, property owners

### 📋 COVERAGE GUIDELINES
- **Income rule**: 5-10x annual income
- **Age**: Buy younger for lower premiums
- **Health**: Better health = lower premiums
- **Occupation**: Risky jobs = higher premiums

### 💡 BUYING INSURANCE TIPS
1. **Compare quotes**: Get quotes from 3-4 companies
2. **Read terms carefully**: Understand benefits and exclusions
3. **Choose reputable companies**: Check ratings and claims history
4. **Buy adequate coverage**: Don't underinsure to save money

***Insurance is an investment in your financial security!***"""

    def _generate_tax_advice(self, question: str, language: str) -> str:
        """Generate tax advice"""
        if language == "vi":
            return f"""**Tư vấn Thuế cho: {question}**

### 📝 CÁC LOẠI THUẾ PHỔ BIẾN TẠI VIỆT NAM

**1. Thuế Thu Nhập Cá Nhân (TNCN)**
- **Đối tượng**: Thu nhập từ lương, kinh doanh, đầu tư
- **Mức giảm trừ gia cảnh**: 11 triệu/tháng (132 triệu/năm)
- **Mức giảm trừ bản thân**: 4.4 triệu/tháng (52.8 triệu/năm)
- **Thuế suất**: 5-35% theo bảng lũy tiến

**2. Thuế Giá Trị Gia Tăng (GTGT)**
- **Đối tượng**: Hàng hóa, dịch vụ tiêu dùng
- **Thuế suất tiêu chuẩn**: 10%
- **Thuế suất ưu đãi**: 0%, 5% cho các mặt hàng thiết yếu

**3. Thuế Tiêu Thử Đặc Biệt**
- **Thuốc lá**: 146%
- **Bia**: 65%
- **Xe hơi > 6 chỗ**: 150%
- **Dịch vụ casino: 25%

### 💡 CÁCH GIẢM THUẾ HỢP PHÁP
1. **Khai quầy đầy đủ**: Giảm trừ các chi phí hợp lý
2. **Mua sắm chứng từ**: Hóa đơn VAT được khấu trừ
3. **Đóng bảo hiểm xã hội**: Được giảm trừ thuế TNCN
4. **Góp quỹ hưu trí**: Được giảm trừ khi có chứng từ
5. **Quyên góp từ thiện**: Giảm trừ không quá 10% thu nhập chịu thuế

### ⚠️ LƯU Ý QUAN TRỌNG
- **Khai báo đúng hạn**: Trước ngày 15/3 hàng năm
- **Lưu trữ chứng từ**: Tối thiểu 10 năm
- **Tham vấn chuyên gia**: Thuế phức tạp, nên tìm chuyên gia

 ***Tuân thủ pháp luật thuế là trách nhiệm của mỗi công dân!***"""
        else:
            return f"""**Tax Advice for: {question}**

### 📝 COMMON TAX TYPES

**1. Income Tax**
- **Applies to**: Salary, business, investment income
- **Standard deduction**: Varies by filing status
- **Tax rates**: Progressive brackets (10-37%)

**2. Sales Tax (VAT)**
- **Applies to**: Goods and services consumption
- **Standard rate**: Usually 5-10%
- **Exemptions**: Essential items, education

**3. Property Tax**
- **Applies to**: Real estate ownership
- **Rate**: Varies by location
- **Based on**: Assessed property value

### 💡 TAX OPTIMIZATION STRATEGIES
1. **Maximize deductions**: Track all eligible expenses
2. **Tax-advantaged accounts**: 401(k), IRA, HSA
3. **Timing**: Strategic timing of income and deductions
4. **Professional advice**: Complex situations need expert help

### ⚠️ COMPLIANCE REMINDERS
- **File on time**: Avoid penalties and interest
- **Keep records**: Maintain documentation
- **Stay informed**: Tax laws change regularly

***Tax compliance is everyone's responsibility!***"""

    def _generate_loan_advice(self, question: str, language: str) -> str:
        """Generate loan advice"""
        if language == "vi":
            return f"""**Tư vấn Vay & Quản lý Nợ cho: {question}**

### 💰 CÁC LOẠI VAY PHỔ BIẾN

**1. Vay mua nhà (Mortgage)**
- **Lãi suất**: 7-12%/năm (thay đổi)
- **Kỳ hạn**: 15-30 năm
- **Vay tối đa**: 70-80% giá trị nhà
- **Yêu cầu**: Thu nhập ổn định, lịch sử tín dụng tốt

**2. Vay mua xe**
- **Lãi suất**: 8-15%/năm
- **Kỳ hạn**: 3-7 năm
- **Vay tối đa**: 70-80% giá trị xe
- **Yêu cầu**: Hợp đồng lao động, bảo hiểm xe

**3. Vay tiêu dùng**
- **Lãi suất**: 15-30%/năm
- **Kỳ hạn**: 1-5 năm
- **Số tiền**: 10-500 triệu (tùy thuộc)
- **Yêu cầu**: Thu nhập, giấy tờ tùy thân

**4. Thẻ tín dụng**
- **Lãi suất**: 20-40%/năm
- **Ưu đãi**: Hoàn tiền, tích điểm
- **Rủi ro**: Chi tiêu quá độ, nợ xấu

### 📊 TIÊU CHÍ QUẢN TRỌNG KHI VAY
- **Thu nhập hàng tháng ≥ 3x số tiền trả nợ**
- **Lịch sử tín dụng tốt**: Không nợ xấu, thanh toán đúng hạn
- **Đủ điều kiện vay**: Đáp ứng đầy đủ yêu cầu ngân hàng
- **So sánh lãi suất**: Tìm nơi có lãi suất tốt nhất

### ⚠️ CÁCH TRÁNH NỢ XẤU
1. **Luôn trả đúng hạn**: Duy trì điểm tín dụng cao
2. **Trả nợ sớm**: Khi có khả năng, giảm lãi suất
3. **Không vay tiêu dùng không cần thiết**
4. **Đọc kỹ hợp đồng**: Hiểu rõ điều khoản, phí phạt

### 💡 CÁC PHƯƠNG PHÁC NỢ XẤU
1. **Gộp nợ**: Trả các khoản nợ lãi suất cao trước
2. **Đàm lại**: Đàm lại các khoản vay với lãi suất thấp hơn
3. **Tăng thu nhập**: Tìm việc làm thêm, kinh doanh phụ
4. **Cắt giảm chi tiêu**: Giảm chi tiêu không cần thiết

 ***Vay có trách nhiệm - trả nợ là nghĩa vụ!***"""
        else:
            return f"""**Loan & Debt Management Advice for: {question}**

### 💰 COMMON LOAN TYPES

**1. Mortgage**
- **Interest rates**: 4-8% annually
- **Terms**: 15-30 years
- **Loan-to-value**: 70-80% of property value
- **Requirements**: Stable income, good credit history

**2. Auto Loan**
- **Interest rates**: 4-10% annually
- **Terms**: 3-7 years
- **Loan-to-value**: 70-80% of car value
- **Requirements**: Employment, car insurance

**3. Personal Loan**
- **Interest rates**: 10-25% annually
- **Terms**: 1-5 years
- **Amounts**: Varies by lender and credit
- **Requirements**: Income, documentation

**4. Credit Cards**
- **Interest rates**: 18-30% annually
- **Benefits**: Rewards, purchase protection
- **Risks**: High interest, overspending

### 📊 DEBT-TO-INCOME RATIO
- **Healthy**: Below 36%
- **Maximum**: 43% (some lenders allow up to 50%)
- **Calculation**: Total monthly payments ÷ gross monthly income

### ⚠️ DEBT TRAPS TO AVOID
1. **Pay on time**: Maintain good credit score
2. **Pay extra**: When possible, reduce interest costs
3. **Avoid unnecessary borrowing**
4. **Read terms carefully**: Understand conditions, penalties

### 💡 DEBT PAYOFF STRATEGIES
1. **Debt avalanche**: Pay highest interest first
2. **Debt snowball**: Pay smallest balances first
3. **Refinance**: Lower interest rates when possible
4. **Increase income**: Side jobs, freelance work

***Borrow responsibly - repayment is an obligation!***"""

    def _generate_general_financial_advice(self, question: str, language: str) -> str:
        """Generate general financial advice"""
        if language == "vi":
            return f"""**Tư vấn Tài chính Tổng quan cho: {question}**

### 💰 NGUYÊN TẮC CƠ BẢN TÀI CHÍNH CÁ NHÂN

**1. Kiểm soát tài chính**
- **Theo dõi thu chi**: Ghi lại mọi khoản thu chi
- **Lập ngân sách**: Phân bổ thu nhập hợp lý
- **Tiết kiệm đều đặn**: Dành 10-20% thu nhập để tiết kiệm
- **Tránh nợ xấu**: Không vay tiêu dùng không cần thiết

**2. Đầu tư cho tương lai**
- **Bắt đầu sớm**: Càng sớm bắt đầu càng tốt
- **Đa dạng hóa**: Không bỏ tất cả trứng vào một nơi
- **Kiên nhẫn**: Đầu tư là cuộc đua dài
- **Học hỏi**: Luôn cập nhật kiến thức tài chính

**3. Bảo vệ bản thân và gia đình**
- **Bảo hiểm nhân thọ**: Bảo vệ người phụ thuộc
- **Bảo hiểm sức khỏe**: Chi phí y tế không ngờ tới
- **Quỹ khẩn cấp**: 3-6 tháng chi phí sinh hoạt
- **Di chúc**: Kế thừa và phân chia tài sản

### 🎯 MỤC TIÊU TÀI CHÍNH THÔNG MINH
- **25 tuổi**: Xây dựng quỹ khẩn cấp, bắt đầu đầu tư
- **30 tuổi**: Mua nhà, tăng cường đầu tư
- **35 tuổi**: Đa dạng hóa, tối ưu hưu trí
- **40 tuổi**: Rà soát lại, điều chỉnh chiến lược
- **45-50 tuổi**: Chuẩn bị nghỉ hưu
- **55+ tuổi**: Tận hưởng thành quả

### 💡 LỜI KHUYẾN QUAN TRỌNG
1. **Học không ngừng**: Đọc sách, blog về tài chính
2. **Tìm tư vấn**: Tham khảo chuyên gia khi cần
3. **Bắt đầu từ nhỏ**: Không cần số tiền lớn để bắt đầu
4. **Kiên trì**: Thành công cần thời gian và kỷ luật

 ***Tài chính cá nhân là hành trình, không phải đích đến!***"""
        else:
            return f"""**General Financial Advice for: {question}**

### 💰 PERSONAL FINANCE FUNDAMENTALS

**1. Financial Control**
- **Track everything**: Record all income and expenses
- **Budget planning**: Allocate income wisely
- **Save consistently**: Save 10-20% of income
- **Avoid bad debt**: Don't borrow unnecessarily

**2. Invest for the Future**
- **Start early**: The earlier, the better
- **Diversify**: Don't put all eggs in one basket
- **Be patient**: Investing is a long-term game
- **Keep learning**: Stay updated on financial topics

**3. Protect Yourself and Family**
- **Life insurance**: Protect dependents
- **Health insurance**: Cover unexpected medical costs
- **Emergency fund**: 3-6 months of expenses
- **Estate planning**: Will and asset distribution

### 🎯 FINANCIAL MILESTONES
- **Age 25**: Build emergency fund, start investing
- **Age 30**: Home ownership, increase investments
- **Age 35**: Diversify, focus on retirement
- **Age 40**: Review and adjust strategies
- **Age 45-50**: Prepare for retirement
- **Age 55+**: Enjoy retirement planning

### 💡 IMPORTANT PRINCIPLES
1. **Keep learning**: Read books, blogs about finance
2. **Seek advice**: Consult professionals when needed
3. **Start small**: Don't need large amounts to begin
4. **Stay consistent**: Success takes time and discipline

***Personal finance is a journey, not a destination!***"""

    async def health_check(self) -> Dict[str, Any]:
        """
        Health check for RAG engine components.

        Returns:
            Health status dict
        """
        try:
            health = {
                "status": "healthy" if self.is_initialized else "not_initialized",
                "timestamp": datetime.utcnow().isoformat(),
                "components": {}
            }

            if not self.is_initialized:
                return health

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
                health["components"]["vector_store"] = {
                    "status": "not_connected"
                }

            # Check embedder
            health["components"]["embedder"] = {
                "status": "healthy" if self.embedder and self.embedder.model else "not_loaded",
                "model": settings.EMBEDDING_MODEL_NAME,
                "dimension": settings.EMBEDDING_DIM
            }

            # Check reranker
            health["components"]["reranker"] = {
                "status": "healthy" if self.reranker and self.reranker.model else "not_loaded",
                "model": settings.RERANKER_MODEL_NAME
            }

            # Check LLM client
            health["components"]["llm_client"] = {
                "status": "healthy" if self.llm_client and self.llm_client.client else "not_initialized",
                "primary_model": settings.PRIMARY_MODEL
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
        """
        Get comprehensive engine statistics.

        Returns:
            Statistics dict
        """
        if not self.is_initialized:
            return {"status": "not_initialized"}

        stats = {
            "status": "initialized",
            "components": {
                "vector_store": "PostgreSQL + pgvector",
                "embedder": f"{settings.EMBEDDING_MODEL_NAME} (ONNX)",
                "reranker": f"{settings.RERANKER_MODEL_NAME} (ONNX)",
                "llm": settings.PRIMARY_MODEL,
                "retrieval": "Hybrid (dense + sparse + RRF + rerank)"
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
            },
            "performance_targets": {
                "retrieval_latency_ms": "< 500",
                "generation_latency_ms": "< 2000",
                "end_to_end_response_ms": "< 3000",
                "relevance_score": "> 0.8 (reranker)",
                "answer_quality": "High (GPT-4o-mini/GPT-4o)"
            }
        }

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

    async def close(self):
        """Close all connections and cleanup resources."""
        logger.info("Shutting down Production RAG Engine...")

        if self.vector_store:
            await self.vector_store.close()
            logger.info("✅ Vector store closed")

        self.is_initialized = False
        logger.info("✅ Production RAG Engine shut down")


# Global instance
production_rag_engine = ProductionRAGEngine()
