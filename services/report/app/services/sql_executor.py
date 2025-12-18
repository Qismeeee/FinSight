import json
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.schemas.report import (
    ExecuteQueryRequest, ReportResponse, ReportSummary, 
    ChartSpecification, DataTimeframe
)
from app.models.query_cache import QueryCache
from app.models.report import Report, ReportType


class SQLExecutor:
    """Secure SQL execution service with reporting capabilities"""
    
    def __init__(self):
        # Mock database for demonstration
        self.mock_data = {
            'transactions': [
                {
                    'id': '1',
                    'user_id': 'user1',
                    'amount': 25.50,
                    'category_name': 'Food & Dining',
                    'transaction_date': '2024-09-15',
                    'transaction_type': 'expense',
                    'description': 'Coffee shop'
                },
                {
                    'id': '2', 
                    'user_id': 'user1',
                    'amount': 150.00,
                    'category_name': 'Transportation',
                    'transaction_date': '2024-09-14',
                    'transaction_type': 'expense',
                    'description': 'Gas station'
                },
                {
                    'id': '3',
                    'user_id': 'user1', 
                    'amount': 75.25,
                    'category_name': 'Entertainment',
                    'transaction_date': '2024-09-13',
                    'transaction_type': 'expense',
                    'description': 'Movie theater'
                },
                {
                    'id': '4',
                    'user_id': 'user1',
                    'amount': 320.00,
                    'category_name': 'Shopping',
                    'transaction_date': '2024-09-12',
                    'transaction_type': 'expense',
                    'description': 'Department store'
                },
                {
                    'id': '5',
                    'user_id': 'user1',
                    'amount': 95.00,
                    'category_name': 'Utilities',
                    'transaction_date': '2024-09-11',
                    'transaction_type': 'expense',
                    'description': 'Electric bill'
                }
            ]
        }
    
    async def execute_query(
        self, 
        request: ExecuteQueryRequest, 
        user_id: str, 
        db: Session
    ) -> ReportResponse:
        """Execute validated SQL query and generate report"""
        
        # Validate execution token
        cache_entry = self._validate_token(request.execution_token, user_id, db)
        if not cache_entry:
            raise ValueError("Invalid or expired execution token")
        
        if cache_entry.is_used:
            raise ValueError("Execution token has already been used")
        
        # Mark token as used
        cache_entry.is_used = True
        db.commit()
        
        # Execute the SQL query
        query_results = await self._execute_sql_safely(
            cache_entry.sql_query, 
            user_id
        )
        
        # Generate report summary and insights
        summary = self._generate_summary(query_results)
        
        # Determine chart configuration
        chart_config = None
        if request.include_chart and cache_entry.chart_recommendation:
            chart_config = cache_entry.chart_recommendation
            if request.chart_customization:
                chart_config = self._apply_chart_customization(
                    chart_config, 
                    request.chart_customization
                )
        
        # Create and save report
        report = Report(
            user_id=user_id,
            title=request.report_title or "Financial Analysis Report",
            report_type=ReportType.CUSTOM,
            sql_query=cache_entry.sql_query,
            data=query_results,
            summary=summary.dict() if summary else None,
            chart_config=chart_config,
            generated_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(days=30),
            row_count=len(query_results),
            data_start_date=self._extract_start_date(query_results),
            data_end_date=self._extract_end_date(query_results)
        )
        
        db.add(report)
        db.commit()
        db.refresh(report)
        
        return ReportResponse(
            report_id=str(report.id),
            title=report.title,
            data=query_results,
            summary=summary,
            chart=ChartSpecification(**chart_config) if chart_config else None,
            generated_at=report.generated_at,
            expires_at=report.expires_at
        )
    
    def _validate_token(
        self, 
        token: str, 
        user_id: str, 
        db: Session
    ) -> Optional[QueryCache]:
        """Validate execution token"""
        cache_entry = db.query(QueryCache).filter(
            QueryCache.execution_token == token,
            QueryCache.user_id == user_id,
            QueryCache.expires_at > datetime.utcnow()
        ).first()
        
        return cache_entry
    
    async def _execute_sql_safely(
        self, 
        sql_query: str, 
        user_id: str
    ) -> List[Dict[str, Any]]:
        """Execute SQL query safely with proper constraints"""
        
        try:
            # For demonstration, we'll simulate SQL execution with mock data
            # In a real implementation, you would execute against the actual database
            
            # Parse the query to understand what data to return
            if 'category' in sql_query.lower() and 'sum' in sql_query.lower():
                # Spending by category query
                category_totals = {}
                category_counts = {}
                
                for transaction in self.mock_data['transactions']:
                    if transaction['user_id'] == user_id:
                        category = transaction['category_name']
                        amount = transaction['amount']
                        
                        category_totals[category] = category_totals.get(category, 0) + amount
                        category_counts[category] = category_counts.get(category, 0) + 1
                
                results = []
                for category, total in category_totals.items():
                    results.append({
                        'category': category,
                        'total_amount': total,
                        'transaction_count': category_counts[category]
                    })
                
                # Sort by total amount descending
                results.sort(key=lambda x: x['total_amount'], reverse=True)
                return results[:10]  # Limit to top 10
            
            elif 'month' in sql_query.lower() or 'date_trunc' in sql_query.lower():
                # Monthly trend query
                monthly_totals = {}
                
                for transaction in self.mock_data['transactions']:
                    if transaction['user_id'] == user_id:
                        date_str = transaction['transaction_date']
                        month = date_str[:7]  # YYYY-MM format
                        amount = transaction['amount']
                        
                        monthly_totals[month] = monthly_totals.get(month, 0) + amount
                
                results = []
                for month, total in sorted(monthly_totals.items()):
                    results.append({
                        'month': month,
                        'total_spending': total
                    })
                
                return results
            
            else:
                # Default: return recent transactions
                user_transactions = [
                    t for t in self.mock_data['transactions'] 
                    if t['user_id'] == user_id
                ]
                return user_transactions[:50]  # Limit to 50 records
                
        except Exception as e:
            # Log the error and return empty results
            print(f"SQL execution error: {e}")
            return []
    
    def _generate_summary(
        self, 
        query_results: List[Dict[str, Any]]
    ) -> Optional[ReportSummary]:
        """Generate summary and insights from query results"""
        
        if not query_results:
            return None
        
        total_rows = len(query_results)
        insights = []
        
        # Generate insights based on data structure
        sample_row = query_results[0]
        
        if 'total_amount' in sample_row:
            total_spending = sum(
                row.get('total_amount', 0) for row in query_results
            )
            insights.append(f"Total spending analyzed: ${total_spending:,.2f}")
            
            if 'category' in sample_row:
                top_category = max(query_results, key=lambda x: x.get('total_amount', 0))
                insights.append(f"Highest spending category: {top_category.get('category')}")
                
                if len(query_results) > 1:
                    avg_per_category = total_spending / len(query_results)
                    insights.append(f"Average spending per category: ${avg_per_category:,.2f}")
        
        elif 'transaction_date' in sample_row:
            insights.append(f"Analyzed {total_rows} transactions")
            
            # Find date range
            dates = [row.get('transaction_date') for row in query_results if row.get('transaction_date')]
            if dates:
                min_date = min(dates)
                max_date = max(dates)
                insights.append(f"Date range: {min_date} to {max_date}")
        
        # Extract timeframe
        timeframe = None
        if query_results and any('date' in str(key).lower() for key in query_results[0].keys()):
            timeframe = self._extract_timeframe(query_results)
        
        return ReportSummary(
            total_rows=total_rows,
            key_insights=insights,
            data_timeframe=timeframe
        )
    
    def _extract_timeframe(
        self, 
        query_results: List[Dict[str, Any]]
    ) -> Optional[DataTimeframe]:
        """Extract date timeframe from query results"""
        
        dates = []
        for row in query_results:
            for key, value in row.items():
                if 'date' in key.lower() and value:
                    try:
                        if isinstance(value, str):
                            # Try to parse date string
                            if len(value) == 10:  # YYYY-MM-DD
                                date_obj = datetime.strptime(value, '%Y-%m-%d').date()
                            elif len(value) == 7:  # YYYY-MM
                                date_obj = datetime.strptime(value + '-01', '%Y-%m-%d').date()
                            else:
                                continue
                        elif hasattr(value, 'date'):
                            date_obj = value.date()
                        else:
                            continue
                        dates.append(date_obj)
                    except (ValueError, AttributeError):
                        continue
        
        if dates:
            return DataTimeframe(
                start_date=min(dates),
                end_date=max(dates)
            )
        
        return None
    
    def _extract_start_date(self, query_results: List[Dict[str, Any]]) -> Optional[datetime]:
        """Extract earliest date from results"""
        timeframe = self._extract_timeframe(query_results)
        if timeframe and timeframe.start_date:
            return datetime.combine(timeframe.start_date, datetime.min.time())
        return None
    
    def _extract_end_date(self, query_results: List[Dict[str, Any]]) -> Optional[datetime]:
        """Extract latest date from results"""
        timeframe = self._extract_timeframe(query_results)
        if timeframe and timeframe.end_date:
            return datetime.combine(timeframe.end_date, datetime.min.time())
        return None
    
    def _apply_chart_customization(
        self, 
        base_config: Dict[str, Any], 
        customization: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Apply user chart customizations to base configuration"""
        
        config = base_config.copy()
        
        if customization.get('chart_type'):
            config['type'] = customization['chart_type']
        
        if customization.get('title'):
            config['title'] = customization['title']
        
        if customization.get('color_scheme') and customization.get('custom_colors'):
            # Apply custom colors to series
            if 'series' in config and customization['custom_colors']:
                for i, series in enumerate(config['series']):
                    if i < len(customization['custom_colors']):
                        series['color'] = customization['custom_colors'][i]
        
        return config