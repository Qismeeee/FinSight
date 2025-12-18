"""
Financial Advisor Agent.

Provides personalized financial advice using RAG and user profile context.
Builds tailored responses based on user's financial situation and goals.
"""

import logging
from typing import Any, Dict, List, Optional

from app.agents.base_agent import BaseAgent
from app.agents.schemas import AgentState, AdvisorResult, Message, StructuredFinancialData
from app.core.rag_engine_production import ProductionRAGEngine, production_rag_engine
from app.core.llm.client import LLMClient, llm_client
from app.core.llm.prompts import build_user_financial_context
from app.services.profile_service import EnrichedUserProfile
from app.schemas.education import EducationQuery
from app.core.config import settings

logger = logging.getLogger(__name__)


class PersonalizedPromptBuilder:
    """Builds personalized prompts based on user profile and context."""

    @staticmethod
    def build_system_prompt(
        profile: Optional[EnrichedUserProfile],
        language: str = "vi"
    ) -> str:
        """
        Build personalized system prompt.

        Args:
            profile: User's enriched profile
            language: Response language

        Returns:
            Personalized system prompt
        """
        if language == "vi":
            base_prompt = """Bạn là chuyên gia tư vấn tài chính cá nhân hàng đầu Việt Nam.

## Nguyên tắc Tư vấn:
1. Đưa ra lời khuyên thực tế, có thể áp dụng ngay
2. Cân nhắc hoàn cảnh cụ thể của người dùng
3. Cảnh báo về rủi ro khi cần thiết
4. Sử dụng ngôn ngữ dễ hiểu, tránh thuật ngữ phức tạp"""
        else:
            base_prompt = """You are a top-tier personal financial advisor.

## Advisory Principles:
1. Provide practical, actionable advice
2. Consider the user's specific circumstances
3. Warn about risks when necessary
4. Use clear language, avoid complex jargon"""

        if profile:
            context_parts = []

            if profile.name:
                context_parts.append(
                    f"Tên người dùng: {profile.name}" if language == "vi" else f"User name: {profile.name}")

            if profile.age_group and profile.age_group != "unknown":
                age_labels = {
                    "young_adult": "thanh niên (18-22 tuổi)" if language == "vi" else "young adult (18-22)",
                    "adult": "trưởng thành (23-34 tuổi)" if language == "vi" else "adult (23-34)",
                    "middle_aged": "trung niên (35-54 tuổi)" if language == "vi" else "middle-aged (35-54)",
                    "senior": "cao tuổi (55+ tuổi)" if language == "vi" else "senior (55+)"
                }
                context_parts.append(f"Độ tuổi: {age_labels.get(profile.age_group, profile.age_group)}" if language ==
                                     "vi" else f"Age group: {age_labels.get(profile.age_group, profile.age_group)}")

            if profile.monthly_income_estimate > 0:
                income = profile.monthly_income_estimate
                if language == "vi":
                    context_parts.append(
                        f"Thu nhập hàng tháng ước tính: {income:,.0f} VNĐ")
                else:
                    context_parts.append(
                        f"Estimated monthly income: {income:,.0f} VND")

            if profile.avg_monthly_expense > 0:
                expense = profile.avg_monthly_expense
                if language == "vi":
                    context_parts.append(
                        f"Chi tiêu trung bình hàng tháng: {expense:,.0f} VNĐ")
                else:
                    context_parts.append(
                        f"Average monthly expense: {expense:,.0f} VND")

            if profile.risk_tolerance and profile.risk_tolerance != "medium":
                risk_labels = {
                    "low": "thấp (bảo thủ)" if language == "vi" else "low (conservative)",
                    "high": "cao (mạo hiểm)" if language == "vi" else "high (aggressive)"
                }
                context_parts.append(f"Khẩu vị rủi ro: {risk_labels.get(profile.risk_tolerance, profile.risk_tolerance)}" if language ==
                                     "vi" else f"Risk tolerance: {risk_labels.get(profile.risk_tolerance, profile.risk_tolerance)}")

            if profile.investment_experience and profile.investment_experience != "beginner":
                exp_labels = {
                    "intermediate": "trung bình" if language == "vi" else "intermediate",
                    "advanced": "có kinh nghiệm" if language == "vi" else "experienced"
                }
                context_parts.append(f"Kinh nghiệm đầu tư: {exp_labels.get(profile.investment_experience, profile.investment_experience)}" if language ==
                                     "vi" else f"Investment experience: {exp_labels.get(profile.investment_experience, profile.investment_experience)}")

            if profile.financial_goals:
                goals = ", ".join(profile.financial_goals[:3])
                context_parts.append(
                    f"Mục tiêu tài chính: {goals}" if language == "vi" else f"Financial goals: {goals}")

            if context_parts:
                if language == "vi":
                    base_prompt += f"\n\n## Thông tin Người dùng:\n" + \
                        "\n".join(f"- {p}" for p in context_parts)
                    base_prompt += "\n\nHãy điều chỉnh lời khuyên phù hợp với hoàn cảnh của người dùng."
                else:
                    base_prompt += f"\n\n## User Information:\n" + \
                        "\n".join(f"- {p}" for p in context_parts)
                    base_prompt += "\n\nTailor your advice to the user's circumstances."

        return base_prompt

    @staticmethod
    def build_context_prompt(
        budget_context: Optional[Dict[str, Any]],
        conversation_history: List[Message],
        language: str = "vi"
    ) -> str:
        """
        Build context from budget data and conversation history.

        Args:
            budget_context: Budget analysis results
            conversation_history: Recent conversation
            language: Response language

        Returns:
            Context string for the prompt
        """
        context_parts = []

        if budget_context:
            structured_data = budget_context.get("structured_data")
            if structured_data:
                financial_context = build_user_financial_context(
                    structured_data, language)
                context_parts.append(financial_context)
            else:
                if language == "vi":
                    context_parts.append("## Dữ liệu Ngân sách Gần đây:")
                else:
                    context_parts.append("## Recent Budget Data:")

                if budget_context.get("summary_text"):
                    context_parts.append(budget_context["summary_text"])

                if budget_context.get("rows"):
                    rows = budget_context["rows"][:5]
                    for row in rows:
                        formatted = ", ".join(
                            f"{k}: {v}" for k, v in row.items() if v is not None)
                        context_parts.append(f"  - {formatted}")

        if conversation_history and len(conversation_history) > 0:
            recent = conversation_history[-4:]
            if language == "vi":
                context_parts.append("\n## Lịch sử Hội thoại Gần đây:")
            else:
                context_parts.append("\n## Recent Conversation History:")

            for msg in recent:
                role_label = "Người dùng" if msg.role == "user" else "Trợ lý"
                if language != "vi":
                    role_label = "User" if msg.role == "user" else "Assistant"
                content = msg.content[:200] + \
                    "..." if len(msg.content) > 200 else msg.content
                context_parts.append(f"  {role_label}: {content}")

        return "\n".join(context_parts) if context_parts else ""


class FinancialAdvisorAgent(BaseAgent):
    """
    Agent for providing personalized financial advice.

    Uses RAG for knowledge retrieval and personalizes responses
    based on user profile and budget context.
    """

    def __init__(
        self,
        rag_engine: Optional[ProductionRAGEngine] = None,
        llm: Optional[LLMClient] = None
    ):
        """
        Initialize Financial Advisor Agent.

        Args:
            rag_engine: RAG engine for knowledge retrieval
            llm: LLM client for response generation
        """
        super().__init__(name="FinancialAdvisorAgent")
        self.rag_engine = rag_engine or production_rag_engine
        self.llm = llm or llm_client
        self.prompt_builder = PersonalizedPromptBuilder()

    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process financial advice request.

        Args:
            state: Agent state dict or AgentState object

        Returns:
            Updated state with advisor_result
        """
        if isinstance(state, AgentState):
            agent_state = state
        else:
            return await self._process_dict_state(state)

        self.logger.info(
            f"Processing advice request for user {agent_state.user_id}")

        try:
            result = await self._generate_advice(
                user_id=agent_state.user_id,
                session_id=agent_state.session_id,
                message=agent_state.message,
                language=agent_state.language,
                profile=agent_state.profile,
                budget_result=agent_state.budget_result,
                conversation_history=agent_state.conversation_history
            )

            new_state = agent_state.with_advisor_result(result)
            new_state.current_agent = self.name

            if agent_state.intent.requires_report:
                new_state.next_agent = "ReportGeneratorAgent"
            else:
                new_state.next_agent = None

            return new_state.to_dict()

        except Exception as e:
            self.logger.error(f"Advice generation failed: {e}", exc_info=True)
            return agent_state.with_error(str(e)).to_dict()

    async def _process_dict_state(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Process when state is a plain dict (backward compatibility)."""
        user_id = state.get("user_id", "")
        session_id = state.get("session_id", "")
        message = state.get("message", "")
        language = state.get("language", "vi")
        profile_data = state.get("profile")
        budget_result = state.get("budget_result")
        history_data = state.get("conversation_history", [])
        intent = state.get("intent", {})

        profile = None
        if profile_data:
            if isinstance(profile_data, dict):
                from app.services.profile_service import EnrichedUserProfile
                profile = EnrichedUserProfile.from_dict(profile_data)
            else:
                profile = profile_data

        history = []
        for msg in history_data:
            if isinstance(msg, dict):
                history.append(Message.from_dict(msg))
            else:
                history.append(msg)

        try:
            result = await self._generate_advice(
                user_id=user_id,
                session_id=session_id,
                message=message,
                language=language,
                profile=profile,
                budget_result=budget_result,
                conversation_history=history
            )

            return {
                **state,
                "advisor_result": result.to_dict(),
                "current_agent": self.name,
                "next_agent": None  # Coordinator decides routing
            }

        except Exception as e:
            self.logger.error(f"Advice generation failed: {e}", exc_info=True)
            return {
                **state,
                "error": str(e),
                "current_agent": self.name,
                "next_agent": None
            }

    async def _generate_advice(
        self,
        user_id: str,
        session_id: str,
        message: str,
        language: str,
        profile: Optional[EnrichedUserProfile],
        budget_result: Optional[Any],
        conversation_history: List[Message]
    ) -> AdvisorResult:
        """
        Generate personalized financial advice.

        Args:
            user_id: User ID
            session_id: Session ID
            message: User's question
            language: Response language
            profile: User's enriched profile
            budget_result: Budget analysis results
            conversation_history: Conversation history

        Returns:
            AdvisorResult with answer and citations
        """
        citations = []
        retrieval_stats = {}
        personalized = profile is not None

        if self.rag_engine and self.rag_engine.is_initialized:
            try:
                query = EducationQuery(
                    question=message,
                    session_id=session_id,
                    language=language
                )

                rag_response = await self.rag_engine.query(query)

                if rag_response.confidence_score > 0.7:
                    answer = self._enhance_with_personalization(
                        rag_response.answer,
                        profile,
                        budget_result,
                        language
                    )

                    citations = rag_response.citations or []
                    retrieval_stats = rag_response.retrieval_stats or {}
                    retrieval_stats["rag_used"] = True

                    return AdvisorResult(
                        answer=answer,
                        citations=citations,
                        confidence=rag_response.confidence_score,
                        retrieval_stats=retrieval_stats,
                        personalized=personalized
                    )

            except Exception as e:
                self.logger.warning(
                    f"RAG query failed, falling back to LLM: {e}")
                retrieval_stats["rag_error"] = str(e)

        answer, confidence = await self._generate_with_llm(
            message=message,
            language=language,
            profile=profile,
            budget_result=budget_result,
            conversation_history=conversation_history
        )

        retrieval_stats["rag_used"] = False
        retrieval_stats["llm_direct"] = True

        return AdvisorResult(
            answer=answer,
            citations=citations,
            confidence=confidence,
            retrieval_stats=retrieval_stats,
            personalized=personalized
        )

    async def _generate_with_llm(
        self,
        message: str,
        language: str,
        profile: Optional[EnrichedUserProfile],
        budget_result: Optional[Any],
        conversation_history: List[Message]
    ) -> tuple:
        """
        Generate advice using LLM directly.

        Returns:
            Tuple of (answer, confidence)
        """
        system_prompt = self.prompt_builder.build_system_prompt(
            profile, language)

        budget_context = None
        if budget_result:
            if hasattr(budget_result, "to_dict"):
                budget_context = budget_result.to_dict()
            else:
                budget_context = budget_result

        context = self.prompt_builder.build_context_prompt(
            budget_context,
            conversation_history,
            language
        )

        if context:
            system_prompt += f"\n\n{context}"

        messages = self.llm.build_messages(
            system_prompt=system_prompt,
            user_prompt=message,
            history=[{"role": m.role, "content": m.content}
                     for m in conversation_history[-4:]] if conversation_history else None
        )

        # Use global LLM_MAX_TOKENS setting so it can be tuned via config/env.
        # This helps tránh việc câu trả lời bị cắt giữa chừng cho các câu trả lời dài.
        from app.core.config import settings as core_settings
        response = await self.llm.generate(
            messages=messages,
            temperature=0.7,
            max_tokens=core_settings.LLM_MAX_TOKENS,
            language=language,
        )

        if response.success:
            return response.answer, min(0.85, response.confidence_adjusted + 0.1)
        else:
            fallback = self._get_fallback_response(language)
            return fallback, 0.3

    def _enhance_with_personalization(
        self,
        answer: str,
        profile: Optional[EnrichedUserProfile],
        budget_result: Optional[Any],
        language: str
    ) -> str:
        """Add personalization notes to RAG answer using real user data."""
        if not profile and not budget_result:
            return answer

        notes = []

        structured_data = None
        if budget_result:
            if hasattr(budget_result, "structured_data") and budget_result.structured_data:
                structured_data = budget_result.structured_data
                if hasattr(structured_data, "to_dict"):
                    structured_data = structured_data.to_dict()
            elif isinstance(budget_result, dict) and budget_result.get("structured_data"):
                structured_data = budget_result["structured_data"]

        if structured_data:
            income = structured_data.get("monthly_income", 0)
            expense = structured_data.get("monthly_expense", 0)
            savings_rate = structured_data.get("savings_rate", 0)
            top_cats = structured_data.get("top_categories", [])

            if income > 0 or expense > 0:
                if language == "vi":
                    summary_parts = []
                    if income > 0:
                        summary_parts.append(f"thu nhập {income:,.0f} VNĐ")
                    if expense > 0:
                        summary_parts.append(f"chi tiêu {expense:,.0f} VNĐ")
                    if savings_rate != 0:
                        summary_parts.append(
                            f"tỷ lệ tiết kiệm {savings_rate:.1f}%")

                    if top_cats:
                        top = top_cats[0]
                        top_name = top.get(
                            "name", top.name if hasattr(top, "name") else "")
                        top_amount = top.get(
                            "amount", top.amount if hasattr(top, "amount") else 0)
                        summary_parts.append(
                            f"chi tiêu cao nhất: {top_name} ({top_amount:,.0f} VNĐ)")

                    notes.append(
                        f"📊 Dữ liệu của bạn: {', '.join(summary_parts)}")
                else:
                    summary_parts = []
                    if income > 0:
                        summary_parts.append(f"income {income:,.0f} VND")
                    if expense > 0:
                        summary_parts.append(f"expenses {expense:,.0f} VND")
                    if savings_rate != 0:
                        summary_parts.append(
                            f"savings rate {savings_rate:.1f}%")

                    if top_cats:
                        top = top_cats[0]
                        top_name = top.get(
                            "name", top.name if hasattr(top, "name") else "")
                        top_amount = top.get(
                            "amount", top.amount if hasattr(top, "amount") else 0)
                        summary_parts.append(
                            f"top spending: {top_name} ({top_amount:,.0f} VND)")

                    notes.append(f"📊 Your data: {', '.join(summary_parts)}")

            insights = structured_data.get("insights", [])
            if insights:
                if language == "vi":
                    notes.append("💡 Gợi ý: " + "; ".join(insights[:2]))
                else:
                    notes.append("💡 Insights: " + "; ".join(insights[:2]))

        elif budget_result:
            summary_text = None
            if hasattr(budget_result, "summary_text"):
                summary_text = budget_result.summary_text
            elif isinstance(budget_result, dict):
                summary_text = budget_result.get("summary_text")

            if summary_text:
                if language == "vi":
                    notes.append(f"📊 Dựa trên dữ liệu của bạn: {summary_text}")
                else:
                    notes.append(f"📊 Based on your data: {summary_text}")

        if notes:
            return answer + "\n\n" + "\n".join(notes)

        return answer

    def _get_fallback_response(self, language: str) -> str:
        """Get fallback response when LLM fails."""
        if language == "vi":
            return "Xin lỗi, tôi không thể xử lý yêu cầu của bạn lúc này. Vui lòng thử lại sau."
        return "Sorry, I couldn't process your request at this time. Please try again later."


financial_advisor_agent = FinancialAdvisorAgent()
