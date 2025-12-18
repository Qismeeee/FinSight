"""
Report Generator Agent.

Combines budget analysis and advisor results to generate
comprehensive financial reports.
"""

import logging
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx

from app.agents.base_agent import BaseAgent
from app.agents.schemas import (
    AgentState,
    ReportResult,
    BudgetAnalysisResult,
    AdvisorResult,
    Message
)
from app.core.llm.client import LLMClient, llm_client
from app.services.profile_service import EnrichedUserProfile
from app.core.config import settings

logger = logging.getLogger(__name__)


class ReportGeneratorAgent(BaseAgent):
    """
    Agent for generating comprehensive financial reports.
    
    Combines:
    - Budget analysis results (spending patterns, budget status)
    - Advisor recommendations (personalized advice)
    - User profile context
    
    Generates structured reports with sections for:
    - Overview
    - Spending Analysis
    - Recommendations
    """
    
    def __init__(
        self,
        llm: Optional[LLMClient] = None,
        report_service_url: Optional[str] = None
    ):
        """
        Initialize Report Generator Agent.
        
        Args:
            llm: LLM client for report generation
            report_service_url: URL of the Report service for storage
        """
        super().__init__(name="ReportGeneratorAgent")
        self.llm = llm or llm_client
        self.report_service_url = report_service_url or getattr(
            settings, "REPORT_SERVICE_URL", "http://localhost:8004"
        )
        self._http_client: Optional[httpx.AsyncClient] = None
    
    async def _get_http_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._http_client is None or self._http_client.is_closed:
            self._http_client = httpx.AsyncClient(
                base_url=self.report_service_url,
                timeout=30.0
            )
        return self._http_client
    
    async def close(self):
        """Close HTTP client."""
        if self._http_client and not self._http_client.is_closed:
            await self._http_client.aclose()
    
    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process report generation request.
        
        Args:
            state: Agent state dict or AgentState object
            
        Returns:
            Updated state with report_result
        """
        if isinstance(state, AgentState):
            agent_state = state
        else:
            return await self._process_dict_state(state)
        
        self.logger.info(f"Generating report for user {agent_state.user_id}")
        
        try:
            result = await self._generate_report(
                user_id=agent_state.user_id,
                session_id=agent_state.session_id,
                message=agent_state.message,
                language=agent_state.language,
                profile=agent_state.profile,
                budget_result=agent_state.budget_result,
                advisor_result=agent_state.advisor_result
            )
            
            new_state = agent_state.with_report_result(result)
            new_state.current_agent = self.name
            new_state.next_agent = None
            
            return new_state.to_dict()
            
        except Exception as e:
            self.logger.error(f"Report generation failed: {e}", exc_info=True)
            return agent_state.with_error(str(e)).to_dict()
    
    async def _process_dict_state(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Process when state is a plain dict (backward compatibility)."""
        user_id = state.get("user_id", "")
        session_id = state.get("session_id", "")
        message = state.get("message", "")
        language = state.get("language", "vi")
        profile_data = state.get("profile")
        budget_result_data = state.get("budget_result")
        advisor_result_data = state.get("advisor_result")
        
        profile = None
        if profile_data:
            if isinstance(profile_data, dict):
                profile = EnrichedUserProfile.from_dict(profile_data)
            else:
                profile = profile_data
        
        budget_result = None
        if budget_result_data:
            if isinstance(budget_result_data, dict):
                budget_result = BudgetAnalysisResult.from_dict(budget_result_data)
            else:
                budget_result = budget_result_data
        
        advisor_result = None
        if advisor_result_data:
            if isinstance(advisor_result_data, dict):
                advisor_result = AdvisorResult.from_dict(advisor_result_data)
            else:
                advisor_result = advisor_result_data
        
        try:
            result = await self._generate_report(
                user_id=user_id,
                session_id=session_id,
                message=message,
                language=language,
                profile=profile,
                budget_result=budget_result,
                advisor_result=advisor_result
            )
            
            return {
                **state,
                "report_result": result.to_dict(),
                "current_agent": self.name,
                "next_agent": None
            }
            
        except Exception as e:
            self.logger.error(f"Report generation failed: {e}", exc_info=True)
            return {
                **state,
                "error": str(e),
                "current_agent": self.name,
                "next_agent": None
            }
    
    async def _generate_report(
        self,
        user_id: str,
        session_id: str,
        message: str,
        language: str,
        profile: Optional[EnrichedUserProfile],
        budget_result: Optional[BudgetAnalysisResult],
        advisor_result: Optional[AdvisorResult]
    ) -> ReportResult:
        """
        Generate comprehensive financial report.
        
        Args:
            user_id: User ID
            session_id: Session ID
            message: Original user request
            language: Report language
            profile: User's enriched profile
            budget_result: Budget analysis results
            advisor_result: Advisor recommendations
            
        Returns:
            ReportResult with generated report
        """
        report_id = str(uuid.uuid4())
        report_type = self._determine_report_type(message)
        
        report_sections = await self._build_report_sections(
            user_id=user_id,
            language=language,
            profile=profile,
            budget_result=budget_result,
            advisor_result=advisor_result,
            report_type=report_type
        )
        
        report_text = self._format_report(report_sections, language, report_type)
        
        report_url = await self._store_report(
            user_id=user_id,
            report_id=report_id,
            report_text=report_text,
            report_type=report_type,
            sections=report_sections
        )
        
        return ReportResult(
            report_id=report_id,
            report_url=report_url,
            report_text=report_text,
            report_type=report_type
        )
    
    def _determine_report_type(self, message: str) -> str:
        """Determine type of report from user message."""
        message_lower = message.lower()
        
        if any(kw in message_lower for kw in ["chi tiết", "detailed", "full", "đầy đủ"]):
            return "detailed"
        elif any(kw in message_lower for kw in ["tuần", "weekly", "week"]):
            return "weekly"
        elif any(kw in message_lower for kw in ["tháng", "monthly", "month"]):
            return "monthly"
        elif any(kw in message_lower for kw in ["năm", "yearly", "year", "annual"]):
            return "yearly"
        else:
            return "summary"
    
    async def _build_report_sections(
        self,
        user_id: str,
        language: str,
        profile: Optional[EnrichedUserProfile],
        budget_result: Optional[BudgetAnalysisResult],
        advisor_result: Optional[AdvisorResult],
        report_type: str
    ) -> Dict[str, Any]:
        """Build report sections from available data."""
        sections = {
            "overview": await self._build_overview_section(
                profile, budget_result, language
            ),
            "spending": await self._build_spending_section(
                budget_result, language
            ),
            "recommendations": await self._build_recommendations_section(
                advisor_result, profile, language
            )
        }
        
        if report_type == "detailed":
            sections["details"] = await self._build_details_section(
                budget_result, language
            )
        
        sections["metadata"] = {
            "generated_at": datetime.utcnow().isoformat(),
            "user_id": user_id,
            "report_type": report_type,
            "language": language
        }
        
        return sections
    
    async def _build_overview_section(
        self,
        profile: Optional[EnrichedUserProfile],
        budget_result: Optional[BudgetAnalysisResult],
        language: str
    ) -> Dict[str, Any]:
        """Build overview section."""
        overview = {
            "title": "Tổng quan" if language == "vi" else "Overview",
            "content": []
        }
        
        if profile:
            if language == "vi":
                overview["content"].append(f"Xin chào {profile.name or 'bạn'}!")
                if profile.monthly_income_estimate > 0:
                    overview["content"].append(
                        f"Thu nhập ước tính: {profile.monthly_income_estimate:,.0f} VNĐ/tháng"
                    )
                if profile.avg_monthly_expense > 0:
                    overview["content"].append(
                        f"Chi tiêu trung bình: {profile.avg_monthly_expense:,.0f} VNĐ/tháng"
                    )
                    if profile.monthly_income_estimate > 0:
                        savings_rate = (
                            (profile.monthly_income_estimate - profile.avg_monthly_expense)
                            / profile.monthly_income_estimate * 100
                        )
                        overview["content"].append(
                            f"Tỷ lệ tiết kiệm: {savings_rate:.1f}%"
                        )
            else:
                overview["content"].append(f"Hello {profile.name or 'there'}!")
                if profile.monthly_income_estimate > 0:
                    overview["content"].append(
                        f"Estimated income: {profile.monthly_income_estimate:,.0f} VND/month"
                    )
                if profile.avg_monthly_expense > 0:
                    overview["content"].append(
                        f"Average expense: {profile.avg_monthly_expense:,.0f} VND/month"
                    )
                    if profile.monthly_income_estimate > 0:
                        savings_rate = (
                            (profile.monthly_income_estimate - profile.avg_monthly_expense)
                            / profile.monthly_income_estimate * 100
                        )
                        overview["content"].append(
                            f"Savings rate: {savings_rate:.1f}%"
                        )
        
        if budget_result and budget_result.time_range:
            time_label = self._get_time_label(budget_result.time_range, language)
            if language == "vi":
                overview["content"].append(f"Kỳ báo cáo: {time_label}")
            else:
                overview["content"].append(f"Report period: {time_label}")
        
        return overview
    
    async def _build_spending_section(
        self,
        budget_result: Optional[BudgetAnalysisResult],
        language: str
    ) -> Dict[str, Any]:
        """Build spending analysis section."""
        spending = {
            "title": "Phân tích Chi tiêu" if language == "vi" else "Spending Analysis",
            "content": [],
            "data": []
        }
        
        if not budget_result:
            no_data = "Chưa có dữ liệu chi tiêu" if language == "vi" else "No spending data available"
            spending["content"].append(no_data)
            return spending
        
        if budget_result.summary_text:
            spending["content"].append(budget_result.summary_text)
        
        if budget_result.rows:
            spending["data"] = budget_result.rows[:10]
            
            if language == "vi":
                spending["content"].append(f"Tìm thấy {len(budget_result.rows)} giao dịch/mục")
            else:
                spending["content"].append(f"Found {len(budget_result.rows)} transactions/items")
        
        return spending
    
    async def _build_recommendations_section(
        self,
        advisor_result: Optional[AdvisorResult],
        profile: Optional[EnrichedUserProfile],
        language: str
    ) -> Dict[str, Any]:
        """Build recommendations section."""
        recommendations = {
            "title": "Khuyến nghị" if language == "vi" else "Recommendations",
            "content": [],
            "citations": []
        }
        
        if advisor_result and advisor_result.answer:
            recommendations["content"].append(advisor_result.answer)
            recommendations["citations"] = advisor_result.citations
            recommendations["confidence"] = advisor_result.confidence
            recommendations["personalized"] = advisor_result.personalized
        else:
            recommendations["content"].extend(
                self._get_default_recommendations(profile, language)
            )
        
        return recommendations
    
    async def _build_details_section(
        self,
        budget_result: Optional[BudgetAnalysisResult],
        language: str
    ) -> Dict[str, Any]:
        """Build detailed data section for detailed reports."""
        details = {
            "title": "Chi tiết Dữ liệu" if language == "vi" else "Data Details",
            "content": [],
            "raw_data": []
        }
        
        if budget_result:
            if budget_result.raw_sql:
                details["sql_query"] = budget_result.raw_sql
            
            details["raw_data"] = budget_result.rows
            details["query_type"] = budget_result.query_type
            details["explanation"] = budget_result.explanation
        
        return details
    
    def _format_report(
        self,
        sections: Dict[str, Any],
        language: str,
        report_type: str
    ) -> str:
        """Format sections into readable report text."""
        lines = []
        
        if language == "vi":
            title = self._get_report_title_vi(report_type)
        else:
            title = self._get_report_title_en(report_type)
        
        lines.append(f"# {title}")
        lines.append("")
        
        for section_key in ["overview", "spending", "recommendations", "details"]:
            section = sections.get(section_key)
            if not section:
                continue
            
            lines.append(f"## {section.get('title', section_key.title())}")
            lines.append("")
            
            content = section.get("content", [])
            for item in content:
                lines.append(item)
            lines.append("")
            
            if section.get("data"):
                lines.append("### " + ("Dữ liệu" if language == "vi" else "Data"))
                for row in section["data"][:5]:
                    formatted = ", ".join(
                        f"{k}: {v:,.0f}" if isinstance(v, (int, float)) else f"{k}: {v}"
                        for k, v in row.items() if v is not None
                    )
                    lines.append(f"- {formatted}")
                lines.append("")
        
        metadata = sections.get("metadata", {})
        lines.append("---")
        if language == "vi":
            lines.append(f"*Báo cáo được tạo lúc: {metadata.get('generated_at', 'N/A')}*")
        else:
            lines.append(f"*Report generated at: {metadata.get('generated_at', 'N/A')}*")
        
        return "\n".join(lines)
    
    def _get_report_title_vi(self, report_type: str) -> str:
        """Get Vietnamese report title."""
        titles = {
            "summary": "Báo cáo Tài chính Tóm tắt",
            "detailed": "Báo cáo Tài chính Chi tiết",
            "weekly": "Báo cáo Tài chính Tuần",
            "monthly": "Báo cáo Tài chính Tháng",
            "yearly": "Báo cáo Tài chính Năm"
        }
        return titles.get(report_type, "Báo cáo Tài chính")
    
    def _get_report_title_en(self, report_type: str) -> str:
        """Get English report title."""
        titles = {
            "summary": "Financial Summary Report",
            "detailed": "Detailed Financial Report",
            "weekly": "Weekly Financial Report",
            "monthly": "Monthly Financial Report",
            "yearly": "Yearly Financial Report"
        }
        return titles.get(report_type, "Financial Report")
    
    def _get_time_label(self, time_range: str, language: str) -> str:
        """Get human-readable time label."""
        labels_vi = {
            "today": "Hôm nay",
            "this_week": "Tuần này",
            "this_month": "Tháng này",
            "last_month": "Tháng trước",
            "this_year": "Năm nay",
            "last_year": "Năm trước"
        }
        labels_en = {
            "today": "Today",
            "this_week": "This week",
            "this_month": "This month",
            "last_month": "Last month",
            "this_year": "This year",
            "last_year": "Last year"
        }
        labels = labels_vi if language == "vi" else labels_en
        return labels.get(time_range, time_range)
    
    def _get_default_recommendations(
        self,
        profile: Optional[EnrichedUserProfile],
        language: str
    ) -> List[str]:
        """Get default recommendations when no advisor result."""
        if language == "vi":
            recommendations = [
                "💡 Theo dõi chi tiêu hàng ngày để hiểu rõ thói quen tài chính",
                "💰 Đặt mục tiêu tiết kiệm ít nhất 20% thu nhập hàng tháng",
                "📊 Lập ngân sách cho từng danh mục chi tiêu",
                "🎯 Xây dựng quỹ khẩn cấp tương đương 3-6 tháng chi phí sinh hoạt"
            ]
        else:
            recommendations = [
                "💡 Track daily expenses to understand your financial habits",
                "💰 Aim to save at least 20% of your monthly income",
                "📊 Create a budget for each spending category",
                "🎯 Build an emergency fund equal to 3-6 months of living expenses"
            ]
        
        if profile:
            if profile.risk_tolerance == "high" and language == "vi":
                recommendations.append(
                    "📈 Cân nhắc đa dạng hóa danh mục đầu tư với mức rủi ro phù hợp"
                )
            elif profile.risk_tolerance == "low" and language == "vi":
                recommendations.append(
                    "🛡️ Ưu tiên các kênh đầu tư an toàn như tiết kiệm có kỳ hạn"
                )
        
        return recommendations
    
    async def _store_report(
        self,
        user_id: str,
        report_id: str,
        report_text: str,
        report_type: str,
        sections: Dict[str, Any]
    ) -> Optional[str]:
        """
        Store report in Report service.
        
        Returns:
            Report URL if stored successfully, None otherwise
        """
        try:
            client = await self._get_http_client()
            
            payload = {
                "user_id": user_id,
                "report_id": report_id,
                "report_text": report_text,
                "report_type": report_type,
                "sections": sections,
                "created_at": datetime.utcnow().isoformat()
            }
            
            response = await client.post("/api/v1/reports", json=payload)
            
            if response.status_code == 200 or response.status_code == 201:
                data = response.json()
                self.logger.info(f"Report stored successfully: {report_id}")
                return data.get("report_url")
            else:
                self.logger.warning(
                    f"Failed to store report: {response.status_code} - {response.text}"
                )
                return None
                
        except httpx.ConnectError:
            self.logger.warning("Report service not available, skipping storage")
            return None
        except Exception as e:
            self.logger.error(f"Failed to store report: {e}")
            return None


report_generator_agent = ReportGeneratorAgent()
