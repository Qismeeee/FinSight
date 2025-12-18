"""
Text2SQL Engine for Financial Queries.

Converts natural language financial queries to SQL for the FinSight database.
Uses LLM with schema context to generate safe, parameterized queries.
"""

import logging
import re
import hashlib
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

# Vietnamese keyword constants
INCOME_KEYWORD = "thu nhập"

class QueryType(Enum):
    """Types of financial queries."""
    TRANSACTION_SUM = "transaction_sum"
    TRANSACTION_LIST = "transaction_list"
    BUDGET_STATUS = "budget_status"
    CATEGORY_ANALYSIS = "category_analysis"
    TIME_SERIES = "time_series"
    COMPARISON = "comparison"
    UNKNOWN = "unknown"


@dataclass
class Text2SQLResult:
    """Result of Text2SQL conversion."""
    success: bool
    sql: Optional[str]
    params: Dict[str, Any]
    query_type: QueryType
    explanation: str
    error: Optional[str] = None


class Text2SQLEngine:
    """
    Converts natural language financial queries to SQL.
    
    Features:
    - Schema-aware SQL generation
    - Parameterized queries for security
    - Query type classification
    - Vietnamese and English support
    """
    
    # Database schema for financial tables
    SCHEMA = """
    -- User transactions table
    CREATE TABLE transactions (
        id SERIAL PRIMARY KEY,
        user_id UUID NOT NULL,
        amount DECIMAL(15,2) NOT NULL,
        transaction_type VARCHAR(20) CHECK (transaction_type IN ('income', 'expense')),
        category_id INTEGER REFERENCES categories(id),
        description TEXT,
        transaction_date DATE NOT NULL,
        created_at TIMESTAMP DEFAULT NOW()
    );
    
    -- Categories table
    CREATE TABLE categories (
        id SERIAL PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        type VARCHAR(20) CHECK (type IN ('income', 'expense')),
        icon VARCHAR(50),
        color VARCHAR(20),
        is_default BOOLEAN DEFAULT false
    );
    
    -- Budgets table
    CREATE TABLE budgets (
        id SERIAL PRIMARY KEY,
        user_id UUID NOT NULL,
        category_id INTEGER REFERENCES categories(id),
        amount DECIMAL(15,2) NOT NULL,
        period VARCHAR(20) CHECK (period IN ('daily', 'weekly', 'monthly', 'yearly')),
        start_date DATE NOT NULL,
        end_date DATE,
        is_active BOOLEAN DEFAULT true
    );
    
    -- Common categories: ăn uống, đi lại, mua sắm, giải trí, hóa đơn, 
    -- lương, thu nhập phụ, tiết kiệm, đầu tư, giáo dục, sức khỏe
    """
    
    # Query templates for common patterns
    QUERY_TEMPLATES = {
        QueryType.TRANSACTION_SUM: """
            SELECT 
                COALESCE(SUM(t.amount), 0) as total_amount,
                COUNT(*) as transaction_count,
                t.transaction_type
            FROM transactions t
            WHERE t.user_id = :user_id
            {date_filter}
            {category_filter}
            {type_filter}
            GROUP BY t.transaction_type
        """,
        
        QueryType.TRANSACTION_LIST: """
            SELECT 
                t.id,
                t.amount,
                t.transaction_type,
                c.name as category_name,
                t.description,
                t.transaction_date
            FROM transactions t
            LEFT JOIN categories c ON t.category_id = c.id
            WHERE t.user_id = :user_id
            {date_filter}
            {category_filter}
            {type_filter}
            ORDER BY t.transaction_date DESC
            LIMIT :limit
        """,
        
        QueryType.BUDGET_STATUS: """
            SELECT 
                b.id as budget_id,
                c.name as category_name,
                b.amount as budget_amount,
                COALESCE(SUM(t.amount), 0) as spent_amount,
                b.amount - COALESCE(SUM(t.amount), 0) as remaining,
                b.period,
                b.start_date,
                b.end_date
            FROM budgets b
            JOIN categories c ON b.category_id = c.id
            LEFT JOIN transactions t ON 
                t.category_id = b.category_id 
                AND t.user_id = b.user_id
                AND t.transaction_date >= b.start_date
                AND (b.end_date IS NULL OR t.transaction_date <= b.end_date)
            WHERE b.user_id = :user_id AND b.is_active = true
            GROUP BY b.id, c.name, b.amount, b.period, b.start_date, b.end_date
        """,
        
        QueryType.CATEGORY_ANALYSIS: """
            SELECT 
                c.name as category_name,
                c.type as category_type,
                COALESCE(SUM(t.amount), 0) as total_amount,
                COUNT(t.id) as transaction_count,
                ROUND(AVG(t.amount), 2) as avg_amount
            FROM categories c
            LEFT JOIN transactions t ON 
                t.category_id = c.id 
                AND t.user_id = :user_id
                {date_filter}
            WHERE c.type = :category_type OR :category_type IS NULL
            GROUP BY c.id, c.name, c.type
            HAVING COUNT(t.id) > 0
            ORDER BY total_amount DESC
        """,
        
        QueryType.TIME_SERIES: """
            SELECT 
                DATE_TRUNC(:time_unit, t.transaction_date) as period,
                t.transaction_type,
                SUM(t.amount) as total_amount,
                COUNT(*) as transaction_count
            FROM transactions t
            WHERE t.user_id = :user_id
            {date_filter}
            GROUP BY DATE_TRUNC(:time_unit, t.transaction_date), t.transaction_type
            ORDER BY period DESC
        """,
    }
    
    # Vietnamese to English mapping for time periods
    TIME_MAPPINGS = {
        "hôm nay": ("today", "day"),
        "hôm qua": ("yesterday", "day"),
        "tuần này": ("this_week", "week"),
        "tuần trước": ("last_week", "week"),
        "tháng này": ("this_month", "month"),
        "tháng trước": ("last_month", "month"),
        "tháng": ("month", "month"),
        "năm nay": ("this_year", "year"),
        "năm trước": ("last_year", "year"),
        "3 tháng": ("last_3_months", "month"),
        "6 tháng": ("last_6_months", "month"),
        "quý": ("quarter", "month"),
    }
    
    # Category mappings
    CATEGORY_MAPPINGS = {
        "ăn uống": "food",
        "ăn": "food",
        "đồ ăn": "food",
        "nhà hàng": "food",
        "đi lại": "transportation",
        "xăng": "transportation",
        "taxi": "transportation",
        "grab": "transportation",
        "xe": "transportation",
        "mua sắm": "shopping",
        "quần áo": "shopping",
        "giải trí": "entertainment",
        "xem phim": "entertainment",
        "hóa đơn": "bills",
        "điện": "bills",
        "nước": "bills",
        "internet": "bills",
        "lương": "salary",
        "thu nhập": "income",
        "tiết kiệm": "savings",
        "đầu tư": "investment",
        "giáo dục": "education",
        "sức khỏe": "health",
        "y tế": "health",
    }
    
    def __init__(self):
        self.llm_client = None
        self._initialized = False
    
    def initialize(self):
        """Initialize the Text2SQL engine."""
        if self._initialized:
            return
        
        try:
            from app.core.llm.client import LLMClient
            self.llm_client = LLMClient()
            self._initialized = True
            logger.info("Text2SQL engine initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Text2SQL engine: {e}")
            raise
    
    def classify_query(self, question: str) -> QueryType:
        """Classify the type of financial query."""
        question_lower = question.lower()
        
        # Sum/total queries
        sum_keywords = ["tổng", "bao nhiêu", "chi tiêu", INCOME_KEYWORD, "đã tiêu", "đã chi", "total", "sum"]
        if any(kw in question_lower for kw in sum_keywords):
            return QueryType.TRANSACTION_SUM
        
        # List queries
        list_keywords = ["danh sách", "liệt kê", "những gì", "giao dịch", "list", "show"]
        if any(kw in question_lower for kw in list_keywords):
            return QueryType.TRANSACTION_LIST
        
        # Budget queries
        budget_keywords = ["ngân sách", "budget", "còn lại", "vượt", "limit"]
        if any(kw in question_lower for kw in budget_keywords):
            return QueryType.BUDGET_STATUS
        
        # Category analysis
        category_keywords = ["theo danh mục", "category", "phân loại", "loại chi tiêu"]
        if any(kw in question_lower for kw in category_keywords):
            return QueryType.CATEGORY_ANALYSIS
        
        # Time series
        time_keywords = ["theo tháng", "theo tuần", "xu hướng", "trend", "biến động"]
        if any(kw in question_lower for kw in time_keywords):
            return QueryType.TIME_SERIES
        
        return QueryType.UNKNOWN
    
    def extract_time_filter(self, question: str) -> Tuple[Optional[str], Optional[str]]:
        """Extract time filter from question."""
        question_lower = question.lower()
        
        for vi_time, (en_time, unit) in self.TIME_MAPPINGS.items():
            if vi_time in question_lower:
                return en_time, unit
        
        # Check for specific month mentions
        import re
        month_match = re.search(r'tháng\s*(\d+)', question_lower)
        if month_match:
            return f"month_{month_match.group(1)}", "month"
        
        return None, None
    
    def extract_category(self, question: str) -> Optional[str]:
        """Extract category from question."""
        question_lower = question.lower()
        
        for vi_cat, en_cat in self.CATEGORY_MAPPINGS.items():
            if vi_cat in question_lower:
                return en_cat
        
        return None
    
    def build_date_filter(self, time_period: Optional[str]) -> str:
        """Build SQL date filter from time period."""
        if not time_period:
            return ""
        
        filters = {
            "today": "AND t.transaction_date = CURRENT_DATE",
            "yesterday": "AND t.transaction_date = CURRENT_DATE - INTERVAL '1 day'",
            "this_week": "AND t.transaction_date >= DATE_TRUNC('week', CURRENT_DATE)",
            "last_week": "AND t.transaction_date >= DATE_TRUNC('week', CURRENT_DATE) - INTERVAL '1 week' AND t.transaction_date < DATE_TRUNC('week', CURRENT_DATE)",
            "this_month": "AND t.transaction_date >= DATE_TRUNC('month', CURRENT_DATE)",
            "last_month": "AND t.transaction_date >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 month' AND t.transaction_date < DATE_TRUNC('month', CURRENT_DATE)",
            "this_year": "AND t.transaction_date >= DATE_TRUNC('year', CURRENT_DATE)",
            "last_year": "AND t.transaction_date >= DATE_TRUNC('year', CURRENT_DATE) - INTERVAL '1 year' AND t.transaction_date < DATE_TRUNC('year', CURRENT_DATE)",
            "last_3_months": "AND t.transaction_date >= CURRENT_DATE - INTERVAL '3 months'",
            "last_6_months": "AND t.transaction_date >= CURRENT_DATE - INTERVAL '6 months'",
        }
        
        return filters.get(time_period, "")
    
    async def generate_sql(
        self,
        question: str,
        user_id: str,
        use_llm: bool = False
    ) -> Text2SQLResult:
        """
        Generate SQL from natural language question.
        
        Args:
            question: Natural language question
            user_id: User ID for filtering
            use_llm: Whether to use LLM for complex queries
            
        Returns:
            Text2SQLResult with generated SQL
        """
        try:
            # Classify query type
            query_type = self.classify_query(question)
            
            # Extract filters
            time_period, time_unit = self.extract_time_filter(question)
            category = self.extract_category(question)
            
            # Build date filter
            date_filter = self.build_date_filter(time_period)
            
            # Build category filter (use subquery for templates without JOIN)
            category_filter = ""
            if category:
                if query_type in [QueryType.TRANSACTION_SUM, QueryType.TIME_SERIES]:
                    # These templates don't have a JOIN to categories, use subquery
                    category_filter = (
                        "AND t.category_id IN ("
                        "  SELECT cat.id FROM categories cat "
                        f" WHERE LOWER(cat.name) LIKE '%{category}%'"
                        ")"
                    )
                else:
                    # TRANSACTION_LIST, CATEGORY_ANALYSIS have JOIN with alias 'c'
                    category_filter = f"AND LOWER(c.name) LIKE '%{category}%'"
            
            # Build type filter
            type_filter = ""
            if "chi tiêu" in question.lower() or "chi" in question.lower():
                type_filter = "AND t.transaction_type = 'expense'"
            elif INCOME_KEYWORD in question.lower() or "lương" in question.lower():
                type_filter = "AND t.transaction_type = 'income'"
            
            # Get template
            if query_type == QueryType.UNKNOWN:
                if use_llm and self.llm_client:
                    return await self._generate_with_llm(question, user_id)
                else:
                    return Text2SQLResult(
                        success=False,
                        sql=None,
                        params={"user_id": user_id},
                        query_type=query_type,
                        explanation="Không thể phân loại câu hỏi",
                        error="Unknown query type"
                    )
            
            template = self.QUERY_TEMPLATES.get(query_type)
            if not template:
                return Text2SQLResult(
                    success=False,
                    sql=None,
                    params={"user_id": user_id},
                    query_type=query_type,
                    explanation="Không tìm thấy mẫu truy vấn",
                    error="No template for query type"
                )
            
            # Build SQL
            sql = template.format(
                date_filter=date_filter,
                category_filter=category_filter,
                type_filter=type_filter
            )
            
            # Clean up SQL
            sql = re.sub(r'\s+', ' ', sql.strip())
            
            # Build params
            params = {
                "user_id": user_id,
                "limit": 50,
            }
            
            if query_type == QueryType.TIME_SERIES:
                params["time_unit"] = time_unit or "month"
            if query_type == QueryType.CATEGORY_ANALYSIS:
                params["category_type"] = "expense" if "chi" in question.lower() else None
            
            # Generate explanation
            explanation = self._generate_explanation(query_type, time_period, category)
            
            return Text2SQLResult(
                success=True,
                sql=sql,
                params=params,
                query_type=query_type,
                explanation=explanation
            )
            
        except Exception as e:
            logger.error(f"Text2SQL error: {e}", exc_info=True)
            return Text2SQLResult(
                success=False,
                sql=None,
                params={"user_id": user_id},
                query_type=QueryType.UNKNOWN,
                explanation="Lỗi khi tạo truy vấn",
                error=str(e)
            )
    
    def _validate_llm_sql(self, sql: str) -> Optional[str]:
        """
        Strict validation for LLM-generated SQL.
        
        - Only single SELECT statement
        - No dangerous DML/DDL keywords
        - Must contain a parameterized user_id filter
        - No multi-statement via ';'
        
        Returns error message if invalid, None if valid.
        """
        sql_clean = re.sub(r'\s+', ' ', sql.strip())
        sql_upper = sql_clean.upper()
        
        # 1) Statement type: must start with SELECT
        if not sql_upper.startswith("SELECT"):
            return "Only SELECT queries are allowed"
        
        # 2) Reject multiple statements: allow at most one trailing ';'
        stripped = sql_clean.rstrip()
        if ';' in stripped[:-1]:
            return "Multiple SQL statements are not allowed"
        
        # 3) Forbid dangerous DML/DDL keywords
        dangerous_pattern = r'\b(DELETE|INSERT|UPDATE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|MERGE|CALL|EXECUTE|EXEC|REPLACE|COPY|IMPORT)\b'
        if re.search(dangerous_pattern, sql_upper):
            return "Only read-only SELECT queries are allowed"
        
        # 4) Require a parameterized user_id filter
        sql_lower = sql_clean.lower()
        user_filter_patterns = [
            r'\buser_id\s*=\s*:\w+\b',          # user_id = :user_id
            r'\b\w+\.user_id\s*=\s*:\w+\b',     # t.user_id = :user_id
            r'\buser_id\s*=\s*\$\d+\b',         # user_id = $1
            r'\b\w+\.user_id\s*=\s*\$\d+\b',    # t.user_id = $1
        ]
        
        if not any(re.search(p, sql_lower) for p in user_filter_patterns):
            return "Query must filter by user_id using a parameter (e.g. user_id = :user_id)"
        
        return None
    
    async def _generate_with_llm(self, question: str, user_id: str) -> Text2SQLResult:
        """Generate SQL using LLM for complex queries."""
        if not self.llm_client:
            return Text2SQLResult(
                success=False,
                sql=None,
                params={"user_id": user_id},
                query_type=QueryType.UNKNOWN,
                explanation="LLM không khả dụng",
                error="LLM client not available"
            )
        
        prompt = f"""Given the following database schema for a Vietnamese financial app:

{self.SCHEMA}

Convert this natural language question to a safe, parameterized SQL query:
Question: {question}

Requirements:
1. Always filter by user_id = :user_id
2. Use parameterized queries (no direct value injection)
3. Only SELECT queries are allowed
4. Return only the SQL, no explanations

SQL:"""
        
        try:
            response = await self.llm_client.generate(
                prompt=prompt,
                temperature=0.1,
                max_tokens=500
            )
            
            if response.success:
                sql = response.answer.strip()
                
                # Strict validation of LLM-generated SQL
                validation_error = self._validate_llm_sql(sql)
                if validation_error:
                    return Text2SQLResult(
                        success=False,
                        sql=None,
                        params={"user_id": user_id},
                        query_type=QueryType.UNKNOWN,
                        explanation="Truy vấn không hợp lệ",
                        error=validation_error,
                    )
                
                return Text2SQLResult(
                    success=True,
                    sql=sql,
                    params={"user_id": user_id},
                    query_type=QueryType.UNKNOWN,
                    explanation="Truy vấn được tạo bởi AI",
                )
            else:
                return Text2SQLResult(
                    success=False,
                    sql=None,
                    params={"user_id": user_id},
                    query_type=QueryType.UNKNOWN,
                    explanation="Không thể tạo truy vấn",
                    error=response.error
                )
        except Exception as e:
            return Text2SQLResult(
                success=False,
                sql=None,
                params={"user_id": user_id},
                query_type=QueryType.UNKNOWN,
                explanation="Lỗi khi tạo truy vấn",
                error=str(e)
            )
    
    def _generate_explanation(
        self,
        query_type: QueryType,
        time_period: Optional[str],
        category: Optional[str]
    ) -> str:
        """Generate human-readable explanation of the query."""
        explanations = {
            QueryType.TRANSACTION_SUM: "Tính tổng giao dịch",
            QueryType.TRANSACTION_LIST: "Liệt kê giao dịch",
            QueryType.BUDGET_STATUS: "Kiểm tra tình trạng ngân sách",
            QueryType.CATEGORY_ANALYSIS: "Phân tích theo danh mục",
            QueryType.TIME_SERIES: "Phân tích xu hướng theo thời gian",
        }
        
        base = explanations.get(query_type, "Truy vấn dữ liệu")
        
        if time_period:
            time_labels = {
                "today": "hôm nay",
                "yesterday": "hôm qua",
                "this_week": "tuần này",
                "last_week": "tuần trước",
                "this_month": "tháng này",
                "last_month": "tháng trước",
                "this_year": "năm nay",
                "last_3_months": "3 tháng gần đây",
                "last_6_months": "6 tháng gần đây",
            }
            base += f" ({time_labels.get(time_period, time_period)})"
        
        if category:
            base += f" - danh mục: {category}"
        
        return base


# Global instance
text2sql_engine = Text2SQLEngine()
