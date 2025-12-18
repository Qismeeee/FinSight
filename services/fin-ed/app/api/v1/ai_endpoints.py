"""
AI-powered endpoints for Fin-Ed RAG service.
Provides chat, classification, advice, and model status endpoints matching test_full.md.
"""

import logging
import time
from typing import Dict, Any, Optional, List

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.core.rag_engine_production import production_rag_engine
from app.schemas.education import EducationQuery

logger = logging.getLogger(__name__)

router = APIRouter()


# Request/Response Models
class ChatRequest(BaseModel):
    message: str = Field(..., description="User message")
    context: Optional[str] = Field(
        None, description="Conversation context (deprecated, use conversation_context)")
    conversation_context: Optional[List[Dict[str, str]]] = Field(
        None, description="Conversation history as list of {role, content}")
    model: Optional[str] = Field(
        "gpt-4o-mini", description="Model to use (gpt-4o-mini, gemini-1.5-flash, deepseek-chat, qwen2.5-vietnamese)")
    user_financial_context: Optional[Dict[str, Any]] = Field(
        None, description="User financial data for personalization")


class ChatResponse(BaseModel):
    response: str
    context_used: Optional[str] = None
    citations: Optional[List[Dict[str, Any]]] = None


class ClassifyRequest(BaseModel):
    text: str = Field(..., description="Text to classify")
    context: Optional[str] = Field(
        "expense_classification", description="Classification context")


class ClassifyResponse(BaseModel):
    classification: str
    confidence: float
    category: str


class AdviceRequest(BaseModel):
    user_profile: Dict[str,
                       Any] = Field(..., description="User financial profile")
    context: Optional[str] = Field(
        "budget_planning", description="Advice context")


class AdviceResponse(BaseModel):
    advice: str


class KnowledgeBaseRequest(BaseModel):
    name: str = Field(..., description="Knowledge base name")
    description: Optional[str] = Field(
        None, description="Knowledge base description")


class KnowledgeBaseResponse(BaseModel):
    knowledge_base_id: str
    status: str


class DocumentAnalysisRequest(BaseModel):
    """Request for document analysis - no character limit"""
    extracted_text: str = Field(...,
                                description="Extracted text from document (no limit)")
    filename: str = Field(..., description="Original filename")
    user_message: Optional[str] = Field(
        None, description="Optional user question about the document")
    language: str = Field("vi", description="Response language")


class DocumentAnalysisResponse(BaseModel):
    """Response for document analysis"""
    model_config = {"protected_namespaces": ()}

    analysis: str
    model_used: str
    processing_time_ms: int


@router.post("/analyze-document", response_model=DocumentAnalysisResponse)
async def analyze_document(request: DocumentAnalysisRequest):
    """
    Analyze financial document content directly with LLM.

    This endpoint bypasses RAG and uses LLM directly for document analysis.
    Designed for file uploads where extracted text can be very long.
    """
    from app.core.llm.client import llm_client

    start_time = time.time()

    try:
        # Build analysis prompt
        if request.language == "en":
            system_prompt = """You are a financial document analyst. Analyze the provided document and give a detailed report including:
1. Document type identification (receipt, bank statement, invoice, etc.)
2. Key financial information extraction (amounts, dates, parties involved)
3. Summary of transactions or financial data
4. Any notable observations or recommendations

Be thorough but concise. Format your response clearly with sections."""
        else:
            system_prompt = """Bạn là chuyên gia phân tích tài liệu tài chính. Phân tích tài liệu được cung cấp và đưa ra báo cáo chi tiết bao gồm:
1. Xác định loại tài liệu (hóa đơn, sao kê ngân hàng, biên lai, v.v.)
2. Trích xuất thông tin tài chính quan trọng (số tiền, ngày tháng, các bên liên quan)
3. Tóm tắt các giao dịch hoặc dữ liệu tài chính
4. Các nhận xét hoặc khuyến nghị đáng chú ý

Phân tích kỹ lưỡng nhưng súc tích. Định dạng phản hồi rõ ràng với các mục."""

        user_prompt = f"""Tên file: {request.filename}

{f"Câu hỏi của người dùng: {request.user_message}" if request.user_message else "Hãy phân tích tài liệu này."} === NỘI DUNG TÀI LIỆU ===
{request.extracted_text}"""

        # Generate analysis using LLM
        response = await llm_client.generate(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            language=request.language,
            max_tokens=2000
        )

        processing_time = int((time.time() - start_time) * 1000)

        return DocumentAnalysisResponse(
            analysis=response.answer,
            model_used=response.model_used,
            processing_time_ms=processing_time
        )

    except Exception as e:
        logger.error(f"Document analysis error: {e}")
        processing_time = int((time.time() - start_time) * 1000)

        error_msg = "Xin lỗi, không thể phân tích tài liệu. Vui lòng thử lại." if request.language == "vi" else "Sorry, could not analyze the document. Please try again."

        return DocumentAnalysisResponse(
            analysis=error_msg,
            model_used="none",
            processing_time_ms=processing_time
        )


@router.post("/chat", response_model=ChatResponse)
async def chat_with_ai(request: ChatRequest):
    """
    Chat with AI using production RAG engine with fallback.

    Uses: Production RAG engine for knowledge-based questions.
    Fallback: multi-model service for general conversation.
    """
    try:
        # Lazy initialization: ensure RAG engine is initialized
        if not production_rag_engine.is_initialized:
            logger.info("RAG engine not initialized, initializing now...")
            try:
                import asyncio
                await asyncio.wait_for(production_rag_engine.initialize(), timeout=60)
                logger.info(
                    "RAG engine initialized successfully via lazy init")
            except Exception as init_error:
                logger.warning(
                    f"RAG lazy init failed: {init_error}, will use fallback")

        # Try production RAG first if initialized
        if production_rag_engine.is_initialized:
            try:
                # Domain validation - check if question is financial FIRST
                try:
                    from app.core.domain import financial_classifier
                    classification = financial_classifier.classify(
                        request.message)
                except Exception as classifier_error:
                    logger.warning(
                        f"Financial classifier error, skipping domain check: {classifier_error}")
                    # Create dummy classification to continue
                    from types import SimpleNamespace
                    classification = SimpleNamespace(
                        is_financial=True, confidence=0.5, category="unknown")

                # If not financial, return helpful rejection
                if not classification.is_financial and classification.confidence > 0.6:
                    return ChatResponse(
                        response=f"Xin lỗi, tôi là chuyên gia tư vấn tài chính và chỉ có thể trả lời các câu hỏi liên quan đến tài chính cá nhân, đầu tư, tiết kiệm, bảo hiểm, thuế và các chủ đề tài chính khác. Câu hỏi của bạn về '{classification.category}' nằm ngoài phạm vi chuyên môn của tôi.\n\nNếu bạn có câu hỏi về tài chính, tôi rất sẵn lòng giúp đỡ!",
                        context_used=request.context
                    )

                # Build conversation context from history
                conv_context = None
                if request.conversation_context:
                    # Format conversation history for RAG
                    conv_context = "\n".join([
                        f"{msg.get('role', 'user')}: {msg.get('content', '')}"
                        # Last 5 messages
                        for msg in request.conversation_context[-5:]
                    ])
                elif request.context:
                    conv_context = request.context

                # Create RAG query with financial context for personalization
                query_context = {}
                if conv_context:
                    query_context["conversation_context"] = conv_context
                if request.user_financial_context:
                    query_context["user_financial_context"] = request.user_financial_context

                query = EducationQuery(
                    question=request.message,
                    context=query_context if query_context else None
                )

                # Get RAG response
                response = await production_rag_engine.query(query)

                # If we got answer (even without citations), return RAG response
                # Only skip if answer is empty or very low confidence
                if response.answer and response.answer.strip() and response.confidence_score > 0.1:
                    # Convert EducationResponse citations to ChatResponse format
                    citations_list = []
                    if response.citations:
                        for cit in response.citations:
                            citations_list.append({
                                "id": getattr(cit, "id", ""),
                                "title": getattr(cit, "title", getattr(cit, "source", "Unknown")),
                                "content": getattr(cit, "content", ""),
                                "page": getattr(cit, "page"),
                                "relevance_score": getattr(cit, "score", getattr(cit, "relevance_score", 0.0)),
                                "author": getattr(cit, "author"),
                                "source": getattr(cit, "source", getattr(cit, "title", "")),
                                "url": getattr(cit, "url"),
                                "publication_date": getattr(cit, "publication_date")
                            })

                    return ChatResponse(
                        response=response.answer,
                        context_used=request.context,
                        citations=citations_list if citations_list else None
                    )
            except Exception as rag_error:
                logger.warning(
                    f"RAG query failed, falling back to multi-model: {rag_error}")

        # Fallback to multi-model service
        from app.core.llm.providers import multi_model_service

        # Check if any LLM providers are available before attempting fallback
        available_models = multi_model_service.get_available_models()
        available_count = sum(
            1 for m in available_models.values() if m.get("available", False))

        if available_count == 0:
            # Log detailed information about why providers are unavailable
            unavailable_details = []
            for model_key, model_info in available_models.items():
                reasons = []
                if not model_info.get("available", False):
                    reasons.append("not configured")
                circuit_state = model_info.get(
                    "circuit_breaker_state", "unknown")
                if circuit_state == "open":
                    failures = model_info.get("circuit_breaker_failures", 0)
                    reasons.append(f"circuit open ({failures} failures)")
                if reasons:
                    unavailable_details.append(
                        f"{model_key}: {', '.join(reasons)}")

            logger.error(
                f"No LLM providers available for fallback. "
                f"Details: {', '.join(unavailable_details[:3])}"
            )
            return ChatResponse(
                response="Xin lỗi, hiện tại dịch vụ AI đang tạm thời không khả dụng. Vui lòng thử lại sau vài phút. "
                "Nếu vấn đề vẫn tiếp tục, vui lòng liên hệ bộ phận hỗ trợ.",
                context_used=request.context
            )

        # Domain validation - check if question is financial
        try:
            from app.core.domain import financial_classifier
            classification = financial_classifier.classify(request.message)
        except Exception as classifier_error:
            logger.warning(
                f"Financial classifier error in fallback, skipping domain check: {classifier_error}")
            # Create dummy classification to continue
            from types import SimpleNamespace
            classification = SimpleNamespace(
                is_financial=True, confidence=0.5, category="unknown")

        # If not financial, return helpful rejection
        if not classification.is_financial and classification.confidence > 0.6:
            return ChatResponse(
                response=f"Xin lỗi, tôi là chuyên gia tư vấn tài chính và chỉ có thể trả lời các câu hỏi liên quan đến tài chính cá nhân, đầu tư, tiết kiệm, bảo hiểm, thuế và các chủ đề tài chính khác. Câu hỏi của bạn về '{classification.category}' nằm ngoài phạm vi chuyên môn của tôi.\n\nNếu bạn có câu hỏi về tài chính, tôi rất sẵn lòng giúp đỡ!",
                context_used=request.context
            )

        # Build messages with proper system prompt for financial advisor
        from app.core.llm.prompts import (
            FALLBACK_SYSTEM_PROMPT_VI, FALLBACK_SYSTEM_PROMPT_EN,
            detect_language
        )

        # Detect language from user message
        language = detect_language(request.message)
        # Use fallback system prompt (not RAG prompt) since we're in fallback mode
        system_prompt = FALLBACK_SYSTEM_PROMPT_VI if language == "vi" else FALLBACK_SYSTEM_PROMPT_EN

        # Build user message with context if available
        user_content = request.message
        if request.context:
            if language == "vi":
                user_content = f"Ngữ cảnh: {request.context}\n\nCâu hỏi: {request.message}"
        else:
            user_content = f"Context: {request.context}\n\nQuestion: {request.message}"

        # Build messages with system prompt
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ]

        # Generate response using selected model with error handling
        try:
            start_time = time.time()

            response_text, model_used, token_count = await multi_model_service.generate(
                messages=messages,
                model=request.model or "gpt-4o-mini",
                max_tokens=1000,  # Increased for more complete answers
                temperature=0.7
            )

            elapsed = time.time() - start_time
            logger.info(
                f"Fallback LLM success: model={model_used}, "
                f"tokens={token_count}, time={elapsed:.2f}s"
            )

            return ChatResponse(
                response=response_text,
                context_used=request.context
            )
        except RuntimeError as e:
            error_msg = str(e)
            if "No LLM providers available" in error_msg or "All LLM providers failed" in error_msg:
                logger.error(
                    f"All LLM providers failed during fallback: {error_msg}")
                return ChatResponse(
                    response="Xin lỗi, hiện tại dịch vụ AI đang tạm thời không khả dụng. Vui lòng thử lại sau vài phút.",
                    context_used=request.context
                )
            # Log other RuntimeErrors for debugging
            logger.error(
                f"Unexpected RuntimeError in fallback: {error_msg}", exc_info=True)
            raise  # Re-raise other RuntimeErrors
        except Exception as e:
            # Catch any other unexpected errors
            logger.error(
                f"Unexpected error in fallback LLM: {e}", exc_info=True)
            return ChatResponse(
                response="Xin lỗi, đã xảy ra lỗi không mong đợi khi xử lý yêu cầu. Vui lòng thử lại sau.",
                context_used=request.context
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Chat error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process chat message: {str(e)}"
        )


@router.get("/embeddings")
async def get_embeddings():
    """
    Get embeddings statistics.

    Returns: {"embeddings_count": 1000, "model_used": "embedding-model"}
    """
    try:
        if not production_rag_engine.is_initialized:
            return {
                "embeddings_count": 0,
                "model_used": "not_initialized"
            }

        stats = await production_rag_engine.get_engine_stats()
        vector_store_stats = stats.get("vector_store", {})

        return {
            "embeddings_count": vector_store_stats.get("total_chunks", 0),
            "model_used": "all-MiniLM-L6-v2"
        }

    except Exception as e:
        logger.error(f"Embeddings stats error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve embeddings statistics"
        )


@router.post("/knowledge", response_model=KnowledgeBaseResponse)
async def create_knowledge_base(request: KnowledgeBaseRequest):
    """
    Create a new knowledge base.

    Returns: {"knowledge_base_id": "uuid", "status": "created"}
    """
    try:
        import uuid

        knowledge_base_id = str(uuid.uuid4())

        # In a full implementation, this would create a new collection
        # For now, return success response

        logger.info(
            f"Knowledge base created: {knowledge_base_id} - {request.name}")

        return KnowledgeBaseResponse(
            knowledge_base_id=knowledge_base_id,
            status="created"
        )

    except Exception as e:
        logger.error(f"Knowledge base creation error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create knowledge base"
        )


@router.get("/knowledge/search")
async def search_knowledge(q: str):
    """
    Search knowledge base.

    Returns: {"results": [{"document_id": "uuid", "relevance_score": 0.95}]}
    """
    try:
        if not production_rag_engine.is_initialized:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RAG engine not initialized"
            )

        # Create search query
        query = EducationQuery(question=q)

        # Query RAG engine
        response = await production_rag_engine.query(query)

        # Convert citations to search results
        results = [
            {
                "document_id": citation.id,
                "relevance_score": citation.relevance_score,
                "title": citation.title,
                "source": citation.source
            }
            for citation in response.citations
        ]

        return {"results": results}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Knowledge search error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to search knowledge base"
        )


@router.get("/models/status")
async def get_models_status():
    """
    Get AI model status including available models.

    Returns: {"models_loaded": true, "memory_usage": "2GB", "available_models": {...}}
    """
    try:
        import psutil
        from app.core.llm.providers import multi_model_service

        # Get memory usage
        process = psutil.Process()
        memory_info = process.memory_info()
        memory_mb = memory_info.rss / 1024 / 1024
        memory_str = f"{memory_mb:.0f}MB" if memory_mb < 1024 else f"{memory_mb/1024:.1f}GB"

        # Get available models
        available_models = multi_model_service.get_available_models()

        return {
            "models_loaded": True,
            "memory_usage": memory_str,
            "rag_engine_status": "initialized" if production_rag_engine.is_initialized else "not_initialized",
            "available_models": available_models,
            "default_model": "gpt-4o-mini"
        }

    except Exception as e:
        logger.error(f"Model status error: {e}", exc_info=True)
        # Return basic status even if psutil fails
        return {
            "models_loaded": False,
            "memory_usage": "unknown",
            "available_models": {}
        }


# Valid classification labels and their parent categories
CLASSIFICATION_LABELS = {
    "restaurant": "food",
    "groceries": "food",
    "cafe": "food",
    "transportation": "transport",
    "fuel": "transport",
    "taxi": "transport",
    "utilities": "bills",
    "rent": "bills",
    "phone": "bills",
    "entertainment": "leisure",
    "shopping": "shopping",
    "healthcare": "healthcare",
    "education": "education",
    "salary": "income",
    "investment": "finance",
    "savings": "finance",
    "other": "miscellaneous"
}

CLASSIFICATION_SYSTEM_PROMPT = """Bạn là hệ thống phân loại chi tiêu cho ứng dụng quản lý tài chính cá nhân.
Phân loại mô tả giao dịch vào MỘT trong các danh mục sau:

- restaurant: Nhà hàng, quán ăn, ăn uống bên ngoài
- groceries: Siêu thị, đi chợ, thực phẩm
- cafe: Cà phê, trà, đồ uống
- transportation: Di chuyển, xe buýt, tàu điện
- fuel: Xăng dầu, nhiên liệu
- taxi: Grab, taxi, xe ôm
- utilities: Điện, nước, gas
- rent: Tiền nhà, thuê phòng
- phone: Điện thoại, internet, 4G
- entertainment: Giải trí, phim, game
- shopping: Mua sắm, quần áo, đồ dùng
- healthcare: Y tế, thuốc, bệnh viện
- education: Học phí, sách vở, khóa học
- salary: Lương, thu nhập
- investment: Đầu tư, chứng khoán
- savings: Tiết kiệm
- other: Khác (khi không rõ ràng)

Trả về JSON với format:
{"classification": "<label>", "category": "<parent_category>", "confidence": <0.0-1.0>}

Nếu không chắc chắn, dùng "other" với confidence thấp (< 0.5)."""


@router.post("/classify", response_model=ClassifyResponse)
async def classify_text(request: ClassifyRequest):
    """
    Classify text/expense using LLM-based AI classification.

    Uses LLM to understand the semantic meaning of the transaction description,
    not just keyword matching. Supports Vietnamese and English.

    Returns: {"classification": "restaurant", "confidence": 0.92, "category": "food"}
    """
    import json
    from app.core.llm.client import llm_client

    try:
        user_prompt = f"Mô tả giao dịch: {request.text}"
        if request.context and request.context != "expense_classification":
            user_prompt += f"\nNgữ cảnh: {request.context}"

        response = await llm_client.generate(
            messages=[
                {"role": "system", "content": CLASSIFICATION_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            language="vi",
            max_tokens=150
        )

        try:
            raw_answer = response.answer.strip()
            if raw_answer.startswith("```"):
                raw_answer = raw_answer.split("```")[1]
                if raw_answer.startswith("json"):
                    raw_answer = raw_answer[4:]

            parsed = json.loads(raw_answer)

            classification = str(parsed.get("classification", "other")).lower()
            if classification not in CLASSIFICATION_LABELS:
                classification = "other"

            category = CLASSIFICATION_LABELS.get(
                classification, "miscellaneous")

            confidence = float(parsed.get("confidence", 0.5))
            confidence = max(0.0, min(1.0, confidence))

        except (json.JSONDecodeError, ValueError, KeyError) as parse_error:
            logger.warning(
                f"LLM classification parse error: {parse_error}, raw: {response.answer[:200]}")
            classification = "other"
            category = "miscellaneous"
            confidence = 0.3

        logger.info(
            f"Classified '{request.text[:50]}' → {classification} ({confidence:.2f})")

        return ClassifyResponse(
            classification=classification,
            confidence=confidence,
            category=category
        )

    except Exception as e:
        logger.error(f"Classification error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to classify text"
        )


def _summarize_user_profile(profile: Dict[str, Any]) -> str:
    """
    Convert user profile dict to a readable summary for LLM/RAG context.
    Handles common financial profile fields.
    """
    parts = []

    field_labels = {
        "income": "Thu nhập",
        "expenses": "Chi tiêu",
        "savings": "Tiết kiệm",
        "debt": "Nợ",
        "age": "Tuổi",
        "dependents": "Người phụ thuộc",
        "goals": "Mục tiêu tài chính",
        "risk_tolerance": "Mức chấp nhận rủi ro",
        "monthly_income": "Thu nhập tháng",
        "monthly_expenses": "Chi tiêu tháng",
        "investment": "Đầu tư hiện tại",
        "occupation": "Nghề nghiệp"
    }

    for key, value in profile.items():
        if value is not None and value != "" and value != "unknown":
            label = field_labels.get(key, key)
            if isinstance(value, (int, float)):
                parts.append(f"{label}: {value:,.0f} VND" if key in [
                             "income", "expenses", "savings", "debt", "monthly_income", "monthly_expenses", "investment"] else f"{label}: {value}")
            elif isinstance(value, list):
                parts.append(f"{label}: {', '.join(str(v) for v in value)}")
            else:
                parts.append(f"{label}: {value}")

    return "; ".join(parts) if parts else "Không có thông tin hồ sơ"


ADVICE_SYSTEM_PROMPT = """Bạn là chuyên gia tư vấn tài chính cá nhân Việt Nam.
Dựa trên hồ sơ người dùng, đưa ra lời khuyên tài chính cụ thể, thực tế và phù hợp với hoàn cảnh.

Nguyên tắc:
1. Luôn ưu tiên an toàn tài chính (quỹ khẩn cấp 3-6 tháng chi tiêu)
2. Khuyến khích tiết kiệm ít nhất 20% thu nhập
3. Cảnh báo về nợ xấu và tư vấn trả nợ lãi suất cao trước
4. Đề xuất đầu tư phù hợp với mức độ chấp nhận rủi ro
5. Lời khuyên phải cụ thể với con số, không chung chung

Trả lời bằng tiếng Việt, ngắn gọn và thực tế."""


@router.post("/advice", response_model=AdviceResponse)
async def generate_financial_advice(request: AdviceRequest):
    """
    Generate personalized financial advice based on user profile.

    Uses full user profile data (income, expenses, savings, debt, goals, etc.)
    to provide tailored recommendations.

    Returns: {"advice": "Personalized financial recommendations"}
    """
    from app.core.llm.client import llm_client

    try:
        profile_summary = _summarize_user_profile(request.user_profile)
        context_label = request.context or "budget_planning"

        context_descriptions = {
            "budget_planning": "lập ngân sách và phân bổ chi tiêu",
            "savings": "tiết kiệm và tích lũy",
            "investment": "đầu tư và sinh lời",
            "debt_management": "quản lý và trả nợ",
            "retirement": "chuẩn bị hưu trí",
            "emergency_fund": "xây dựng quỹ khẩn cấp"
        }
        context_desc = context_descriptions.get(context_label, context_label)

        if production_rag_engine.is_initialized:
            question = f"Tư vấn về {context_desc} cho người có hồ sơ: {profile_summary}"

            query = EducationQuery(
                question=question,
                context={
                    "advice_context": context_label,
                    "user_profile": request.user_profile,
                    "profile_summary": profile_summary
                }
            )

            response = await production_rag_engine.query(query)

            if response.answer and response.confidence_score > 0.3:
                return AdviceResponse(advice=response.answer)

        user_prompt = f"""Hồ sơ người dùng: {profile_summary}

Ngữ cảnh tư vấn: {context_desc}

Hãy đưa ra 3-5 lời khuyên tài chính cụ thể, có thể thực hiện ngay."""

        response = await llm_client.generate(
            messages=[
                {"role": "system", "content": ADVICE_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            language="vi",
            max_tokens=800
        )

        return AdviceResponse(advice=response.answer)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Advice generation error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate financial advice"
        )
