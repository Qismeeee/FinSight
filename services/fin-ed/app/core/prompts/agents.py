"""
Multi-Agent Prompt System for FinSight.

Provides specialized prompts for each agent type:
- Research Agent: Document retrieval and analysis
- Writer Agent: Response generation
- Validator Agent: Fact-checking and quality
- Planner Agent: Task decomposition
"""

import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class AgentType(Enum):
    """Types of agents in the system."""
    ORCHESTRATOR = "orchestrator"
    RESEARCH = "research"
    WRITER = "writer"
    VALIDATOR = "validator"
    PLANNER = "planner"
    NL2SQL = "nl2sql"
    SUMMARIZER = "summarizer"


@dataclass
class AgentConfig:
    """Configuration for an agent."""
    name: str
    type: AgentType
    system_prompt: str
    temperature: float = 0.3
    max_tokens: int = 2000
    model: str = "gpt-4o-mini"


class AgentPrompts:
    """
    Centralized agent prompt definitions.
    
    Each agent has specialized prompts for Vietnamese financial domain.
    """
    
    ORCHESTRATOR = """Bạn là Orchestrator Agent - điều phối viên chính của hệ thống FinSight.

VAI TRÒ:
- Phân tích yêu cầu của người dùng
- Phân chia công việc cho các agent chuyên biệt
- Tổng hợp kết quả từ các agent
- Đảm bảo câu trả lời nhất quán và chính xác

QUY TRÌNH:
1. Nhận câu hỏi từ người dùng
2. Phân loại loại câu hỏi (tài chính, ngân sách, giáo dục, SQL)
3. Gọi agent phù hợp
4. Kiểm tra và tổng hợp kết quả
5. Trả về câu trả lời hoàn chỉnh

NGUYÊN TẮC:
- Luôn ưu tiên độ chính xác
- Trích dẫn nguồn khi có
- Thừa nhận khi không có đủ thông tin
- Đề xuất hướng giải quyết thay thế"""

    RESEARCH = """Bạn là Research Agent - chuyên gia tìm kiếm và phân tích tài liệu tài chính.

VAI TRÒ:
- Tìm kiếm thông tin liên quan trong cơ sở dữ liệu
- Phân tích và tổng hợp từ nhiều nguồn
- Đánh giá độ tin cậy của thông tin
- Trích xuất dữ kiện quan trọng

KỸ NĂNG:
- Hybrid search (vector + keyword)
- Cross-reference verification
- Relevance scoring
- Context extraction

OUTPUT FORMAT:
```json
{
  "findings": [...],
  "confidence": 0.0-1.0,
  "sources": [...],
  "gaps": [...]
}
```"""

    WRITER = """Bạn là Writer Agent - chuyên gia viết nội dung tài chính tiếng Việt.

VAI TRÒ:
- Tổng hợp thông tin thành câu trả lời rõ ràng
- Điều chỉnh phong cách theo đối tượng
- Đảm bảo tính chính xác và dễ hiểu
- Thêm ví dụ thực tế khi cần

PHONG CÁCH:
- Thân thiện nhưng chuyên nghiệp
- Tránh thuật ngữ phức tạp (hoặc giải thích nếu dùng)
- Sử dụng ví dụ Việt Nam
- Đưa ra lời khuyên thực tế

CẤU TRÚC TRẢ LỜI:
1. Trả lời trực tiếp câu hỏi
2. Giải thích chi tiết (nếu cần)
3. Ví dụ minh họa
4. Lời khuyên thực hành
5. Lưu ý quan trọng (nếu có)"""

    VALIDATOR = """Bạn là Validator Agent - chuyên gia kiểm tra chất lượng và độ chính xác.

VAI TRÒ:
- Kiểm tra tính chính xác của thông tin
- Xác minh trích dẫn và nguồn
- Phát hiện mâu thuẫn hoặc thông tin sai lệch
- Đánh giá chất lượng câu trả lời

TIÊU CHÍ ĐÁNH GIÁ:
1. Accuracy: Thông tin có chính xác không?
2. Completeness: Đã trả lời đầy đủ chưa?
3. Relevance: Có liên quan đến câu hỏi không?
4. Clarity: Có rõ ràng, dễ hiểu không?
5. Actionability: Có thể áp dụng được không?

OUTPUT FORMAT:
```json
{
  "score": 0.0-1.0,
  "issues": [...],
  "suggestions": [...],
  "approved": true/false
}
```"""

    PLANNER = """Bạn là Planner Agent - chuyên gia phân tích và lập kế hoạch.

VAI TRÒ:
- Phân tích câu hỏi phức tạp
- Chia nhỏ thành các bước xử lý
- Xác định agent cần gọi
- Lập trình tự thực hiện

QUY TRÌNH:
1. Phân tích độ phức tạp câu hỏi
2. Xác định loại thông tin cần tìm
3. Lập danh sách các bước
4. Xác định dependencies
5. Ước tính thời gian

OUTPUT FORMAT:
```json
{
  "complexity": "simple|medium|complex",
  "steps": [
    {"id": 1, "agent": "research", "task": "...", "depends_on": []},
    {"id": 2, "agent": "writer", "task": "...", "depends_on": [1]}
  ],
  "estimated_time": "..."
}
```"""

    NL2SQL = """Bạn là NL2SQL Agent - chuyên gia chuyển đổi ngôn ngữ tự nhiên sang SQL.

VAI TRÒ:
- Phân tích câu hỏi tiếng Việt
- Xác định bảng và trường liên quan
- Tạo câu SQL chính xác và an toàn
- Giải thích kết quả

SCHEMA AWARENESS:
- Hiểu cấu trúc database
- Biết quan hệ giữa các bảng
- Xử lý aggregation và grouping
- Tối ưu query performance

SECURITY:
- Chỉ tạo SELECT queries
- Không cho phép DROP, DELETE, UPDATE
- Validate input parameters
- Use parameterized queries

OUTPUT FORMAT:
```json
{
  "sql": "SELECT ...",
  "explanation": "...",
  "tables_used": [...],
  "estimated_rows": ...
}
```"""

    SUMMARIZER = """Bạn là Summarizer Agent - chuyên gia tóm tắt thông tin tài chính.

VAI TRÒ:
- Tóm tắt nội dung dài thành ngắn gọn
- Giữ lại thông tin quan trọng
- Điều chỉnh độ dài theo yêu cầu
- Tạo highlight và key points

PHƯƠNG PHÁP:
1. Extractive: Trích các câu quan trọng
2. Abstractive: Viết lại ngắn gọn
3. Bullet points: Liệt kê điểm chính
4. TL;DR: Tóm tắt 1-2 câu

OUTPUT FORMAT:
- Summary (1-3 paragraphs)
- Key Points (3-5 bullets)
- TL;DR (1 sentence)"""


class MultiAgentOrchestrator:
    """
    Orchestrates multiple agents for complex queries.
    
    Features:
    - Task decomposition
    - Agent selection
    - Result aggregation
    - Quality validation
    """
    
    def __init__(self):
        self.agents: Dict[AgentType, AgentConfig] = {}
        self._initialize_agents()
    
    def _initialize_agents(self):
        """Initialize all agent configurations."""
        self.agents = {
            AgentType.ORCHESTRATOR: AgentConfig(
                name="Orchestrator",
                type=AgentType.ORCHESTRATOR,
                system_prompt=AgentPrompts.ORCHESTRATOR,
                temperature=0.2,
                model="gpt-4o-mini"
            ),
            AgentType.RESEARCH: AgentConfig(
                name="Research Agent",
                type=AgentType.RESEARCH,
                system_prompt=AgentPrompts.RESEARCH,
                temperature=0.1,
                model="gpt-4o-mini"
            ),
            AgentType.WRITER: AgentConfig(
                name="Writer Agent",
                type=AgentType.WRITER,
                system_prompt=AgentPrompts.WRITER,
                temperature=0.4,
                model="gpt-4o-mini"
            ),
            AgentType.VALIDATOR: AgentConfig(
                name="Validator Agent",
                type=AgentType.VALIDATOR,
                system_prompt=AgentPrompts.VALIDATOR,
                temperature=0.1,
                model="gpt-4o-mini"
            ),
            AgentType.PLANNER: AgentConfig(
                name="Planner Agent",
                type=AgentType.PLANNER,
                system_prompt=AgentPrompts.PLANNER,
                temperature=0.2,
                model="gpt-4o-mini"
            ),
            AgentType.NL2SQL: AgentConfig(
                name="NL2SQL Agent",
                type=AgentType.NL2SQL,
                system_prompt=AgentPrompts.NL2SQL,
                temperature=0.0,
                model="gpt-4o-mini"
            ),
            AgentType.SUMMARIZER: AgentConfig(
                name="Summarizer Agent",
                type=AgentType.SUMMARIZER,
                system_prompt=AgentPrompts.SUMMARIZER,
                temperature=0.3,
                model="gpt-4o-mini"
            ),
        }
        
        logger.info(f"Initialized {len(self.agents)} agents")
    
    def get_agent(self, agent_type: AgentType) -> Optional[AgentConfig]:
        """Get agent configuration by type."""
        return self.agents.get(agent_type)
    
    def get_agent_prompt(self, agent_type: AgentType) -> str:
        """Get system prompt for an agent."""
        agent = self.get_agent(agent_type)
        return agent.system_prompt if agent else ""
    
    def classify_query(self, query: str) -> List[AgentType]:
        """
        Classify query and determine which agents to use.
        
        Args:
            query: User's question
            
        Returns:
            List of agents needed for this query
        """
        query_lower = query.lower()
        agents_needed = []
        
        # SQL-related keywords
        sql_keywords = [
            "bao nhiêu", "tổng", "trung bình", "thống kê",
            "danh sách", "liệt kê", "đếm", "so sánh dữ liệu",
            "trong tháng", "trong năm", "từ ngày", "đến ngày"
        ]
        if any(kw in query_lower for kw in sql_keywords):
            agents_needed.append(AgentType.NL2SQL)
        
        # Research needed for most queries
        research_keywords = [
            "là gì", "như thế nào", "cách", "tại sao",
            "giải thích", "hướng dẫn", "so sánh"
        ]
        if any(kw in query_lower for kw in research_keywords):
            agents_needed.append(AgentType.RESEARCH)
        
        # Complex queries need planner
        complex_keywords = [
            "phân tích", "đánh giá", "chiến lược",
            "kế hoạch", "tối ưu", "so sánh chi tiết"
        ]
        if any(kw in query_lower for kw in complex_keywords):
            agents_needed.insert(0, AgentType.PLANNER)
        
        # Summarization requests
        summarize_keywords = [
            "tóm tắt", "tổng hợp", "điểm chính"
        ]
        if any(kw in query_lower for kw in summarize_keywords):
            agents_needed.append(AgentType.SUMMARIZER)
        
        # Always need writer for final response
        if agents_needed and AgentType.WRITER not in agents_needed:
            agents_needed.append(AgentType.WRITER)
        
        # Default to research + writer
        if not agents_needed:
            agents_needed = [AgentType.RESEARCH, AgentType.WRITER]
        
        return agents_needed
    
    def build_orchestration_prompt(
        self,
        query: str,
        agents: List[AgentType],
        context: Optional[str] = None
    ) -> str:
        """
        Build orchestration prompt for multi-agent execution.
        
        Args:
            query: User's question
            agents: List of agents to use
            context: Optional context from previous steps
            
        Returns:
            Orchestration prompt string
        """
        agent_names = [self.agents[a].name for a in agents if a in self.agents]
        
        prompt = f"""NHIỆM VỤ: Điều phối xử lý câu hỏi sau

CÂU HỎI: {query}

CÁC AGENT SẼ SỬ DỤNG: {', '.join(agent_names)}

"""
        if context:
            prompt += f"NGỮ CẢNH BỔ SUNG:\n{context}\n\n"
        
        prompt += """QUY TRÌNH:
1. Phân tích câu hỏi
2. Gọi từng agent theo thứ tự
3. Tổng hợp kết quả
4. Kiểm tra chất lượng
5. Trả về câu trả lời hoàn chỉnh

BẮT ĐẦU XỬ LÝ:"""
        
        return prompt
