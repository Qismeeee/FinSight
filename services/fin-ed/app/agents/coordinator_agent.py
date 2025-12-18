"""
Coordinator Agent - Orchestrates the multi-agent pipeline.

Responsibilities:
1. Load session + user memory
2. Get enriched user profile
3. Classify intent
4. Route to appropriate agents based on intent
5. Update memory after completion
6. Return final response
"""

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Callable, Type
from uuid import UUID

from app.core.config import settings
from app.core.telemetry import traced
from app.agents.base_agent import BaseAgent
from app.agents.intent_classifier import (
    IntentClassifier,
    IntentResult,
    IntentType,
    get_intent_classifier,
)
from app.services.profile_service import ProfileService, EnrichedUserProfile, get_profile_service
from app.memory.repository import MemoryRepository
from app.memory.models import (
    MemoryType,
    MemoryCategory,
    MessageRole,
    Session,
    SessionHistory,
    UserProfile,
)

logger = logging.getLogger(__name__)


@dataclass
class AssistantRequest:
    """Request schema for the AI assistant."""
    message: str
    user_id: str
    session_id: Optional[str] = None
    language: str = "vi"
    channel: str = "web"  # web, mobile, voice
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AssistantResponse:
    """Response schema from the AI assistant."""
    answer: str
    session_id: str
    intent: str
    agent_path: List[str] = field(default_factory=list)
    citations: List[Dict[str, Any]] = field(default_factory=list)
    report_id: Optional[str] = None
    confidence: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PipelineState:
    """Internal state passed through the agent pipeline."""
    request_id: str
    user_id: str
    session_id: str
    message: str
    language: str
    channel: str
    
    # Enriched data
    session: Optional[Session] = None
    session_history: Optional[SessionHistory] = None
    user_profile: Optional[EnrichedUserProfile] = None
    user_memory: Optional[UserProfile] = None
    
    # Intent classification
    intent: Optional[IntentResult] = None
    
    # Agent outputs
    budget_data: Optional[Dict[str, Any]] = None
    advice_data: Optional[Dict[str, Any]] = None
    report_data: Optional[Dict[str, Any]] = None
    rag_context: Optional[Dict[str, Any]] = None
    
    # Final response
    final_answer: Optional[str] = None
    citations: List[Dict[str, Any]] = field(default_factory=list)
    
    # Tracking
    agent_path: List[str] = field(default_factory=list)
    errors: Dict[str, str] = field(default_factory=dict)
    timings: Dict[str, float] = field(default_factory=dict)
    started_at: Optional[datetime] = None
    
    def add_agent(self, agent_name: str) -> None:
        """Track agent execution path."""
        self.agent_path.append(agent_name)
    
    def add_error(self, agent_name: str, error: str) -> None:
        """Track agent errors."""
        self.errors[agent_name] = error
    
    def add_timing(self, step_name: str, duration: float) -> None:
        """Track step timings."""
        self.timings[step_name] = duration
    
    def has_errors(self) -> bool:
        """Check if any agent failed."""
        return len(self.errors) > 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging/debugging."""
        return {
            "request_id": self.request_id,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "intent": self.intent.to_dict() if self.intent else None,
            "agent_path": self.agent_path,
            "errors": self.errors,
            "timings": self.timings,
        }


class CoordinatorAgent:
    """
    Coordinator Agent - Orchestrates the multi-agent pipeline.
    
    Uses singleton pattern with lazy initialization of sub-agents.
    Handles message routing, agent execution, and response building.
    """
    
    _instance: Optional["CoordinatorAgent"] = None
    _initialized: bool = False
    
    def __new__(cls, *args, **kwargs) -> "CoordinatorAgent":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(
        self,
        memory_repo: Optional[MemoryRepository] = None,
        profile_service: Optional[ProfileService] = None,
        intent_classifier: Optional[IntentClassifier] = None,
        llm_client: Optional[Any] = None,
    ):
        if self._initialized:
            return
        
        self.logger = logging.getLogger(f"{__name__}.CoordinatorAgent")
        
        # Core dependencies (lazy loaded if not provided)
        self._memory_repo = memory_repo
        self._profile_service = profile_service
        self._intent_classifier = intent_classifier or get_intent_classifier(llm_client)
        self._llm_client = llm_client
        
        # Sub-agents (lazy loaded)
        self._budget_analyzer: Optional[BaseAgent] = None
        self._financial_advisor: Optional[BaseAgent] = None
        self._report_generator: Optional[BaseAgent] = None
        self._rag_agent: Optional[BaseAgent] = None
        
        # Greeting responses for different languages
        self._greeting_responses = {
            "vi": [
                "Xin chào! Tôi là FinSight AI, trợ lý tài chính cá nhân của bạn. Tôi có thể giúp bạn:\n"
                "• Theo dõi chi tiêu và ngân sách\n"
                "• Tư vấn đầu tư và tiết kiệm\n"
                "• Giải đáp kiến thức tài chính\n"
                "• Tạo báo cáo tài chính\n\n"
                "Bạn cần hỗ trợ gì hôm nay?",
                "Chào bạn! FinSight AI sẵn sàng hỗ trợ bạn quản lý tài chính. Bạn muốn hỏi về điều gì?",
            ],
            "en": [
                "Hello! I'm FinSight AI, your personal financial assistant. I can help you with:\n"
                "• Track spending and budgets\n"
                "• Investment and savings advice\n"
                "• Financial knowledge\n"
                "• Financial reports\n\n"
                "How can I help you today?",
            ],
        }
        
        self._out_of_domain_responses = {
            "vi": (
                "Xin lỗi, tôi chỉ có thể hỗ trợ các câu hỏi về tài chính cá nhân. "
                "Bạn có thể hỏi tôi về chi tiêu, ngân sách, đầu tư, tiết kiệm, "
                "hoặc các kiến thức tài chính khác."
            ),
            "en": (
                "I'm sorry, I can only help with personal finance questions. "
                "You can ask me about spending, budgets, investments, savings, "
                "or other financial topics."
            ),
        }
        
        self._initialized = True
        self.logger.info("✅ CoordinatorAgent initialized")
    
    @classmethod
    def reset_instance(cls) -> None:
        """Reset singleton instance (for testing)."""
        cls._instance = None
        cls._initialized = False
    
    # ==================== Lazy Agent Loaders ====================
    
    async def _get_budget_analyzer(self) -> Optional[BaseAgent]:
        """Lazy load BudgetAnalyzer agent."""
        if self._budget_analyzer is None:
            try:
                from app.agents.budget_analyzer_agent import BudgetAnalyzerAgent
                self._budget_analyzer = BudgetAnalyzerAgent()
                self.logger.info("Loaded BudgetAnalyzerAgent")
            except ImportError as e:
                self.logger.warning(f"BudgetAnalyzerAgent not available: {e}")
        return self._budget_analyzer
    
    async def _get_financial_advisor(self) -> Optional[BaseAgent]:
        """Lazy load FinancialAdvisor agent."""
        if self._financial_advisor is None:
            try:
                from app.agents.financial_advisor_agent import FinancialAdvisorAgent
                from app.core.rag_engine_production import production_rag_engine
                self._financial_advisor = FinancialAdvisorAgent(
                    rag_engine=production_rag_engine,
                    llm=self._llm_client
                )
                self.logger.info(f"Loaded FinancialAdvisorAgent (RAG initialized: {production_rag_engine.is_initialized})")
            except ImportError as e:
                self.logger.warning(f"FinancialAdvisorAgent not available: {e}")
        return self._financial_advisor
    
    async def _get_report_generator(self) -> Optional[BaseAgent]:
        """Lazy load ReportGenerator agent."""
        if self._report_generator is None:
            try:
                from app.agents.report_generator_agent import ReportGeneratorAgent
                self._report_generator = ReportGeneratorAgent()
                self.logger.info("Loaded ReportGeneratorAgent")
            except ImportError as e:
                self.logger.warning(f"ReportGeneratorAgent not available: {e}")
        return self._report_generator
    
    async def _get_rag_agent(self) -> Optional[BaseAgent]:
        """Lazy load RAG agent for knowledge retrieval.
        
        Note: RAG is now handled by FinancialAdvisorAgent using ProductionRAGEngine.
        This method is kept for backward compatibility but returns None.
        """
        return None
    
    # ==================== Main Entry Point ====================
    
    @traced("coordinator.handle_message")
    async def handle_message(self, request: AssistantRequest) -> AssistantResponse:
        """
        Main entry point for handling user messages.
        
        Flow:
        1. Initialize state with session and memory
        2. Classify intent
        3. Route based on intent
        4. Execute agent pipeline
        5. Update memory
        6. Build and return response
        """
        request_id = str(uuid.uuid4())[:8]
        start_time = time.perf_counter()
        
        self.logger.info(
            f"[{request_id}] Handling message from user={request.user_id}, "
            f"channel={request.channel}, lang={request.language}"
        )
        
        try:
            # 1. Initialize state
            state = await self._initialize_state(request, request_id)
            state.add_timing("initialize", time.perf_counter() - start_time)
            
            # 2. Classify intent
            classify_start = time.perf_counter()
            state = await self._classify_intent(state)
            state.add_timing("classify", time.perf_counter() - classify_start)
            
            self.logger.info(
                f"[{request_id}] Intent: {state.intent.intent}, "
                f"confidence: {state.intent.confidence:.2f}"
            )
            
            # 3. Handle special intents
            if state.intent.intent == IntentType.GREETING.value:
                return self._handle_greeting(state, request)
            
            if state.intent.intent == IntentType.OUT_OF_DOMAIN.value:
                return self._handle_out_of_domain(state, request)
            
            # 4. Run agent pipeline
            pipeline_start = time.perf_counter()
            state = await self._run_agent_pipeline(state)
            state.add_timing("pipeline", time.perf_counter() - pipeline_start)
            
            # 5. Update memory
            memory_start = time.perf_counter()
            await self._update_memory(state, request)
            state.add_timing("memory_update", time.perf_counter() - memory_start)
            
            # 6. Build response
            response = self._build_response(state, request)
            
            total_time = time.perf_counter() - start_time
            state.add_timing("total", total_time)
            
            self.logger.info(
                f"[{request_id}] Completed in {total_time:.2f}s, "
                f"agents: {state.agent_path}, errors: {list(state.errors.keys())}"
            )
            
            return response
            
        except Exception as e:
            self.logger.error(f"[{request_id}] Pipeline error: {e}", exc_info=True)
            return AssistantResponse(
                answer=self._get_error_response(request.language),
                session_id=request.session_id or str(uuid.uuid4()),
                intent="error",
                confidence=0.0,
                metadata={"error": str(e), "request_id": request_id},
            )
    
    # ==================== State Initialization ====================
    
    async def _initialize_state(
        self,
        request: AssistantRequest,
        request_id: str,
    ) -> PipelineState:
        """Initialize pipeline state with session and user data."""
        # Generate or use existing session ID
        session_id = request.session_id or str(uuid.uuid4())
        
        state = PipelineState(
            request_id=request_id,
            user_id=request.user_id,
            session_id=session_id,
            message=request.message,
            language=request.language,
            channel=request.channel,
            started_at=datetime.utcnow(),
        )
        
        # Load user profile (async, best effort)
        try:
            if self._profile_service:
                state.user_profile = await self._profile_service.get_enriched_profile(
                    user_id=request.user_id
                )
        except Exception as e:
            self.logger.warning(f"[{request_id}] Failed to load user profile: {e}")
        
        # Load session history (async, best effort)
        try:
            if self._memory_repo:
                state.session_history = await self._memory_repo.get_recent_messages(
                    session_id=UUID(session_id),
                    limit=20,
                )
                state.user_memory = await self._memory_repo.get_user_profile(
                    user_id=int(request.user_id),
                )
        except Exception as e:
            self.logger.warning(f"[{request_id}] Failed to load session/memory: {e}")
        
        return state
    
    # ==================== Intent Classification ====================
    
    async def _classify_intent(self, state: PipelineState) -> PipelineState:
        """Classify user message intent."""
        state.intent = await self._intent_classifier.classify(
            message=state.message,
            use_llm_fallback=self._llm_client is not None,
        )
        return state
    
    # ==================== Special Intent Handlers ====================
    
    def _handle_greeting(
        self,
        state: PipelineState,
        request: AssistantRequest,
    ) -> AssistantResponse:
        """Handle greeting messages."""
        import random
        
        lang = request.language if request.language in self._greeting_responses else "vi"
        responses = self._greeting_responses[lang]
        answer = random.choice(responses)
        
        return AssistantResponse(
            answer=answer,
            session_id=state.session_id,
            intent=IntentType.GREETING.value,
            agent_path=["Coordinator"],
            confidence=state.intent.confidence if state.intent else 0.9,
            metadata={"greeting": True},
        )
    
    def _handle_out_of_domain(
        self,
        state: PipelineState,
        request: AssistantRequest,
    ) -> AssistantResponse:
        """Handle out-of-domain messages."""
        lang = request.language if request.language in self._out_of_domain_responses else "vi"
        answer = self._out_of_domain_responses[lang]
        
        return AssistantResponse(
            answer=answer,
            session_id=state.session_id,
            intent=IntentType.OUT_OF_DOMAIN.value,
            agent_path=["Coordinator"],
            confidence=state.intent.confidence if state.intent else 0.6,
            metadata={"out_of_domain": True},
        )
    
    # ==================== Agent Pipeline ====================
    
    @traced("coordinator.run_pipeline")
    async def _run_agent_pipeline(self, state: PipelineState) -> PipelineState:
        """
        Execute the agent pipeline based on intent requirements.
        
        Handles partial failures gracefully - if one agent fails,
        continues with others when possible.
        """
        state.add_agent("Coordinator")
        
        # Budget analysis (if needed)
        if state.intent and state.intent.requires_budget:
            state = await self._run_budget_analyzer(state)
        
        # RAG/Knowledge retrieval for education queries
        if state.intent and state.intent.requires_advice:
            state = await self._run_rag_retrieval(state)
            state = await self._run_financial_advisor(state)
        
        # Report generation (if needed)
        if state.intent and state.intent.requires_report:
            state = await self._run_report_generator(state)
        
        # If no specific agent was run, use RAG for general response
        if len(state.agent_path) == 1:  # Only Coordinator
            state = await self._run_rag_retrieval(state)
            state = await self._run_financial_advisor(state)
        
        return state
    
    async def _run_budget_analyzer(self, state: PipelineState) -> PipelineState:
        """Run BudgetAnalyzer agent with error handling."""
        agent = await self._get_budget_analyzer()
        if agent is None:
            state.add_error("BudgetAnalyzer", "Agent not available")
            return state
        
        try:
            start_time = time.perf_counter()
            
            agent_state = {
                "user_id": state.user_id,
                "message": state.message,
                "user_profile": state.user_profile.to_dict() if state.user_profile else {},
                "detected_entities": state.intent.detected_entities if state.intent else {},
            }
            
            result = await agent(agent_state)
            
            state.budget_data = result.get("budget_analysis", result)
            state.add_agent("BudgetAnalyzer")
            state.add_timing("budget_analyzer", time.perf_counter() - start_time)
            
            self.logger.info(f"[{state.request_id}] BudgetAnalyzer completed")
            
        except Exception as e:
            self.logger.error(f"[{state.request_id}] BudgetAnalyzer failed: {e}")
            state.add_error("BudgetAnalyzer", str(e))
        
        return state
    
    async def _run_rag_retrieval(self, state: PipelineState) -> PipelineState:
        """Run RAG retrieval for context."""
        agent = await self._get_rag_agent()
        if agent is None:
            return state
        
        try:
            start_time = time.perf_counter()
            
            agent_state = {
                "user_message": state.message,
                "agent_trace": [],
            }
            
            result = await agent(agent_state)
            
            state.rag_context = result.get("research_findings", result)
            state.add_agent("RAGRetriever")
            state.add_timing("rag_retrieval", time.perf_counter() - start_time)
            
            self.logger.info(f"[{state.request_id}] RAG retrieval completed")
            
        except Exception as e:
            self.logger.warning(f"[{state.request_id}] RAG retrieval failed: {e}")
            # RAG failure is non-critical, continue without it
        
        return state
    
    async def _run_financial_advisor(self, state: PipelineState) -> PipelineState:
        """Run FinancialAdvisor agent with error handling."""
        agent = await self._get_financial_advisor()
        if agent is None:
            # Fallback: generate response without advisor
            state = await self._generate_fallback_response(state)
            return state
        
        try:
            start_time = time.perf_counter()
            
            agent_state = {
                "user_id": state.user_id,
                "message": state.message,
                "language": state.language,
                "user_profile": state.user_profile.to_dict() if state.user_profile else {},
                "budget_data": state.budget_data,
                "rag_context": state.rag_context,
                "session_history": state.session_history.to_chat_messages() if state.session_history else [],
            }
            
            result = await agent(agent_state)
            
            # Extract advisor_result from agent output
            advisor_result = result.get("advisor_result", {})
            if isinstance(advisor_result, dict):
                state.final_answer = advisor_result.get("answer", "")
                raw_citations = advisor_result.get("citations", [])
            else:
                state.final_answer = result.get("answer", result.get("response", ""))
                raw_citations = result.get("citations", [])
            
            # Convert Citation objects to dicts
            state.citations = []
            for c in raw_citations:
                if hasattr(c, "to_dict"):
                    state.citations.append(c.to_dict())
                elif hasattr(c, "__dict__"):
                    state.citations.append(vars(c))
                elif isinstance(c, dict):
                    state.citations.append(c)
                else:
                    state.citations.append({"text": str(c)})
            
            state.advice_data = result
            state.add_agent("FinancialAdvisor")
            state.add_timing("financial_advisor", time.perf_counter() - start_time)
            
            self.logger.info(f"[{state.request_id}] FinancialAdvisor completed")
            
        except Exception as e:
            self.logger.error(f"[{state.request_id}] FinancialAdvisor failed: {e}")
            state.add_error("FinancialAdvisor", str(e))
            # Try fallback
            state = await self._generate_fallback_response(state)
        
        return state
    
    async def _run_report_generator(self, state: PipelineState) -> PipelineState:
        """Run ReportGenerator agent with error handling."""
        agent = await self._get_report_generator()
        if agent is None:
            state.add_error("ReportGenerator", "Agent not available")
            return state
        
        try:
            start_time = time.perf_counter()
            
            agent_state = {
                "user_id": state.user_id,
                "message": state.message,
                "user_profile": state.user_profile.to_dict() if state.user_profile else {},
                "budget_data": state.budget_data,
                "detected_entities": state.intent.detected_entities if state.intent else {},
            }
            
            result = await agent(agent_state)
            
            state.report_data = result
            if result.get("report_id"):
                state.final_answer = result.get("summary", state.final_answer)
            state.add_agent("ReportGenerator")
            state.add_timing("report_generator", time.perf_counter() - start_time)
            
            self.logger.info(f"[{state.request_id}] ReportGenerator completed")
            
        except Exception as e:
            self.logger.error(f"[{state.request_id}] ReportGenerator failed: {e}")
            state.add_error("ReportGenerator", str(e))
        
        return state
    
    async def _generate_fallback_response(self, state: PipelineState) -> PipelineState:
        """Generate a fallback response when primary agents fail."""
        try:
            from app.core.llm.client import get_llm_client
            
            llm = self._llm_client
            if llm is None:
                llm = await get_llm_client()
            
            if llm is None:
                state.final_answer = self._get_error_response(state.language)
                return state
            
            context = ""
            if state.budget_data:
                context += f"\nBudget data: {state.budget_data}"
            if state.rag_context:
                context += f"\nKnowledge: {state.rag_context}"
            
            system_prompt = (
                "Bạn là FinSight AI, trợ lý tài chính cá nhân. "
                "Trả lời bằng tiếng Việt, ngắn gọn và hữu ích."
            )
            
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"{state.message}\n\nContext:{context}"},
            ]
            
            response = await llm.generate(messages=messages, max_tokens=1000)
            state.final_answer = response.answer if hasattr(response, 'answer') else str(response)
            state.add_agent("FallbackLLM")
            
        except Exception as e:
            self.logger.error(f"[{state.request_id}] Fallback generation failed: {e}")
            state.final_answer = self._get_error_response(state.language)
        
        return state
    
    # ==================== Memory Update ====================
    
    async def _update_memory(
        self,
        state: PipelineState,
        request: AssistantRequest,
    ) -> None:
        """Update session history and user memory after completion."""
        if self._memory_repo is None:
            return
        
        try:
            # Get or create session
            session = state.session
            if session is None:
                session = await self._memory_repo.create_session(
                    user_id=int(request.user_id),
                    title=request.message[:50],
                    session_type="chat",
                    metadata={"channel": request.channel, "language": request.language},
                )
            
            # Add user message
            await self._memory_repo.add_message(
                session=session,
                role=MessageRole.USER,
                content=request.message,
                metadata={
                    "intent": state.intent.to_dict() if state.intent else None,
                    "channel": request.channel,
                },
            )
            
            # Add assistant response
            if state.final_answer:
                await self._memory_repo.add_message(
                    session=session,
                    role=MessageRole.ASSISTANT,
                    content=state.final_answer,
                    metadata={
                        "agent_path": state.agent_path,
                        "citations": state.citations,
                    },
                )
            
            # Extract and store user preferences/facts from conversation
            if state.intent and state.intent.detected_entities:
                await self._extract_and_store_memories(state)
                
        except Exception as e:
            self.logger.warning(f"[{state.request_id}] Memory update failed: {e}")
    
    async def _extract_and_store_memories(self, state: PipelineState) -> None:
        """Extract and store user preferences/facts from the conversation."""
        if self._memory_repo is None:
            return
        
        entities = state.intent.detected_entities if state.intent else {}
        
        # Store category preferences
        if "categories" in entities:
            for category in entities["categories"]:
                await self._memory_repo.remember(
                    user_id=int(state.user_id),
                    memory_type=MemoryType.BEHAVIOR,
                    content=f"Asked about {category} spending",
                    category=MemoryCategory.SPENDING,
                    key=f"query_category_{category}",
                    confidence=0.7,
                )
    
    # ==================== Response Building ====================
    
    def _build_response(
        self,
        state: PipelineState,
        request: AssistantRequest,
    ) -> AssistantResponse:
        """Build the final AssistantResponse from pipeline state."""
        # Determine the final answer
        answer = state.final_answer
        if not answer:
            if state.errors:
                answer = self._get_partial_error_response(state, request.language)
            else:
                answer = self._get_error_response(request.language)
        
        # Get report ID if available
        report_id = None
        if state.report_data:
            report_id = state.report_data.get("report_id")
        
        return AssistantResponse(
            answer=answer,
            session_id=state.session_id,
            intent=state.intent.intent if state.intent else "unknown",
            agent_path=state.agent_path,
            citations=state.citations,
            report_id=report_id,
            confidence=state.intent.confidence if state.intent else 0.0,
            metadata={
                "request_id": state.request_id,
                "timings": state.timings,
                "errors": state.errors if state.errors else None,
                "entities": state.intent.detected_entities if state.intent else None,
            },
        )
    
    def _get_error_response(self, language: str) -> str:
        """Get error response in appropriate language."""
        if language == "en":
            return (
                "I'm sorry, I encountered an error processing your request. "
                "Please try again or rephrase your question."
            )
        return (
            "Xin lỗi, tôi gặp lỗi khi xử lý yêu cầu của bạn. "
            "Vui lòng thử lại hoặc diễn đạt lại câu hỏi."
        )
    
    def _get_partial_error_response(
        self,
        state: PipelineState,
        language: str,
    ) -> str:
        """Get partial error response when some agents failed."""
        if language == "en":
            return (
                "I was able to partially process your request, but encountered some issues. "
                "Here's what I found with the available information."
            )
        
        # If we have some data, mention it
        parts = []
        if state.budget_data:
            parts.append("thông tin ngân sách")
        if state.rag_context:
            parts.append("kiến thức tài chính")
        
        if parts:
            return (
                f"Tôi đã tìm được một số thông tin ({', '.join(parts)}) "
                "nhưng gặp một số vấn đề khi xử lý đầy đủ yêu cầu của bạn."
            )
        
        return self._get_error_response(language)


# ==================== Singleton Instance ====================

_coordinator: Optional[CoordinatorAgent] = None


async def get_coordinator_agent(
    memory_repo: Optional[MemoryRepository] = None,
    profile_service: Optional[ProfileService] = None,
    llm_client: Optional[Any] = None,
) -> CoordinatorAgent:
    """
    Get or create the singleton CoordinatorAgent.
    
    Args:
        memory_repo: Optional MemoryRepository instance
        profile_service: Optional ProfileService instance
        llm_client: Optional LLM client for intent classification fallback
        
    Returns:
        CoordinatorAgent singleton instance
    """
    global _coordinator
    
    if _coordinator is None:
        # Get profile service if not provided
        if profile_service is None:
            try:
                profile_service = await get_profile_service()
            except Exception:
                pass
        
        _coordinator = CoordinatorAgent(
            memory_repo=memory_repo,
            profile_service=profile_service,
            llm_client=llm_client,
        )
    
    return _coordinator


def get_coordinator_sync() -> CoordinatorAgent:
    """
    Get CoordinatorAgent synchronously (assumes already initialized).
    
    Raises:
        RuntimeError: If coordinator has not been initialized
    """
    if _coordinator is None:
        raise RuntimeError(
            "CoordinatorAgent not initialized. "
            "Call get_coordinator_agent() first."
        )
    return _coordinator
