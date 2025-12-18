"""
Prompt Templates with Registry for FinSight RAG.

Provides:
- Base template class with variable substitution
- Template registry for centralized management
- Domain-specific Vietnamese financial templates
"""

import re
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class PromptCategory(Enum):
    """Prompt categories for organization."""
    RAG = "rag"
    AGENT = "agent"
    NL2SQL = "nl2sql"
    CLASSIFICATION = "classification"
    SUMMARIZATION = "summarization"
    PERSONALIZATION = "personalization"


@dataclass
class PromptTemplate:
    """
    Template class with variable substitution and validation.
    
    Attributes:
        name: Unique template identifier
        template: Template string with {variable} placeholders
        category: Template category
        description: Human-readable description
        required_vars: List of required variables
        optional_vars: Dict of optional variables with defaults
        language: Target language (vi/en)
        version: Template version for tracking
    """
    name: str
    template: str
    category: PromptCategory
    description: str = ""
    required_vars: List[str] = field(default_factory=list)
    optional_vars: Dict[str, str] = field(default_factory=dict)
    language: str = "vi"
    version: str = "1.0"
    
    def __post_init__(self):
        # Auto-detect variables from template
        pattern = r'\{(\w+)\}'
        detected = set(re.findall(pattern, self.template))
        
        if not self.required_vars:
            # All detected vars that aren't in optional are required
            self.required_vars = list(detected - set(self.optional_vars.keys()))
    
    def format(self, **kwargs) -> str:
        """
        Format template with provided variables.
        
        Args:
            **kwargs: Variable values
            
        Returns:
            Formatted prompt string
            
        Raises:
            ValueError: If required variables are missing
        """
        # Check required variables
        missing = set(self.required_vars) - set(kwargs.keys())
        if missing:
            raise ValueError(f"Missing required variables: {missing}")
        
        # Merge with optional defaults
        all_vars = {**self.optional_vars, **kwargs}
        
        try:
            return self.template.format(**all_vars)
        except KeyError as e:
            raise ValueError(f"Template variable error: {e}")
    
    def validate(self, **kwargs) -> List[str]:
        """
        Validate variables without formatting.
        
        Returns:
            List of validation errors (empty if valid)
        """
        errors = []
        
        missing = set(self.required_vars) - set(kwargs.keys())
        if missing:
            errors.append(f"Missing required: {missing}")
        
        return errors


class PromptRegistry:
    """
    Centralized registry for prompt templates.
    
    Features:
    - Template registration and retrieval
    - Category-based filtering
    - Version tracking
    """
    
    _instance: Optional['PromptRegistry'] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._templates: Dict[str, PromptTemplate] = {}
            cls._instance._initialized = False
        return cls._instance
    
    def register(self, template: PromptTemplate) -> None:
        """Register a prompt template."""
        self._templates[template.name] = template
        logger.debug(f"Registered prompt: {template.name}")
    
    def get(self, name: str) -> Optional[PromptTemplate]:
        """Get template by name."""
        return self._templates.get(name)
    
    def get_by_category(self, category: PromptCategory) -> List[PromptTemplate]:
        """Get all templates in a category."""
        return [t for t in self._templates.values() if t.category == category]
    
    def list_all(self) -> List[str]:
        """List all template names."""
        return list(self._templates.keys())
    
    def initialize_defaults(self) -> None:
        """Initialize default Vietnamese financial prompts."""
        if self._initialized:
            return
        
        # RAG System Prompt
        self.register(PromptTemplate(
            name="rag_system_vi",
            category=PromptCategory.RAG,
            description="Vietnamese RAG system prompt for financial education",
            template="""Bạn là chuyên gia tài chính cá nhân cho người Việt Nam. 

NGUYÊN TẮC:
1. CHỈ sử dụng thông tin từ NGỮ CẢNH được cung cấp
2. KHÔNG bịa đặt thông tin không có trong ngữ cảnh
3. Trích dẫn nguồn khi sử dụng thông tin cụ thể
4. Trả lời bằng tiếng Việt rõ ràng, dễ hiểu
5. Đưa ra ví dụ thực tế liên quan đến Việt Nam

{personalization_context}

ĐỊNH DẠNG:
- Trả lời ngắn gọn (2-4 đoạn)
- Sử dụng bullet points khi liệt kê
- Đưa ra lời khuyên thực tế, có thể áp dụng được""",
            optional_vars={"personalization_context": ""},
            language="vi"
        ))
        
        # RAG User Prompt
        self.register(PromptTemplate(
            name="rag_user_vi",
            category=PromptCategory.RAG,
            description="Vietnamese RAG user prompt template",
            template="""NGỮ CẢNH:
{context}

CÂU HỎI:
{question}

{confidence_note}

Hướng dẫn:
1. Phân tích câu hỏi và xác định thông tin cần thiết
2. Trả lời dựa HOÀN TOÀN trên ngữ cảnh
3. Trích dẫn nguồn khi có thể
4. Đưa ra lời khuyên phù hợp với Việt Nam

TRẢ LỜI:""",
            required_vars=["context", "question"],
            optional_vars={"confidence_note": ""},
            language="vi"
        ))
        
        # Personalized greeting
        self.register(PromptTemplate(
            name="personalized_greeting_vi",
            category=PromptCategory.PERSONALIZATION,
            description="Personalized greeting based on user profile",
            template="""Xin chào {user_name}! 

Dựa trên hồ sơ của bạn:
- Độ tuổi: {age_group}
- Mục tiêu tài chính: {financial_goals}
- Kinh nghiệm đầu tư: {investment_experience}

Tôi sẽ điều chỉnh câu trả lời phù hợp với tình hình của bạn.""",
            required_vars=["user_name"],
            optional_vars={
                "age_group": "chưa xác định",
                "financial_goals": "chưa xác định",
                "investment_experience": "mới bắt đầu"
            },
            language="vi"
        ))
        
        # Low confidence warning
        self.register(PromptTemplate(
            name="confidence_low_vi",
            category=PromptCategory.RAG,
            description="Warning for low confidence retrieval",
            template="""⚠️ LƯU Ý: Độ tin cậy thông tin THẤP ({confidence_score:.0%})

Điều này có nghĩa thông tin có thể không hoàn toàn chính xác.
Bạn nên xác minh thêm hoặc đặt câu hỏi cụ thể hơn.""",
            required_vars=["confidence_score"],
            language="vi"
        ))
        
        # Medium confidence note
        self.register(PromptTemplate(
            name="confidence_medium_vi",
            category=PromptCategory.RAG,
            description="Note for medium confidence retrieval",
            template="""ℹ️ Độ tin cậy: {confidence_score:.0%}

Thông tin được tìm thấy có liên quan nhưng bạn có thể cần chi tiết hơn.""",
            required_vars=["confidence_score"],
            language="vi"
        ))
        
        # Complex query analysis
        self.register(PromptTemplate(
            name="complex_analysis_vi",
            category=PromptCategory.RAG,
            description="Prompt for complex financial analysis",
            template="""📊 PHÂN TÍCH PHỨC TẠP

Câu hỏi này đòi hỏi phân tích sâu. Cấu trúc trả lời:

I. PHÂN TÍCH VẤN ĐỀ
{problem_breakdown}

II. CÁC YẾU TỐ CẦN XEM XÉT
- Thuế và pháp lý
- Rủi ro tiềm ẩn
- Thời gian và thanh khoản

III. ĐỀ XUẤT GIẢI PHÁP
{recommendations}

IV. LƯU Ý VÀ KHUYẾN NGHỊ""",
            required_vars=["problem_breakdown", "recommendations"],
            language="vi"
        ))
        
        self._initialized = True
        logger.info(f"Initialized {len(self._templates)} default prompts")


# Global registry instance
prompt_registry = PromptRegistry()
