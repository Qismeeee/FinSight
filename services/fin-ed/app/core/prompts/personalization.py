"""
Personalization system for user-specific prompts.

Features:
- User context management
- Profile-based prompt customization
- Financial goal tracking
- Vietnamese localization
"""

import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)


class AgeGroup(Enum):
    """User age groups for financial advice."""
    STUDENT = "sinh_vien"  # 18-22
    YOUNG_ADULT = "tre_tuoi"  # 23-30
    ADULT = "truong_thanh"  # 31-45
    MIDDLE_AGE = "trung_nien"  # 46-55
    PRE_RETIREMENT = "sap_nghi_huu"  # 56-65
    RETIRED = "da_nghi_huu"  # 65+


class InvestmentExperience(Enum):
    """Investment experience levels."""
    BEGINNER = "moi_bat_dau"
    INTERMEDIATE = "trung_binh"
    ADVANCED = "nang_cao"
    EXPERT = "chuyen_gia"


class RiskTolerance(Enum):
    """Risk tolerance levels."""
    CONSERVATIVE = "an_toan"
    MODERATE = "vua_phai"
    AGGRESSIVE = "mao_hiem"


class FinancialGoal(Enum):
    """Common financial goals in Vietnam."""
    EMERGENCY_FUND = "quy_khan_cap"
    HOME_PURCHASE = "mua_nha"
    EDUCATION = "hoc_tap"
    RETIREMENT = "huu_tri"
    INVESTMENT = "dau_tu"
    DEBT_PAYOFF = "tra_no"
    BUSINESS = "kinh_doanh"
    TRAVEL = "du_lich"
    WEDDING = "cuoi_hoi"
    CHILD_EDUCATION = "hoc_tap_con"


@dataclass
class UserContext:
    """
    User context for personalized prompts.
    
    Attributes:
        user_id: Unique user identifier
        name: User's name for greeting
        age_group: User's age group
        experience: Investment experience level
        risk_tolerance: Risk tolerance level
        goals: List of financial goals
        monthly_income: Monthly income range (VND)
        current_savings: Current savings range (VND)
        location: User's location (province/city)
        preferences: Additional preferences
        history: Conversation history summary
    """
    user_id: str
    name: str = "Bạn"
    age_group: AgeGroup = AgeGroup.ADULT
    experience: InvestmentExperience = InvestmentExperience.BEGINNER
    risk_tolerance: RiskTolerance = RiskTolerance.MODERATE
    goals: List[FinancialGoal] = field(default_factory=list)
    monthly_income: Optional[str] = None
    current_savings: Optional[str] = None
    location: str = "Việt Nam"
    preferences: Dict[str, Any] = field(default_factory=dict)
    history: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    
    def to_context_string(self) -> str:
        """Convert user context to prompt-friendly string."""
        parts = []
        
        parts.append(f"👤 Người dùng: {self.name}")
        
        age_labels = {
            AgeGroup.STUDENT: "Sinh viên (18-22)",
            AgeGroup.YOUNG_ADULT: "Trẻ tuổi (23-30)",
            AgeGroup.ADULT: "Trưởng thành (31-45)",
            AgeGroup.MIDDLE_AGE: "Trung niên (46-55)",
            AgeGroup.PRE_RETIREMENT: "Sắp nghỉ hưu (56-65)",
            AgeGroup.RETIRED: "Đã nghỉ hưu (65+)",
        }
        parts.append(f"📅 Độ tuổi: {age_labels.get(self.age_group, 'Chưa xác định')}")
        
        exp_labels = {
            InvestmentExperience.BEGINNER: "Mới bắt đầu",
            InvestmentExperience.INTERMEDIATE: "Có kinh nghiệm",
            InvestmentExperience.ADVANCED: "Nâng cao",
            InvestmentExperience.EXPERT: "Chuyên gia",
        }
        parts.append(f"📊 Kinh nghiệm: {exp_labels.get(self.experience, 'Chưa xác định')}")
        
        risk_labels = {
            RiskTolerance.CONSERVATIVE: "An toàn",
            RiskTolerance.MODERATE: "Vừa phải",
            RiskTolerance.AGGRESSIVE: "Chấp nhận rủi ro",
        }
        parts.append(f"⚖️ Mức độ rủi ro: {risk_labels.get(self.risk_tolerance, 'Chưa xác định')}")
        
        if self.goals:
            goal_labels = {
                FinancialGoal.EMERGENCY_FUND: "Quỹ khẩn cấp",
                FinancialGoal.HOME_PURCHASE: "Mua nhà",
                FinancialGoal.EDUCATION: "Học tập",
                FinancialGoal.RETIREMENT: "Hưu trí",
                FinancialGoal.INVESTMENT: "Đầu tư",
                FinancialGoal.DEBT_PAYOFF: "Trả nợ",
                FinancialGoal.BUSINESS: "Kinh doanh",
                FinancialGoal.TRAVEL: "Du lịch",
                FinancialGoal.WEDDING: "Cưới hỏi",
                FinancialGoal.CHILD_EDUCATION: "Học tập cho con",
            }
            goals_str = ", ".join([goal_labels.get(g, str(g)) for g in self.goals])
            parts.append(f"🎯 Mục tiêu: {goals_str}")
        
        if self.monthly_income:
            parts.append(f"💰 Thu nhập: {self.monthly_income}")
        
        if self.current_savings:
            parts.append(f"🏦 Tiết kiệm: {self.current_savings}")
        
        return "\n".join(parts)
    
    def get_advice_style(self) -> str:
        """Get recommended advice style based on profile."""
        if self.experience == InvestmentExperience.BEGINNER:
            return "đơn giản, dễ hiểu, tránh thuật ngữ phức tạp"
        elif self.experience == InvestmentExperience.EXPERT:
            return "chuyên sâu, chi tiết, có thể dùng thuật ngữ chuyên ngành"
        else:
            return "cân bằng giữa đơn giản và chuyên sâu"
    
    def get_risk_advice(self) -> str:
        """Get risk-appropriate advice guidance."""
        if self.risk_tolerance == RiskTolerance.CONSERVATIVE:
            return "ưu tiên các phương án an toàn, ổn định, tránh rủi ro cao"
        elif self.risk_tolerance == RiskTolerance.AGGRESSIVE:
            return "có thể đề xuất các phương án có tiềm năng sinh lời cao hơn"
        else:
            return "cân bằng giữa an toàn và sinh lời"
    
    def to_context_string_en(self) -> str:
        """Convert user context to English prompt-friendly string."""
        parts = []
        
        parts.append(f"👤 User: {self.name}")
        
        age_labels = {
            AgeGroup.STUDENT: "Student (18-22)",
            AgeGroup.YOUNG_ADULT: "Young Adult (23-30)",
            AgeGroup.ADULT: "Adult (31-45)",
            AgeGroup.MIDDLE_AGE: "Middle Age (46-55)",
            AgeGroup.PRE_RETIREMENT: "Pre-Retirement (56-65)",
            AgeGroup.RETIRED: "Retired (65+)",
        }
        parts.append(f"📅 Age Group: {age_labels.get(self.age_group, 'Unknown')}")
        
        exp_labels = {
            InvestmentExperience.BEGINNER: "Beginner",
            InvestmentExperience.INTERMEDIATE: "Intermediate",
            InvestmentExperience.ADVANCED: "Advanced",
            InvestmentExperience.EXPERT: "Expert",
        }
        parts.append(f"📊 Experience: {exp_labels.get(self.experience, 'Unknown')}")
        
        risk_labels = {
            RiskTolerance.CONSERVATIVE: "Conservative",
            RiskTolerance.MODERATE: "Moderate",
            RiskTolerance.AGGRESSIVE: "Aggressive",
        }
        parts.append(f"⚖️ Risk Tolerance: {risk_labels.get(self.risk_tolerance, 'Unknown')}")
        
        if self.goals:
            goal_labels = {
                FinancialGoal.EMERGENCY_FUND: "Emergency Fund",
                FinancialGoal.HOME_PURCHASE: "Home Purchase",
                FinancialGoal.EDUCATION: "Education",
                FinancialGoal.RETIREMENT: "Retirement",
                FinancialGoal.INVESTMENT: "Investment",
                FinancialGoal.DEBT_PAYOFF: "Debt Payoff",
                FinancialGoal.BUSINESS: "Business",
                FinancialGoal.TRAVEL: "Travel",
                FinancialGoal.WEDDING: "Wedding",
                FinancialGoal.CHILD_EDUCATION: "Child Education",
            }
            goals_str = ", ".join([goal_labels.get(g, str(g)) for g in self.goals])
            parts.append(f"🎯 Goals: {goals_str}")
        
        if self.monthly_income:
            parts.append(f"💰 Income: {self.monthly_income}")
        
        if self.current_savings:
            parts.append(f"🏦 Savings: {self.current_savings}")
        
        return "\n".join(parts)
    
    def get_advice_style_en(self) -> str:
        """Get recommended advice style in English based on profile."""
        if self.experience == InvestmentExperience.BEGINNER:
            return "simple, easy to understand, avoid complex jargon"
        elif self.experience == InvestmentExperience.EXPERT:
            return "detailed, in-depth, can use technical terminology"
        else:
            return "balanced between simple and detailed"
    
    def get_risk_advice_en(self) -> str:
        """Get risk-appropriate advice guidance in English."""
        if self.risk_tolerance == RiskTolerance.CONSERVATIVE:
            return "prioritize safe, stable options, avoid high risk"
        elif self.risk_tolerance == RiskTolerance.AGGRESSIVE:
            return "can suggest options with higher return potential"
        else:
            return "balance between safety and returns"


class PersonalizedPromptBuilder:
    """
    Builder for personalized prompts with bilingual support.
    
    Features:
    - Profile-based customization
    - Context injection
    - Adaptive complexity
    - Vietnamese and English support
    """
    
    def __init__(self, user_context: Optional[UserContext] = None, language: str = "vi"):
        self.user_context = user_context
        self.language = language
    
    def set_user_context(self, context: UserContext) -> 'PersonalizedPromptBuilder':
        """Set user context for personalization."""
        self.user_context = context
        return self
    
    def set_language(self, language: str) -> 'PersonalizedPromptBuilder':
        """Set language for personalization output."""
        self.language = language
        return self
    
    def build_personalization_block(self) -> str:
        """Build personalization context block for prompts (bilingual)."""
        if not self.user_context:
            return ""
        
        if self.language == "en":
            parts = [
                "USER PROFILE:",
                self.user_context.to_context_string_en(),
                "",
                f"ADVICE STYLE: {self.user_context.get_advice_style_en()}",
                f"RISK GUIDANCE: {self.user_context.get_risk_advice_en()}",
            ]
        else:
            parts = [
                "HỒ SƠ NGƯỜI DÙNG:",
                self.user_context.to_context_string(),
                "",
                f"PHONG CÁCH TƯ VẤN: {self.user_context.get_advice_style()}",
                f"ĐỊNH HƯỚNG RỦI RO: {self.user_context.get_risk_advice()}",
            ]
        
        return "\n".join(parts)
    
    def build_rag_prompt(
        self,
        question: str,
        context: str,
        confidence: float = 1.0,
        complexity: str = "normal"
    ) -> tuple[str, str]:
        """
        Build personalized RAG prompt.
        
        Args:
            question: User's question
            context: Retrieved context
            confidence: Retrieval confidence
            complexity: Query complexity
            
        Returns:
            Tuple of (system_prompt, user_prompt)
        """
        from .templates import prompt_registry
        
        # Initialize if needed
        prompt_registry.initialize_defaults()
        
        # Get base templates
        system_template = prompt_registry.get("rag_system_vi")
        user_template = prompt_registry.get("rag_user_vi")
        
        if not system_template or not user_template:
            raise ValueError("RAG templates not found in registry")
        
        # Build personalization context
        personalization = self.build_personalization_block()
        
        # Build confidence note
        confidence_note = ""
        if confidence < 0.4:
            conf_template = prompt_registry.get("confidence_low_vi")
            if conf_template:
                confidence_note = conf_template.format(confidence_score=confidence)
        elif confidence < 0.7:
            conf_template = prompt_registry.get("confidence_medium_vi")
            if conf_template:
                confidence_note = conf_template.format(confidence_score=confidence)
        
        # Format prompts
        system_prompt = system_template.format(
            personalization_context=personalization
        )
        
        user_prompt = user_template.format(
            context=context,
            question=question,
            confidence_note=confidence_note
        )
        
        # Add complexity handling
        if complexity == "high":
            system_prompt += """

📊 CÂU HỎI PHỨC TẠP - Hãy:
1. Chia nhỏ vấn đề thành các phần cụ thể
2. Phân tích từng khía cạnh có hệ thống
3. Xem xét thuế, pháp lý, rủi ro
4. Đưa ra so sánh nếu có
5. Tổng hợp thành lời khuyên rõ ràng"""
        
        return system_prompt, user_prompt
    
    def build_greeting(self) -> str:
        """Build personalized greeting message."""
        if not self.user_context:
            return "Xin chào! Tôi là trợ lý tài chính của bạn."
        
        from .templates import prompt_registry
        prompt_registry.initialize_defaults()
        
        greeting_template = prompt_registry.get("personalized_greeting_vi")
        if not greeting_template:
            return f"Xin chào {self.user_context.name}!"
        
        goal_labels = {
            FinancialGoal.EMERGENCY_FUND: "Xây dựng quỹ khẩn cấp",
            FinancialGoal.HOME_PURCHASE: "Mua nhà",
            FinancialGoal.EDUCATION: "Đầu tư học tập",
            FinancialGoal.RETIREMENT: "Chuẩn bị hưu trí",
            FinancialGoal.INVESTMENT: "Đầu tư sinh lời",
            FinancialGoal.DEBT_PAYOFF: "Trả hết nợ",
        }
        
        goals_str = ", ".join([
            goal_labels.get(g, str(g)) 
            for g in self.user_context.goals[:3]
        ]) if self.user_context.goals else "chưa xác định"
        
        age_labels = {
            AgeGroup.STUDENT: "Sinh viên",
            AgeGroup.YOUNG_ADULT: "23-30 tuổi",
            AgeGroup.ADULT: "31-45 tuổi",
            AgeGroup.MIDDLE_AGE: "46-55 tuổi",
            AgeGroup.PRE_RETIREMENT: "56-65 tuổi",
            AgeGroup.RETIRED: "Đã nghỉ hưu",
        }
        
        exp_labels = {
            InvestmentExperience.BEGINNER: "mới bắt đầu",
            InvestmentExperience.INTERMEDIATE: "có kinh nghiệm",
            InvestmentExperience.ADVANCED: "nâng cao",
            InvestmentExperience.EXPERT: "chuyên gia",
        }
        
        return greeting_template.format(
            user_name=self.user_context.name,
            age_group=age_labels.get(self.user_context.age_group, "chưa xác định"),
            financial_goals=goals_str,
            investment_experience=exp_labels.get(self.user_context.experience, "mới bắt đầu")
        )
