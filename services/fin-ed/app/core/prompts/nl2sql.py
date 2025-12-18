"""
NL2SQL Prompt Builder for Vietnamese Financial Queries.

Features:
- Schema-aware prompt generation
- Vietnamese language understanding
- Query validation and safety
- Result explanation
"""

import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class TableSchema:
    """Database table schema information."""
    name: str
    description: str
    columns: Dict[str, str]  # column_name -> description
    sample_values: Dict[str, List[str]] = None  # column_name -> sample values
    
    def to_prompt_string(self) -> str:
        """Convert schema to prompt-friendly format."""
        lines = [f"📊 Bảng: {self.name}"]
        lines.append(f"   Mô tả: {self.description}")
        lines.append("   Cột:")
        
        for col, desc in self.columns.items():
            line = f"   - {col}: {desc}"
            if self.sample_values and col in self.sample_values:
                samples = ", ".join(self.sample_values[col][:3])
                line += f" (VD: {samples})"
            lines.append(line)
        
        return "\n".join(lines)


class NL2SQLPromptBuilder:
    """
    Builder for NL2SQL prompts with Vietnamese financial context.
    
    Features:
    - Schema injection
    - Vietnamese query patterns
    - Safety validation
    - Query explanation
    """
    
    # Common Vietnamese query patterns
    QUERY_PATTERNS = {
        "count": [
            "bao nhiêu", "có bao nhiêu", "số lượng", 
            "đếm", "tổng số"
        ],
        "sum": [
            "tổng", "tổng cộng", "tổng số tiền",
            "bao nhiêu tiền"
        ],
        "average": [
            "trung bình", "bình quân", "trung bình cộng"
        ],
        "max": [
            "cao nhất", "lớn nhất", "nhiều nhất", "max"
        ],
        "min": [
            "thấp nhất", "nhỏ nhất", "ít nhất", "min"
        ],
        "group": [
            "theo", "phân theo", "nhóm theo", "chia theo"
        ],
        "filter_time": [
            "trong tháng", "trong năm", "từ ngày", "đến ngày",
            "tháng này", "năm nay", "tuần này", "hôm nay"
        ],
        "compare": [
            "so với", "so sánh", "khác biệt", "thay đổi"
        ],
        "list": [
            "danh sách", "liệt kê", "cho xem", "hiển thị"
        ],
    }
    
    # FinSight database schema
    FINSIGHT_SCHEMAS = [
        TableSchema(
            name="transactions",
            description="Giao dịch tài chính của người dùng",
            columns={
                "id": "ID giao dịch",
                "user_id": "ID người dùng",
                "amount": "Số tiền (VND)",
                "type": "Loại: income/expense",
                "category_id": "ID danh mục",
                "description": "Mô tả giao dịch",
                "transaction_date": "Ngày giao dịch",
                "created_at": "Ngày tạo"
            },
            sample_values={
                "type": ["income", "expense"],
                "amount": ["100000", "500000", "1000000"]
            }
        ),
        TableSchema(
            name="categories",
            description="Danh mục chi tiêu",
            columns={
                "id": "ID danh mục",
                "name": "Tên danh mục",
                "type": "Loại: income/expense",
                "icon": "Icon hiển thị",
                "color": "Màu sắc"
            },
            sample_values={
                "name": ["Lương", "Ăn uống", "Di chuyển", "Mua sắm"],
                "type": ["income", "expense"]
            }
        ),
        TableSchema(
            name="budgets",
            description="Ngân sách theo danh mục",
            columns={
                "id": "ID ngân sách",
                "user_id": "ID người dùng",
                "category_id": "ID danh mục",
                "amount": "Số tiền ngân sách",
                "period": "Kỳ: monthly/weekly/yearly",
                "start_date": "Ngày bắt đầu",
                "end_date": "Ngày kết thúc"
            },
            sample_values={
                "period": ["monthly", "weekly", "yearly"]
            }
        ),
        TableSchema(
            name="users",
            description="Thông tin người dùng",
            columns={
                "id": "ID người dùng",
                "email": "Email",
                "full_name": "Họ tên",
                "created_at": "Ngày tạo tài khoản"
            }
        ),
        TableSchema(
            name="savings_goals",
            description="Mục tiêu tiết kiệm",
            columns={
                "id": "ID mục tiêu",
                "user_id": "ID người dùng",
                "name": "Tên mục tiêu",
                "target_amount": "Số tiền mục tiêu",
                "current_amount": "Số tiền hiện tại",
                "deadline": "Hạn hoàn thành"
            },
            sample_values={
                "name": ["Mua nhà", "Du lịch", "Quỹ khẩn cấp"]
            }
        ),
    ]
    
    def __init__(self, schemas: Optional[List[TableSchema]] = None):
        """
        Initialize NL2SQL builder.
        
        Args:
            schemas: List of table schemas (uses default if None)
        """
        self.schemas = schemas or self.FINSIGHT_SCHEMAS
    
    def build_schema_context(self) -> str:
        """Build schema context for prompt."""
        lines = ["DATABASE SCHEMA:"]
        for schema in self.schemas:
            lines.append(schema.to_prompt_string())
            lines.append("")
        return "\n".join(lines)
    
    def detect_query_type(self, query: str) -> Dict[str, bool]:
        """
        Detect query type from Vietnamese text.
        
        Args:
            query: Vietnamese query
            
        Returns:
            Dict of detected patterns
        """
        query_lower = query.lower()
        detected = {}
        
        for pattern_type, keywords in self.QUERY_PATTERNS.items():
            detected[pattern_type] = any(kw in query_lower for kw in keywords)
        
        return detected
    
    def build_nl2sql_prompt(
        self,
        query: str,
        user_id: Optional[str] = None,
        additional_context: Optional[str] = None
    ) -> tuple[str, str]:
        """
        Build NL2SQL prompt.
        
        Args:
            query: Vietnamese natural language query
            user_id: Optional user ID for filtering
            additional_context: Optional additional context
            
        Returns:
            Tuple of (system_prompt, user_prompt)
        """
        patterns = self.detect_query_type(query)
        
        system_prompt = """Bạn là chuyên gia SQL cho hệ thống quản lý tài chính cá nhân FinSight.

VAI TRÒ:
- Chuyển đổi câu hỏi tiếng Việt sang SQL
- Đảm bảo query an toàn và tối ưu
- Giải thích kết quả dễ hiểu

QUY TẮC AN TOÀN:
1. CHỈ tạo SELECT queries
2. KHÔNG dùng DROP, DELETE, UPDATE, INSERT
3. Luôn filter theo user_id nếu có
4. Giới hạn kết quả với LIMIT
5. Sử dụng parameterized queries

""" + self.build_schema_context()
        
        # Build user prompt
        user_prompt_parts = [f"CÂU HỎI: {query}"]
        
        if user_id:
            user_prompt_parts.append(f"\nUSER_ID: {user_id}")
        
        # Add pattern hints
        active_patterns = [k for k, v in patterns.items() if v]
        if active_patterns:
            user_prompt_parts.append(f"\nLOẠI QUERY PHÁT HIỆN: {', '.join(active_patterns)}")
        
        if additional_context:
            user_prompt_parts.append(f"\nNGỮ CẢNH BỔ SUNG:\n{additional_context}")
        
        user_prompt_parts.append("""
HƯỚNG DẪN:
1. Phân tích câu hỏi và xác định bảng cần query
2. Xác định các điều kiện lọc (WHERE)
3. Xác định aggregation nếu cần (SUM, COUNT, AVG, ...)
4. Xác định grouping nếu cần (GROUP BY)
5. Thêm ORDER BY và LIMIT phù hợp

TRẢ VỀ FORMAT JSON:
```json
{
  "sql": "SELECT ...",
  "explanation_vi": "Giải thích bằng tiếng Việt...",
  "tables_used": ["table1", "table2"],
  "estimated_complexity": "simple|medium|complex",
  "warnings": ["warning1", "warning2"]
}
```

TẠO QUERY:""")
        
        user_prompt = "\n".join(user_prompt_parts)
        
        return system_prompt, user_prompt
    
    def validate_sql(self, sql: str) -> tuple[bool, List[str]]:
        """
        Validate SQL query for safety.
        
        Args:
            sql: SQL query string
            
        Returns:
            Tuple of (is_valid, list_of_errors)
        """
        errors = []
        sql_upper = sql.upper()
        
        # Check for dangerous keywords
        dangerous = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "TRUNCATE", "EXEC", "EXECUTE"]
        for keyword in dangerous:
            if keyword in sql_upper:
                errors.append(f"Không cho phép keyword: {keyword}")
        
        # Must be SELECT
        if not sql_upper.strip().startswith("SELECT"):
            errors.append("Query phải bắt đầu bằng SELECT")
        
        # Check for SQL injection patterns
        injection_patterns = ["--", ";--", "/*", "*/", "UNION SELECT", "OR 1=1", "OR '1'='1'"]
        for pattern in injection_patterns:
            if pattern.upper() in sql_upper:
                errors.append(f"Phát hiện pattern injection: {pattern}")
        
        return len(errors) == 0, errors
    
    def build_explanation_prompt(
        self,
        sql: str,
        results: List[Dict],
        original_query: str
    ) -> str:
        """
        Build prompt to explain SQL results in Vietnamese.
        
        Args:
            sql: Executed SQL query
            results: Query results
            original_query: Original Vietnamese question
            
        Returns:
            Explanation prompt
        """
        result_preview = str(results[:5]) if len(results) > 5 else str(results)
        
        return f"""NHIỆM VỤ: Giải thích kết quả SQL bằng tiếng Việt dễ hiểu

CÂU HỎI GỐC: {original_query}

SQL ĐÃ THỰC HIỆN:
```sql
{sql}
```

KẾT QUẢ (preview):
{result_preview}

TỔNG SỐ DÒNG: {len(results)}

HÃY GIẢI THÍCH:
1. Trả lời trực tiếp câu hỏi
2. Tóm tắt kết quả quan trọng
3. Đưa ra insight nếu có
4. Đề xuất hành động (nếu phù hợp)

GIẢI THÍCH:"""
