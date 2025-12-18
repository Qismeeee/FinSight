"""
Shared schemas for Multi-Agent Framework.

Defines common data structures for agent I/O, enabling
stateless agent communication through AgentState.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional

from app.agents.intent_classifier import IntentResult
from app.services.profile_service import EnrichedUserProfile


@dataclass
class Message:
    """Chat message in conversation history."""
    role: str  # "user", "assistant", "system"
    content: str
    timestamp: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp,
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Message":
        return cls(
            role=data.get("role", "user"),
            content=data.get("content", ""),
            timestamp=data.get("timestamp"),
            metadata=data.get("metadata", {})
        )


@dataclass
class CategoryBreakdown:
    """Spending category breakdown."""
    name: str
    amount: float
    percentage: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "amount": self.amount,
            "percentage": self.percentage
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CategoryBreakdown":
        return cls(
            name=data.get("name", ""),
            amount=float(data.get("amount", 0)),
            percentage=float(data.get("percentage", 0))
        )


@dataclass
class BudgetStatus:
    """Current budget status."""
    total: float
    spent: float
    remaining: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "total": self.total,
            "spent": self.spent,
            "remaining": self.remaining
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BudgetStatus":
        return cls(
            total=float(data.get("total", 0)),
            spent=float(data.get("spent", 0)),
            remaining=float(data.get("remaining", 0))
        )


@dataclass
class StructuredFinancialData:
    """Structured financial data for personalized advice."""
    monthly_income: float
    monthly_expense: float
    savings_rate: float
    top_categories: List[CategoryBreakdown]
    budget_status: Optional[BudgetStatus]
    insights: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "monthly_income": self.monthly_income,
            "monthly_expense": self.monthly_expense,
            "savings_rate": self.savings_rate,
            "top_categories": [c.to_dict() for c in self.top_categories],
            "budget_status": self.budget_status.to_dict() if self.budget_status else None,
            "insights": self.insights
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StructuredFinancialData":
        top_categories = [
            CategoryBreakdown.from_dict(c) for c in data.get("top_categories", [])
        ]
        budget_status = None
        if data.get("budget_status"):
            budget_status = BudgetStatus.from_dict(data["budget_status"])
        return cls(
            monthly_income=float(data.get("monthly_income", 0)),
            monthly_expense=float(data.get("monthly_expense", 0)),
            savings_rate=float(data.get("savings_rate", 0)),
            top_categories=top_categories,
            budget_status=budget_status,
            insights=data.get("insights", [])
        )


@dataclass
class BudgetAnalysisResult:
    """Result from Budget Analyzer Agent."""
    summary_text: str
    raw_sql: Optional[str]
    rows: List[Dict[str, Any]]
    query_type: str
    explanation: str
    time_range: Optional[str] = None
    structured_data: Optional[StructuredFinancialData] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "summary_text": self.summary_text,
            "raw_sql": self.raw_sql,
            "rows": self.rows,
            "query_type": self.query_type,
            "explanation": self.explanation,
            "time_range": self.time_range,
            "structured_data": self.structured_data.to_dict() if self.structured_data else None
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BudgetAnalysisResult":
        structured_data = None
        if data.get("structured_data"):
            structured_data = StructuredFinancialData.from_dict(data["structured_data"])
        return cls(
            summary_text=data.get("summary_text", ""),
            raw_sql=data.get("raw_sql"),
            rows=data.get("rows", []),
            query_type=data.get("query_type", "unknown"),
            explanation=data.get("explanation", ""),
            time_range=data.get("time_range"),
            structured_data=structured_data
        )


@dataclass
class AdvisorResult:
    """Result from Financial Advisor Agent."""
    answer: str
    citations: List[Dict[str, Any]]
    confidence: float
    retrieval_stats: Dict[str, Any]
    personalized: bool
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "answer": self.answer,
            "citations": self.citations,
            "confidence": self.confidence,
            "retrieval_stats": self.retrieval_stats,
            "personalized": self.personalized
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AdvisorResult":
        return cls(
            answer=data.get("answer", ""),
            citations=data.get("citations", []),
            confidence=data.get("confidence", 0.0),
            retrieval_stats=data.get("retrieval_stats", {}),
            personalized=data.get("personalized", False)
        )


@dataclass
class ReportResult:
    """Result from Report Generator Agent."""
    report_id: str
    report_url: Optional[str]
    report_text: str
    report_type: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "report_id": self.report_id,
            "report_url": self.report_url,
            "report_text": self.report_text,
            "report_type": self.report_type
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ReportResult":
        return cls(
            report_id=data.get("report_id", ""),
            report_url=data.get("report_url"),
            report_text=data.get("report_text", ""),
            report_type=data.get("report_type", "summary")
        )


@dataclass
class AgentState:
    """
    Shared state passed between agents in the pipeline.
    
    Each agent reads from this state, processes, and returns
    an updated state. This enables stateless agent design.
    """
    # Input context
    user_id: str
    session_id: str
    message: str
    language: str
    intent: IntentResult
    profile: EnrichedUserProfile
    conversation_history: List[Message]
    
    # Agent outputs
    budget_result: Optional[BudgetAnalysisResult] = None
    advisor_result: Optional[AdvisorResult] = None
    report_result: Optional[ReportResult] = None
    
    # Routing
    current_agent: str = ""
    next_agent: Optional[str] = None
    error: Optional[str] = None
    
    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "user_id": self.user_id,
            "session_id": self.session_id,
            "message": self.message,
            "language": self.language,
            "intent": self.intent.to_dict() if self.intent else None,
            "profile": self.profile.to_dict() if self.profile else None,
            "conversation_history": [m.to_dict() for m in self.conversation_history],
            "budget_result": self.budget_result.to_dict() if self.budget_result else None,
            "advisor_result": self.advisor_result.to_dict() if self.advisor_result else None,
            "report_result": self.report_result.to_dict() if self.report_result else None,
            "current_agent": self.current_agent,
            "next_agent": self.next_agent,
            "error": self.error,
            "metadata": self.metadata
        }
    
    def with_error(self, error: str) -> "AgentState":
        """Return a new state with error set."""
        return AgentState(
            user_id=self.user_id,
            session_id=self.session_id,
            message=self.message,
            language=self.language,
            intent=self.intent,
            profile=self.profile,
            conversation_history=self.conversation_history,
            budget_result=self.budget_result,
            advisor_result=self.advisor_result,
            report_result=self.report_result,
            current_agent=self.current_agent,
            next_agent=None,
            error=error,
            metadata=self.metadata
        )
    
    def with_budget_result(self, result: BudgetAnalysisResult) -> "AgentState":
        """Return a new state with budget result set."""
        return AgentState(
            user_id=self.user_id,
            session_id=self.session_id,
            message=self.message,
            language=self.language,
            intent=self.intent,
            profile=self.profile,
            conversation_history=self.conversation_history,
            budget_result=result,
            advisor_result=self.advisor_result,
            report_result=self.report_result,
            current_agent=self.current_agent,
            next_agent=self.next_agent,
            error=self.error,
            metadata=self.metadata
        )
    
    def with_advisor_result(self, result: AdvisorResult) -> "AgentState":
        """Return a new state with advisor result set."""
        return AgentState(
            user_id=self.user_id,
            session_id=self.session_id,
            message=self.message,
            language=self.language,
            intent=self.intent,
            profile=self.profile,
            conversation_history=self.conversation_history,
            budget_result=self.budget_result,
            advisor_result=result,
            report_result=self.report_result,
            current_agent=self.current_agent,
            next_agent=self.next_agent,
            error=self.error,
            metadata=self.metadata
        )
    
    def with_report_result(self, result: ReportResult) -> "AgentState":
        """Return a new state with report result set."""
        return AgentState(
            user_id=self.user_id,
            session_id=self.session_id,
            message=self.message,
            language=self.language,
            intent=self.intent,
            profile=self.profile,
            conversation_history=self.conversation_history,
            budget_result=self.budget_result,
            advisor_result=self.advisor_result,
            report_result=result,
            current_agent=self.current_agent,
            next_agent=self.next_agent,
            error=self.error,
            metadata=self.metadata
        )
