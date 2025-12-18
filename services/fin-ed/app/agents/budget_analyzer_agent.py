"""
Budget Analyzer Agent.

Analyzes user's budget and transaction data using Text2SQL engine.
Generates SQL queries, executes them, and provides human-readable explanations.
"""

import logging
from typing import Any, Dict, Optional

from app.agents.base_agent import BaseAgent
from app.agents.schemas import (
    AgentState, BudgetAnalysisResult, StructuredFinancialData,
    CategoryBreakdown, BudgetStatus
)
from app.core.text2sql.text2sql_engine import Text2SQLEngine, text2sql_engine
from app.core.llm.client import LLMClient, llm_client
from app.core.config import settings

logger = logging.getLogger(__name__)


class BudgetAnalyzerAgent(BaseAgent):
    """
    Agent for analyzing budget and transaction data.
    
    Uses Text2SQL engine to:
    1. Convert natural language queries to SQL
    2. Execute SQL with read-only connection
    3. Generate human-readable explanations of results
    """
    
    def __init__(
        self,
        text2sql: Optional[Text2SQLEngine] = None,
        llm: Optional[LLMClient] = None,
        db_pool=None
    ):
        """
        Initialize Budget Analyzer Agent.
        
        Args:
            text2sql: Text2SQL engine instance
            llm: LLM client for explanation generation
            db_pool: Database connection pool for query execution
        """
        super().__init__(name="BudgetAnalyzerAgent")
        self.text2sql = text2sql or text2sql_engine
        self.llm = llm or llm_client
        self.db_pool = db_pool
        
        if not self.text2sql._initialized:
            self.text2sql.initialize()
    
    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process budget analysis request.
        
        Args:
            state: Agent state dict or AgentState object
            
        Returns:
            Updated state with budget_result
        """
        if isinstance(state, AgentState):
            agent_state = state
        else:
            return await self._process_dict_state(state)
        
        self.logger.info(f"Processing budget query for user {agent_state.user_id}")
        
        try:
            result = await self._analyze_budget(
                user_id=agent_state.user_id,
                message=agent_state.message,
                language=agent_state.language,
                intent=agent_state.intent
            )
            
            new_state = agent_state.with_budget_result(result)
            new_state.current_agent = self.name
            
            if agent_state.intent.requires_advice:
                new_state.next_agent = "FinancialAdvisorAgent"
            elif agent_state.intent.requires_report:
                new_state.next_agent = "ReportGeneratorAgent"
            else:
                new_state.next_agent = None
            
            return new_state.to_dict()
            
        except Exception as e:
            self.logger.error(f"Budget analysis failed: {e}", exc_info=True)
            return agent_state.with_error(str(e)).to_dict()
    
    async def _process_dict_state(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Process when state is a plain dict (backward compatibility)."""
        user_id = state.get("user_id", "")
        message = state.get("message", "")
        language = state.get("language", "vi")
        intent = state.get("intent", {})
        
        try:
            result = await self._analyze_budget(
                user_id=user_id,
                message=message,
                language=language,
                intent=intent
            )
            
            return {
                **state,
                "budget_result": result.to_dict(),
                "current_agent": self.name,
                "next_agent": None  # Coordinator decides routing
            }
            
        except Exception as e:
            self.logger.error(f"Budget analysis failed: {e}", exc_info=True)
            return {
                **state,
                "error": str(e),
                "current_agent": self.name,
                "next_agent": None
            }
    
    async def _analyze_budget(
        self,
        user_id: str,
        message: str,
        language: str,
        intent: Any
    ) -> BudgetAnalysisResult:
        """
        Analyze budget using Text2SQL and generate explanation.
        
        Args:
            user_id: User ID for filtering
            message: Natural language query
            language: Response language
            intent: Intent classification result
            
        Returns:
            BudgetAnalysisResult with SQL results and explanation
        """
        sql_result = await self.text2sql.generate_sql(
            question=message,
            user_id=user_id,
            use_llm=True
        )
        
        if not sql_result.success:
            return BudgetAnalysisResult(
                summary_text=self._get_error_message(language, sql_result.error),
                raw_sql=None,
                rows=[],
                query_type=sql_result.query_type.value if hasattr(sql_result.query_type, 'value') else str(sql_result.query_type),
                explanation=sql_result.explanation,
                time_range=None
            )
        
        rows = await self._execute_sql(sql_result.sql, sql_result.params)
        
        summary_text = await self._generate_summary(
            question=message,
            rows=rows,
            query_type=sql_result.query_type,
            explanation=sql_result.explanation,
            language=language
        )
        
        time_period, _ = self.text2sql.extract_time_filter(message)
        
        structured_data = await self.fetch_user_financial_summary(user_id)
        
        return BudgetAnalysisResult(
            summary_text=summary_text,
            raw_sql=sql_result.sql,
            rows=rows,
            query_type=sql_result.query_type.value if hasattr(sql_result.query_type, 'value') else str(sql_result.query_type),
            explanation=sql_result.explanation,
            time_range=time_period,
            structured_data=structured_data
        )
    
    async def _execute_sql(
        self,
        sql: str,
        params: Dict[str, Any]
    ) -> list:
        """
        Execute SQL query with read-only connection and statement timeout.
        
        Args:
            sql: SQL query string
            params: Query parameters
            
        Returns:
            List of result rows as dicts
        """
        if not self.db_pool:
            self.logger.warning("No database pool configured, returning empty results")
            return []
        
        try:
            converted_sql = sql
            for key in params:
                converted_sql = converted_sql.replace(f":{key}", f"${list(params.keys()).index(key) + 1}")
            
            values = list(params.values())
            timeout_seconds = settings.TEXT2SQL_STATEMENT_TIMEOUT
            
            async with self.db_pool.acquire() as conn:
                await conn.execute(f"SET LOCAL statement_timeout = '{timeout_seconds}s'")
                async with conn.transaction(readonly=True):
                    rows = await conn.fetch(converted_sql, *values)
                    return [dict(row) for row in rows]
                    
        except Exception as e:
            self.logger.error(f"SQL execution failed: {e}", exc_info=True)
            return []
    
    async def _generate_summary(
        self,
        question: str,
        rows: list,
        query_type: Any,
        explanation: str,
        language: str
    ) -> str:
        """
        Generate human-readable summary of query results.
        
        Args:
            question: Original user question
            rows: Query result rows
            query_type: Type of query executed
            explanation: Query explanation
            language: Response language
            
        Returns:
            Human-readable summary text
        """
        if not rows:
            if language == "vi":
                return "Không tìm thấy dữ liệu phù hợp với yêu cầu của bạn."
            return "No data found matching your request."
        
        if not self.llm:
            return self._generate_basic_summary(rows, query_type, language)
        
        try:
            rows_text = self._format_rows_for_llm(rows[:20])
            
            if language == "vi":
                system_prompt = """Bạn là trợ lý phân tích ngân sách. 
Dựa trên dữ liệu được cung cấp, hãy tạo một tóm tắt ngắn gọn, dễ hiểu.
Trả lời bằng tiếng Việt, sử dụng định dạng số tiền VNĐ phù hợp.
Giữ câu trả lời ngắn gọn (2-4 câu) và tập trung vào thông tin quan trọng nhất."""
            else:
                system_prompt = """You are a budget analysis assistant.
Based on the provided data, create a concise, easy-to-understand summary.
Keep the response brief (2-4 sentences) and focus on the most important information."""

            user_prompt = f"""Câu hỏi: {question}
Loại truy vấn: {explanation}

Dữ liệu:
{rows_text}

Hãy tóm tắt kết quả này cho người dùng."""

            response = await self.llm.generate(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,
                max_tokens=300,
                language=language
            )
            
            if response.success:
                return response.answer
            else:
                return self._generate_basic_summary(rows, query_type, language)
                
        except Exception as e:
            self.logger.warning(f"LLM summary generation failed: {e}")
            return self._generate_basic_summary(rows, query_type, language)
    
    def _generate_basic_summary(
        self,
        rows: list,
        query_type: Any,
        language: str
    ) -> str:
        """Generate basic summary without LLM."""
        if not rows:
            if language == "vi":
                return "Không có dữ liệu."
            return "No data available."
        
        if language == "vi":
            if len(rows) == 1:
                row = rows[0]
                if "total_amount" in row:
                    amount = row.get("total_amount", 0)
                    return f"Tổng số tiền: {amount:,.0f} VNĐ"
                return f"Kết quả: {row}"
            return f"Tìm thấy {len(rows)} kết quả."
        else:
            if len(rows) == 1:
                row = rows[0]
                if "total_amount" in row:
                    amount = row.get("total_amount", 0)
                    return f"Total amount: {amount:,.0f} VND"
                return f"Result: {row}"
            return f"Found {len(rows)} results."
    
    def _format_rows_for_llm(self, rows: list) -> str:
        """Format rows as text for LLM consumption."""
        if not rows:
            return "Không có dữ liệu"
        
        lines = []
        for i, row in enumerate(rows, 1):
            parts = []
            for key, value in row.items():
                if isinstance(value, (int, float)):
                    parts.append(f"{key}: {value:,.0f}")
                else:
                    parts.append(f"{key}: {value}")
            lines.append(f"{i}. {', '.join(parts)}")
        
        return "\n".join(lines)
    
    def _get_error_message(self, language: str, error: Optional[str]) -> str:
        """Get localized error message."""
        if language == "vi":
            return f"Không thể phân tích yêu cầu của bạn. {error or ''}"
        return f"Unable to analyze your request. {error or ''}"
    
    async def fetch_user_financial_summary(self, user_id: str) -> Optional[StructuredFinancialData]:
        """
        Fetch comprehensive financial summary for a user.
        
        Args:
            user_id: User ID to fetch data for
            
        Returns:
            StructuredFinancialData with income, expenses, categories, etc.
        """
        if not self.db_pool:
            self.logger.warning("No database pool, cannot fetch financial summary")
            return None
        
        try:
            async with self.db_pool.acquire() as conn:
                income_query = """
                    SELECT COALESCE(SUM(amount), 0) as total_income
                    FROM transactions
                    WHERE user_id = $1 
                    AND type = 'income'
                    AND transaction_date >= date_trunc('month', CURRENT_DATE)
                """
                income_row = await conn.fetchrow(income_query, user_id)
                monthly_income = float(income_row['total_income']) if income_row else 0
                
                expense_query = """
                    SELECT COALESCE(SUM(amount), 0) as total_expense
                    FROM transactions
                    WHERE user_id = $1 
                    AND type = 'expense'
                    AND transaction_date >= date_trunc('month', CURRENT_DATE)
                """
                expense_row = await conn.fetchrow(expense_query, user_id)
                monthly_expense = float(expense_row['total_expense']) if expense_row else 0
                
                category_query = """
                    SELECT 
                        c.name as category_name,
                        COALESCE(SUM(t.amount), 0) as total_amount
                    FROM transactions t
                    JOIN categories c ON t.category_id = c.id
                    WHERE t.user_id = $1 
                    AND t.type = 'expense'
                    AND t.transaction_date >= date_trunc('month', CURRENT_DATE)
                    GROUP BY c.name
                    ORDER BY total_amount DESC
                    LIMIT 5
                """
                category_rows = await conn.fetch(category_query, user_id)
                
                top_categories = []
                for row in category_rows:
                    amount = float(row['total_amount'])
                    percentage = (amount / monthly_expense * 100) if monthly_expense > 0 else 0
                    top_categories.append(CategoryBreakdown(
                        name=row['category_name'],
                        amount=amount,
                        percentage=round(percentage, 1)
                    ))
                
                budget_query = """
                    SELECT 
                        COALESCE(SUM(amount), 0) as total_budget,
                        COALESCE(SUM(spent), 0) as total_spent
                    FROM budgets
                    WHERE user_id = $1
                    AND start_date <= CURRENT_DATE
                    AND end_date >= CURRENT_DATE
                """
                budget_row = await conn.fetchrow(budget_query, user_id)
                
                budget_status = None
                if budget_row and budget_row['total_budget'] > 0:
                    total_budget = float(budget_row['total_budget'])
                    total_spent = float(budget_row['total_spent'])
                    budget_status = BudgetStatus(
                        total=total_budget,
                        spent=total_spent,
                        remaining=total_budget - total_spent
                    )
                
                savings_rate = 0.0
                if monthly_income > 0:
                    savings_rate = ((monthly_income - monthly_expense) / monthly_income) * 100
                
                insights = self._generate_insights(
                    monthly_income, monthly_expense, savings_rate, 
                    top_categories, budget_status
                )
                
                return StructuredFinancialData(
                    monthly_income=monthly_income,
                    monthly_expense=monthly_expense,
                    savings_rate=round(savings_rate, 1),
                    top_categories=top_categories,
                    budget_status=budget_status,
                    insights=insights
                )
                
        except Exception as e:
            self.logger.error(f"Failed to fetch financial summary: {e}", exc_info=True)
            return None
    
    def _generate_insights(
        self,
        income: float,
        expense: float,
        savings_rate: float,
        categories: list,
        budget_status: Optional[BudgetStatus]
    ) -> list:
        """Generate actionable insights from financial data."""
        insights = []
        
        if savings_rate < 10:
            insights.append(f"Tỷ lệ tiết kiệm chỉ {savings_rate:.1f}%, nên tăng lên ít nhất 20%")
        elif savings_rate >= 30:
            insights.append(f"Tỷ lệ tiết kiệm tốt: {savings_rate:.1f}%")
        
        if categories:
            top = categories[0]
            if top.percentage > 40:
                insights.append(f"Chi tiêu {top.name} chiếm {top.percentage:.0f}% - khá cao")
        
        if budget_status:
            usage_rate = (budget_status.spent / budget_status.total * 100) if budget_status.total > 0 else 0
            if usage_rate > 80:
                insights.append(f"Đã sử dụng {usage_rate:.0f}% ngân sách, còn {budget_status.remaining:,.0f} VNĐ")
            elif usage_rate < 50:
                insights.append(f"Ngân sách còn dư: {budget_status.remaining:,.0f} VNĐ ({100-usage_rate:.0f}%)")
        
        if expense > income and income > 0:
            overspend = expense - income
            insights.append(f"⚠️ Chi tiêu vượt thu nhập {overspend:,.0f} VNĐ")
        
        return insights

budget_analyzer_agent = BudgetAnalyzerAgent()
