"""
Production-grade RAG Service for Financial Education.
Integrates hybrid retrieval + LLM generation with personalization and bilingual support.
"""

import logging
import time
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta, timezone
import uuid

from app.core.config import settings

from app.core.retrieval.hybrid_retriever import HybridRetriever
from app.core.llm.client import LLMClient
from app.core.llm.prompts import (
    build_rag_prompt,
    build_no_context_response,
    build_personalization_context,
    detect_language
)
from app.core.prompts.personalization import (
    UserContext,
    PersonalizedPromptBuilder,
    AgeGroup,
    InvestmentExperience,
    RiskTolerance,
    FinancialGoal
)
from app.schemas.education import EducationQuery, EducationResponse, Citation

logger = logging.getLogger(__name__)


class RAGService:
    """
    Production RAG service combining hybrid retrieval and LLM generation.

    Features:
    - Personalized responses based on user profile
    - Bilingual support (Vietnamese/English)
    - Query complexity detection
    - Confidence-based response adjustment

    Pipeline:
    1. Query analysis and complexity detection
    2. Language detection (if not specified)
    3. User context extraction for personalization
    4. Hybrid retrieval (dense + sparse + reranking)
    5. Context construction with source tracking
    6. LLM answer generation with personalization
    7. Citation extraction and relevance scoring
    """

    def __init__(
        self,
        retriever: HybridRetriever,
        llm_client: LLMClient,
        top_k: int = 8,
        max_context_chars: int = 6000
    ):
        """
        Initialize RAG service.

        Args:
            retriever: HybridRetriever instance
            llm_client: LLMClient instance
            top_k: Number of chunks to retrieve
            max_context_chars: Maximum context length for LLM
        """
        self.retriever = retriever
        self.llm_client = llm_client
        self.top_k = top_k
        self.max_context_chars = max_context_chars

        logger.info(
            f"RAGService initialized: top_k={top_k}, "
            f"max_context_chars={max_context_chars}"
        )

    async def query(
        self,
        query: EducationQuery,
        stream: bool = False
    ) -> EducationResponse:
        """
        Process a query through the RAG pipeline with personalization.

        Args:
            query: User's education query (includes user_id, language, context)
            stream: Whether to stream the response (not implemented)

        Returns:
            EducationResponse with answer, citations, and metadata
        """
        start_time = time.time()
        request_id = str(uuid.uuid4())

        logger.info(
            f"[{request_id}] RAG query started: '{query.question[:100]}...'"
        )

        try:
            # Step 1: Detect language if not provided
            if not query.language:
                query.language = detect_language(query.question)
                logger.info(
                    f"[{request_id}] Detected language: {query.language}")

            # Step 2: Analyze query complexity
            complexity = self._detect_complexity(query.question)
            logger.info(f"[{request_id}] Query complexity: {complexity}")

            # Step 3: Detect news time filter
            news_filter = self._detect_news_time_filter(
                query.question, query.language)

            # Step 4: Build user context for personalization
            user_context = self._build_user_context(query)
            if user_context:
                logger.info(
                    f"[{request_id}] User context built for: {user_context.name}")

            # Step 5: Hybrid retrieval
            retrieval_start = time.time()
            results = await self.retriever.retrieve(
                query=query.question,
                top_k=query.top_k or self.top_k,
                filters=news_filter
            )
            retrieval_time = time.time() - retrieval_start

            logger.info(
                f"[{request_id}] Retrieved {len(results)} chunks "
                f"in {retrieval_time*1000:.0f}ms"
            )

            # Step 6: Check if we have results
            if not results:
                logger.warning(f"[{request_id}] No results found")
                return self._build_no_context_response(query, start_time)

            # Step 7: Build context and calculate confidence
            context, citations, confidence = self._build_context_and_citations(
                results, request_id
            )

            logger.info(
                f"[{request_id}] Context built: {len(context)} chars, "
                f"confidence={confidence:.3f}"
            )

            # Step 8: Generate answer with LLM and personalization
            generation_start = time.time()
            answer = await self._generate_answer(
                query=query,
                context=context,
                confidence=confidence,
                complexity=complexity,
                user_context=user_context,
                request_id=request_id
            )
            generation_time = time.time() - generation_start

            logger.info(
                f"[{request_id}] Answer generated in {generation_time*1000:.0f}ms"
            )

            # Step 9: Generate related topics
            related_topics = self._generate_related_topics(
                query.question, results, query.language
            )

            # Step 10: Build response
            total_time = time.time() - start_time
            response = EducationResponse(
                answer=answer,
                citations=citations,
                confidence_score=round(confidence, 3),
                related_topics=related_topics,
                session_id=query.session_id or str(uuid.uuid4()),
                response_time_ms=int(total_time * 1000),
                model_used=self.llm_client.model_used if hasattr(
                    self.llm_client, 'model_used') else "gpt-4o-mini",
                retrieval_stats={
                    "chunks_retrieved": len(results),
                    "retrieval_time_ms": int(retrieval_time * 1000),
                    "generation_time_ms": int(generation_time * 1000),
                    "complexity": complexity,
                    "language": query.language,
                    "personalized": user_context is not None,
                    "top_rerank_score": max(r.get("rerank_score", 0) for r in results) if results else 0
                }
            )

            logger.info(
                f"[{request_id}] RAG query completed in {total_time*1000:.0f}ms "
                f"(retrieval={retrieval_time*1000:.0f}ms, "
                f"generation={generation_time*1000:.0f}ms)"
            )

            return response

        except Exception as e:
            logger.error(
                f"[{request_id}] RAG query failed: {e}", exc_info=True)
            raise

    def _build_user_context(self, query: EducationQuery) -> Optional[UserContext]:
        """
        Build UserContext from query for personalization.

        Args:
            query: Education query with context

        Returns:
            UserContext if user info is available, None otherwise
        """
        if not query.user_id:
            return None

        raw = (query.context or {}).get("user_profile") or query.context or {}
        if not raw:
            return None

        # Skip if raw is financial context dict (has income/spending keys)
        # Financial context is handled separately in prompt building
        if isinstance(raw, dict) and ("income" in raw or "spending" in raw):
            return None

        try:
            def map_enum(enum_cls, value, default):
                if not value:
                    return default
                if isinstance(value, enum_cls):
                    return value
                for member in enum_cls:
                    if value == member.value or value == member.name:
                        return member
                return default

            age_group = map_enum(AgeGroup, raw.get(
                "age_group"), AgeGroup.ADULT)
            exp = map_enum(InvestmentExperience, raw.get(
                "experience"), InvestmentExperience.BEGINNER)
            risk = map_enum(RiskTolerance, raw.get(
                "risk_tolerance"), RiskTolerance.MODERATE)

            goals_raw = raw.get("goals") or []
            goals: List[FinancialGoal] = []
            for g in goals_raw:
                mapped = map_enum(FinancialGoal, g, None)
                if mapped:
                    goals.append(mapped)

            return UserContext(
                user_id=str(query.user_id),
                name=raw.get(
                    "name") or "Bạn" if query.language == "vi" else "User",
                age_group=age_group,
                experience=exp,
                risk_tolerance=risk,
                goals=goals,
                monthly_income=raw.get("monthly_income"),
                current_savings=raw.get("current_savings"),
                location=raw.get("location") or "Việt Nam",
                preferences=raw.get("preferences") or {},
                history=raw.get("history") or [],
            )
        except Exception as e:
            logger.warning(f"Failed to build UserContext: {e}")
            return None

    def _detect_news_time_filter(
        self,
        question: str,
        language: str = "vi",
    ) -> Optional[Dict[str, Any]]:
        """
        Detect if the user is asking for recent/latest news and return
        a time filter for retrieval.

        Returns:
            Dict with keys like published_at_gte, or None if no time filter needed.
        """
        question_lower = question.lower()

        news_keywords_vi = ["tin tức", "tin",
                            "bản tin", "thị trường", "chứng khoán"]
        news_keywords_en = ["news", "update", "market"]

        time_keywords_vi = {
            "hôm nay": "today",
            "tuần này": "this_week",
            "tháng này": "this_month",
            "mới nhất": "latest",
            "mới": "latest",
            "gần đây": "latest",
        }
        time_keywords_en = {
            "today": "today",
            "this week": "this_week",
            "this month": "this_month",
            "latest": "latest",
            "recent": "latest",
        }

        has_news_intent = any(
            kw in question_lower for kw in news_keywords_vi + news_keywords_en)

        detected_time_type: Optional[str] = None
        all_time_keywords = {**time_keywords_vi, **time_keywords_en}
        for keyword, time_type in all_time_keywords.items():
            if keyword in question_lower:
                detected_time_type = time_type
                break

        if not has_news_intent or not detected_time_type:
            return None

        now = datetime.now(timezone.utc)

        if detected_time_type == "today":
            start_of_day = now.replace(
                hour=0, minute=0, second=0, microsecond=0)
            published_at_gte = start_of_day
        elif detected_time_type == "this_week":
            start_of_week = now - timedelta(days=now.weekday())
            start_of_week = start_of_week.replace(
                hour=0, minute=0, second=0, microsecond=0)
            published_at_gte = start_of_week
        elif detected_time_type == "this_month":
            start_of_month = now.replace(
                day=1, hour=0, minute=0, second=0, microsecond=0)
            published_at_gte = start_of_month
        else:
            published_at_gte = now - timedelta(days=settings.NEWS_RECENT_DAYS)

        logger.info(
            f"News time filter detected: type={detected_time_type}, "
            f"published_at_gte={published_at_gte.isoformat()}"
        )

        return {
            "published_at_gte": published_at_gte,
            "source_type": "news",
        }

    def _detect_complexity(self, question: str) -> str:
        """
        Detect query complexity based on keywords and structure.

        Args:
            question: User's question

        Returns:
            "normal" or "high"
        """
        question_lower = question.lower()

        high_complexity_indicators = [
            # Vietnamese
            "so sánh", "khác nhau", "ưu nhược điểm", "phân tích",
            "đánh giá", "lựa chọn nào tốt hơn", "khi nào nên", "chiến lược",
            "so với", "giữa", "hay là",
            # English
            "compare", "analyze", "evaluate", "versus", "vs",
            "better", "best", "should i", "how to choose",
            "difference between", "pros and cons", "strategy"
        ]

        multi_part_indicators = [" và ", " hoặc ",
                                 " hay ", "?", " cũng như ", " and ", " or "]

        if any(indicator in question_lower for indicator in high_complexity_indicators):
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
        """
        Build LLM context and extract citations from retrieval results.

        Args:
            results: List of retrieval result dicts
            request_id: Request ID for logging

        Returns:
            Tuple of (context_str, citations_list, confidence_score)
        """
        context_parts = []
        citations = []
        total_chars = 0
        rerank_scores = []

        for idx, result in enumerate(results):
            if total_chars >= self.max_context_chars:
                logger.info(
                    f"[{request_id}] Context limit reached at {idx} chunks"
                )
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

            doc_title = result.get("title") or metadata.get(
                "title", "Unknown Document")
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

            # Build document URL - use external_id for API endpoint
            external_id = result.get(
                "external_id") or metadata.get("external_id")
            file_path = metadata.get(
                "file_path") or metadata.get("source_path")

            # Determine URL based on external_id type
            doc_url = None
            if external_id:
                # Clean external_id - if it's a file path, use just the filename
                if "/" in str(external_id) or "\\" in str(external_id):
                    # Extract filename from path for display, no clickable URL
                    import os
                    clean_id = os.path.basename(str(external_id)).replace(
                        ".pdf", "").replace(".txt", "")
                    doc_url = None  # Local files don't have download URL
                elif external_id.startswith("news_"):
                    # News articles - link to original source if available
                    original_url = metadata.get(
                        "url") or metadata.get("source_url")
                    doc_url = original_url  # Use original news URL
                else:
                    # Knowledge base documents - use API endpoint
                    doc_url = f"/api/v1/knowledge/documents/{external_id}"

            citation = Citation(
                id=str(idx + 1),
                title=doc_title,
                content=chunk_text[:500] +
                "..." if len(chunk_text) > 500 else chunk_text,
                page=page_num,
                score=round(rerank_score, 3),
                author=metadata.get("author", "Tài liệu giáo dục tài chính"),
                source=doc_title,
                url=doc_url
            )
            citations.append(citation)

        context = "\n".join(context_parts)
        confidence = self._calculate_confidence(rerank_scores)

        return context, citations, confidence

    def _calculate_confidence(self, rerank_scores: List[float]) -> float:
        """
        Calculate overall confidence score from rerank scores.

        Args:
            rerank_scores: List of reranker scores

        Returns:
            Confidence score between 0 and 1
        """
        if not rerank_scores:
            return 0.1

        avg_score = sum(rerank_scores) / len(rerank_scores)
        max_score = max(rerank_scores)

        confidence = (avg_score * 0.4) + (max_score * 0.6)
        confidence = min(0.95, max(0.1, confidence))

        return confidence

    async def _generate_answer(
        self,
        query: EducationQuery,
        context: str,
        confidence: float,
        complexity: str,
        user_context: Optional[UserContext],
        request_id: str
    ) -> str:
        """
        Generate answer using LLM with personalization and bilingual support.

        Args:
            query: Original education query
            context: Retrieved context
            confidence: Retrieval confidence
            complexity: Query complexity
            user_context: User context for personalization
            request_id: Request ID for logging

        Returns:
            Generated answer string
        """
        question = query.question
        language = query.language or "vi"

        if not context.strip():
            return build_no_context_response(language=language, question=question)

        # Build personalization context if available
        personalization_context = None
        if user_context:
            try:
                builder = PersonalizedPromptBuilder(user_context=user_context)
                personalization_context = builder.build_personalization_block()
                logger.info(
                    f"[{request_id}] Personalization applied for user: {user_context.user_id}")
            except Exception as e:
                logger.warning(f"[{request_id}] Personalization failed: {e}")

        # Get financial context from query context (if provided)
        financial_context_data = (query.context or {}).get(
            "user_financial_context")
        financial_context_str = None
        if financial_context_data:
            try:
                from app.services.financial_context import format_financial_context_for_ai
                financial_context_str = format_financial_context_for_ai(
                    financial_context_data, language
                )
                logger.info(
                    f"[{request_id}] Financial context available for personalization")
            except Exception as e:
                logger.warning(
                    f"[{request_id}] Failed to format financial context: {e}")

        # Build prompts with bilingual support
        # Add financial context to system prompt (not user prompt) so it's used for personalization AFTER answering
        combined_personalization = None
        if personalization_context or financial_context_str:
            parts = []
            if personalization_context:
                parts.append(personalization_context)
            if financial_context_str:
                # Add instruction to use financial context AFTER answering the question
                if language == "vi":
                    parts.append(
                        f"\n\n⚠️ LƯU Ý QUAN TRỌNG: Thông tin tài chính dưới đây chỉ dùng để CÁ NHÂN HÓA lời khuyên SAU KHI đã trả lời đầy đủ câu hỏi:\n{financial_context_str}")
                else:
                    parts.append(
                        f"\n\n⚠️ IMPORTANT: The financial information below should ONLY be used to PERSONALIZE advice AFTER fully answering the question:\n{financial_context_str}")
            combined_personalization = "\n".join(parts)

        system_prompt, user_prompt = build_rag_prompt(
            question=question,
            context=context,
            confidence=confidence,
            complexity=complexity,
            language=language,
            user_profile_context=combined_personalization
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        # Increase max_tokens for complex queries to prevent truncation
        max_tokens = None
        if complexity == "high":
            max_tokens = 4000  # More tokens for complex analysis
        elif confidence < 0.5:
            # More tokens when confidence is low (may need more explanation)
            max_tokens = 2500

        llm_response = await self.llm_client.generate(
            messages=messages,
            stream=False,
            confidence=confidence,
            complexity=complexity,
            max_tokens=max_tokens
        )

        if not llm_response.success:
            logger.error(
                f"[{request_id}] LLM generation failed: {llm_response.error}"
            )
            return build_no_context_response(language=language, question=question)

        logger.info(
            f"[{request_id}] LLM response: model={llm_response.model_used}, "
            f"tokens={llm_response.tokens_used}, "
            f"latency={llm_response.latency_ms:.0f}ms"
        )

        return llm_response.answer

    def _generate_related_topics(
        self,
        question: str,
        results: List[Dict],
        language: str = "vi"
    ) -> List[str]:
        """
        Generate related topics from question and retrieval results.

        Args:
            question: User's question
            results: Retrieval results
            language: Language code for topic suggestions

        Returns:
            List of related topic strings
        """
        topics_map_vi = {
            "tiết kiệm": ["đầu tư", "ngân sách", "quỹ khẩn cấp"],
            "đầu tư": ["chứng khoán", "quỹ đầu tư", "đa dạng hóa danh mục"],
            "nghỉ hưu": ["bảo hiểm hưu trí", "quỹ hưu trí", "kế hoạch tài chính dài hạn"],
            "vay": ["lãi suất", "tín dụng", "kế hoạch trả nợ"],
            "ngân sách": ["chi tiêu", "tiết kiệm", "theo dõi tài chính"],
            "thuế": ["khấu trừ thuế", "kế hoạch thuế", "tài khoản ưu đãi thuế"],
            "bảo hiểm": ["bảo hiểm nhân thọ", "bảo hiểm y tế", "quản lý rủi ro"],
            "tín dụng": ["điểm tín dụng", "thẻ tín dụng", "vay tín chấp"],
        }

        topics_map_en = {
            "saving": ["investment", "budget", "emergency fund"],
            "invest": ["stocks", "mutual funds", "portfolio diversification"],
            "retire": ["pension", "retirement fund", "long-term planning"],
            "loan": ["interest rate", "credit", "debt repayment"],
            "budget": ["spending", "saving", "expense tracking"],
            "tax": ["tax deduction", "tax planning", "tax-advantaged accounts"],
            "insurance": ["life insurance", "health insurance", "risk management"],
            "credit": ["credit score", "credit card", "personal loan"],
        }

        topics_map = topics_map_en if language == "en" else topics_map_vi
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
                topics = metadata.get("topics", []) if isinstance(
                    metadata, dict) else []
                if topics:
                    related.extend(topics[:1])

        related = list(dict.fromkeys(related))[:4]

        return related

    def _build_no_context_response(
        self,
        query: EducationQuery,
        start_time: float
    ) -> EducationResponse:
        """
        Build response when no context is found.

        Args:
            query: Original query
            start_time: Query start time

        Returns:
            EducationResponse with no-context message
        """
        total_time = time.time() - start_time
        language = query.language or "vi"

        # Language-specific related topics
        if language == "en":
            related_topics = [
                "saving money",
                "basic investing",
                "budgeting",
                "debt management"
            ]
        else:
            related_topics = [
                "tiết kiệm tiền",
                "đầu tư cơ bản",
                "lập ngân sách",
                "quản lý nợ"
            ]

        return EducationResponse(
            answer=build_no_context_response(
                language=language, question=query.question),
            citations=[],
            confidence_score=0.0,
            related_topics=related_topics,
            session_id=query.session_id or str(uuid.uuid4()),
            response_time_ms=int(total_time * 1000),
            model_used="none",
            retrieval_stats={
                "chunks_retrieved": 0,
                "retrieval_time_ms": 0,
                "generation_time_ms": 0,
                "complexity": "normal",
                "language": language,
                "personalized": False,
                "top_rerank_score": 0
            }
        )
