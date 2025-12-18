import re
import hashlib
import secrets
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.schemas.report import (
    NL2SQLRequest, NL2SQLResponse, SecurityAnalysis, 
    ChartSpecification, ChartType, AxisType, Aggregation
)
from app.models.query_cache import QueryCache


class NLProcessor:
    """Natural Language to SQL processor with security validation"""
    
    def __init__(self):
        # Common financial table mappings
        self.table_mappings = {
            'transactions': 'transactions',
            'spending': 'transactions',
            'expenses': 'transactions',
            'income': 'transactions',
            'categories': 'categories',
            'budgets': 'budgets',
            'accounts': 'accounts',
            'goals': 'goals',
            'users': 'users'
        }
        
        # Safe column mappings
        self.column_mappings = {
            'amount': 'amount',
            'date': 'transaction_date',
            'category': 'category_name',
            'description': 'description',
            'account': 'account_name',
            'type': 'transaction_type'
        }
        
        # Query patterns for common requests
        self.query_patterns = [
            {
                'pattern': r'spending.*by.*category.*(\d+).*months?',
                'template': '''
                    SELECT c.name as category, 
                           SUM(t.amount) as total_amount,
                           COUNT(*) as transaction_count
                    FROM transactions t
                    JOIN categories c ON t.category_id = c.id
                    WHERE t.user_id = $user_id
                      AND t.transaction_type = 'expense'
                      AND t.transaction_date >= CURRENT_DATE - INTERVAL '{months} months'
                    GROUP BY c.name
                    ORDER BY total_amount DESC
                ''',
                'chart_type': ChartType.PIE
            },
            {
                'pattern': r'monthly.*spending.*trend',
                'template': '''
                    SELECT DATE_TRUNC('month', t.transaction_date) as month,
                           SUM(t.amount) as total_spending
                    FROM transactions t
                    WHERE t.user_id = $user_id
                      AND t.transaction_type = 'expense'
                      AND t.transaction_date >= CURRENT_DATE - INTERVAL '12 months'
                    GROUP BY DATE_TRUNC('month', t.transaction_date)
                    ORDER BY month
                ''',
                'chart_type': ChartType.LINE
            },
            {
                'pattern': r'top.*(\d+).*categories',
                'template': '''
                    SELECT c.name as category,
                           SUM(t.amount) as total_amount
                    FROM transactions t
                    JOIN categories c ON t.category_id = c.id
                    WHERE t.user_id = $user_id
                      AND t.transaction_type = 'expense'
                      AND t.transaction_date >= CURRENT_DATE - INTERVAL '3 months'
                    GROUP BY c.name
                    ORDER BY total_amount DESC
                    LIMIT {limit}
                ''',
                'chart_type': ChartType.BAR
            }
        ]
    
    async def process_nl_query(
        self, 
        request: NL2SQLRequest, 
        user_id: str, 
        db: Session
    ) -> NL2SQLResponse:
        """Process natural language query and return SQL with security analysis"""
        
        # Clean and normalize the query
        normalized_query = self._normalize_query(request.query)
        
        # Generate SQL from natural language
        sql_query, interpretation = self._generate_sql(normalized_query, request)
        
        # Perform security analysis
        security_analysis = self._analyze_security(sql_query, user_id)
        
        if not security_analysis.is_safe:
            raise ValueError(f"Query rejected: {'; '.join(security_analysis.warnings)}")
        
        # Apply user constraints
        constrained_sql = self._apply_user_constraints(sql_query, user_id)
        
        # Generate preview data
        preview_data, estimated_rows = await self._generate_preview(
            constrained_sql, user_id, db
        )
        
        # Generate chart recommendation
        chart_recommendation = self._recommend_chart(constrained_sql, preview_data)
        
        # Create execution token
        execution_token = self._create_execution_token(
            constrained_sql, user_id, security_analysis, db
        )
        
        return NL2SQLResponse(
            interpreted_query=interpretation,
            sql_query=constrained_sql,
            preview_data=preview_data,
            estimated_rows=estimated_rows,
            chart_recommendation=chart_recommendation,
            security_analysis=security_analysis,
            execution_token=execution_token
        )
    
    def _normalize_query(self, query: str) -> str:
        """Normalize the natural language query"""
        # Convert to lowercase and remove extra spaces
        normalized = re.sub(r'\s+', ' ', query.lower().strip())
        
        # Remove common words that don't affect meaning
        stop_words = ['show', 'me', 'my', 'the', 'a', 'an', 'please', 'can', 'you']
        words = normalized.split()
        filtered_words = [word for word in words if word not in stop_words]
        
        return ' '.join(filtered_words)
    
    def _generate_sql(self, query: str, request: NL2SQLRequest) -> Tuple[str, str]:
        """Generate SQL query from natural language"""
        
        # Try to match against common patterns
        for pattern_def in self.query_patterns:
            match = re.search(pattern_def['pattern'], query)
            if match:
                template = pattern_def['template']
                
                # Extract parameters from the match
                if 'months' in pattern_def['pattern']:
                    months = match.group(1) if match.groups() else '3'
                    sql = template.format(months=months)
                elif 'limit' in pattern_def['pattern']:
                    limit = match.group(1) if match.groups() else '10'
                    sql = template.format(limit=limit)
                else:
                    sql = template
                
                interpretation = f"Analyzing {query} using pattern: {pattern_def['pattern']}"
                return sql.strip(), interpretation
        
        # Fallback: generate basic spending analysis
        sql = '''
            SELECT c.name as category,
                   SUM(t.amount) as total_amount,
                   COUNT(*) as transaction_count
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            WHERE t.user_id = $user_id
              AND t.transaction_type = 'expense'
              AND t.transaction_date >= CURRENT_DATE - INTERVAL '3 months'
            GROUP BY c.name
            ORDER BY total_amount DESC
            LIMIT 10
        '''
        
        interpretation = f"Interpreting '{request.query}' as a spending analysis by category"
        return sql.strip(), interpretation
    
    def _analyze_security(self, sql: str, user_id: str) -> SecurityAnalysis:
        """Analyze SQL query for security risks"""
        warnings = []
        constraints_applied = []
        
        # Check for dangerous operations
        dangerous_patterns = [
            (r'\b(DELETE|DROP|TRUNCATE|ALTER|CREATE)\b', "Destructive operations not allowed"),
            (r'\b(INFORMATION_SCHEMA|pg_)\b', "System table access not allowed"),
            (r'--', "SQL comments not allowed"),
            (r'/\*.*?\*/', "SQL block comments not allowed"),
            (r';.*', "Multiple statements not allowed"),
            (r'\b(UNION|UNION ALL)\b', "UNION operations require validation"),
        ]
        
        sql_upper = sql.upper()
        for pattern, message in dangerous_patterns:
            if re.search(pattern, sql_upper):
                warnings.append(message)
        
        # Check for user constraints
        if '$user_id' not in sql and 'user_id' not in sql.lower():
            warnings.append("Query must be constrained to current user")
        
        # Apply constraints
        if 'LIMIT' not in sql_upper:
            constraints_applied.append("Added result limit for performance")
        
        if 'WHERE' in sql_upper and 'user_id' in sql.lower():
            constraints_applied.append("User data access constraint applied")
        
        is_safe = len(warnings) == 0
        
        return SecurityAnalysis(
            is_safe=is_safe,
            constraints_applied=constraints_applied,
            warnings=warnings
        )
    
    def _apply_user_constraints(self, sql: str, user_id: str) -> str:
        """Apply user-specific constraints to SQL"""
        # Replace user placeholder
        constrained_sql = sql.replace('$user_id', f"'{user_id}'")
        
        # Add limit if not present
        if 'LIMIT' not in constrained_sql.upper():
            constrained_sql += '\nLIMIT 1000'
        
        return constrained_sql
    
    async def _generate_preview(
        self, 
        sql: str, 
        user_id: str, 
        db: Session
    ) -> Tuple[List[Dict], int]:
        """Generate preview data for the query"""
        try:
            # For preview, we'll return mock data
            # In a real implementation, you'd execute a limited version of the query
            preview_data = [
                {"category": "Food & Dining", "total_amount": 450.75, "transaction_count": 12},
                {"category": "Transportation", "total_amount": 230.50, "transaction_count": 8},
                {"category": "Entertainment", "total_amount": 180.25, "transaction_count": 5},
                {"category": "Shopping", "total_amount": 320.00, "transaction_count": 7},
                {"category": "Utilities", "total_amount": 150.00, "transaction_count": 3}
            ]
            
            estimated_rows = len(preview_data)
            
            return preview_data, estimated_rows
            
        except Exception as e:
            # Return empty preview on error
            return [], 0
    
    def _recommend_chart(
        self, 
        sql: str, 
        preview_data: List[Dict]
    ) -> Optional[ChartSpecification]:
        """Recommend appropriate chart type based on query and data"""
        
        if not preview_data:
            return None
        
        # Analyze the data structure
        sample_row = preview_data[0]
        columns = list(sample_row.keys())
        
        # Determine chart type based on columns
        if 'category' in columns and 'total_amount' in columns:
            return ChartSpecification(
                type=ChartType.PIE,
                title="Spending by Category",
                series=[{
                    "field": "total_amount",
                    "label": "Amount",
                    "color": "#8884d8"
                }]
            )
        elif 'month' in columns or 'date' in columns:
            return ChartSpecification(
                type=ChartType.LINE,
                title="Spending Trend Over Time",
                x_axis={
                    "field": "month" if "month" in columns else "date",
                    "label": "Time Period",
                    "type": AxisType.TEMPORAL
                },
                y_axis={
                    "field": "total_spending" if "total_spending" in columns else "total_amount",
                    "label": "Amount",
                    "type": AxisType.NUMERICAL
                }
            )
        else:
            return ChartSpecification(
                type=ChartType.BAR,
                title="Financial Analysis",
                aggregation=Aggregation.SUM
            )
    
    def _create_execution_token(
        self, 
        sql: str, 
        user_id: str, 
        security_analysis: SecurityAnalysis,
        db: Session
    ) -> str:
        """Create secure execution token for query"""
        
        # Generate unique token
        token = secrets.token_urlsafe(32)
        
        # Create hash of SQL for caching
        query_hash = hashlib.sha256(sql.encode()).hexdigest()
        
        # Store in cache with expiration
        cache_entry = QueryCache(
            user_id=user_id,
            query_hash=query_hash,
            sql_query=sql,
            execution_token=token,
            security_analysis=security_analysis.dict(),
            expires_at=datetime.utcnow() + timedelta(minutes=30),
            is_used=False
        )
        
        db.add(cache_entry)
        db.commit()
        
        return token