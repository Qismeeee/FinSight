"""
Text2SQL Evaluation
Implements Section 5.3: TEXT2SQL EVALUATION

Metrics:
- Execution Accuracy: % of queries that return correct results
- Query Match: Exact/normalized SQL matching
"""

import asyncio
import logging
import re
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import numpy as np

from app.core.evaluation.framework import (
    EvaluationFramework, EvaluationConfig, EvaluationComponent,
    Text2SQLEvaluationMetrics
)
from app.core.text2sql.text2sql_engine import Text2SQLEngine

logger = logging.getLogger(__name__)


@dataclass
class Text2SQLTestExample:
    """Single Text2SQL test example"""
    question: str
    expected_sql: str
    expected_result: Optional[Any] = None  # Expected query result
    schema_context: Optional[str] = None
    difficulty: str = "medium"  # easy, medium, hard
    sql_operations: List[str] = None  # e.g., ['SELECT', 'JOIN', 'GROUP BY']


class Text2SQLEvaluator:
    """Text2SQL system evaluator"""
    
    def __init__(self, config: EvaluationConfig):
        self.config = config
        self.framework = EvaluationFramework(config)
        self.text2sql_engine = Text2SQLEngine()
        self.results: List[Text2SQLEvaluationMetrics] = []
    
    def normalize_sql(self, sql: str) -> str:
        """Normalize SQL for comparison (remove whitespace, case, etc.)"""
        # Remove extra whitespace
        sql = re.sub(r'\s+', ' ', sql.strip())
        # Convert to uppercase
        sql = sql.upper()
        # Remove trailing semicolons
        sql = sql.rstrip(';')
        return sql
    
    def sql_match(self, generated: str, expected: str, exact: bool = False) -> bool:
        """
        Check if generated SQL matches expected SQL.
        
        Args:
            generated: Generated SQL query
            expected: Expected SQL query
            exact: If True, use exact match; else normalized match
        
        Returns:
            True if match, False otherwise
        """
        if exact:
            return generated.strip() == expected.strip()
        else:
            gen_norm = self.normalize_sql(generated)
            exp_norm = self.normalize_sql(expected)
            return gen_norm == exp_norm
    
    async def execute_sql(self, sql: str) -> Tuple[bool, Any, Optional[str]]:
        """
        Execute SQL query and return result.
        
        Returns:
            (success, result, error_message)
        """
        try:
            # Use database connection from config
            from app.core.database_async import get_db_pool
            pool = await get_db_pool()
            
            async with pool.acquire() as conn:
                result = await conn.fetch(sql)
                return True, result, None
        except Exception as e:
            logger.error(f"SQL execution failed: {e}")
            return False, None, str(e)
    
    async def evaluate_query(
        self,
        example: Text2SQLTestExample
    ) -> Text2SQLEvaluationMetrics:
        """Evaluate single Text2SQL query"""
        import time
        
        logger.info(f"Evaluating: {example.question[:100]}")
        
        start_time = time.time()
        
        try:
            # Generate SQL
            result = await self.text2sql_engine.generate_sql(
                question=example.question,
                user_id="evaluator"  # Evaluation user ID
            )
            
            if not result.success:
                raise Exception(f"SQL generation failed: {result.error}")
            
            generated_sql = result.sql
            
            execution_time = (time.time() - start_time) * 1000
            
            # Check SQL match
            exact_match = self.sql_match(generated_sql, example.expected_sql, exact=True)
            normalized_match = self.sql_match(generated_sql, example.expected_sql, exact=False)
            
            # Execute and compare results
            execution_success, execution_result, error = await self.execute_sql(generated_sql)
            
            execution_result_match = False
            if execution_success and example.expected_result is not None:
                # Compare results (simplified - may need more sophisticated comparison)
                execution_result_match = str(execution_result) == str(example.expected_result)
            
            # Execution accuracy: 1 if results match, 0 otherwise
            execution_accuracy = 1.0 if execution_result_match else 0.0
            
            # Query match: 1 if normalized match, 0.5 if exact match only, 0 otherwise
            if normalized_match:
                query_match = 1.0
            elif exact_match:
                query_match = 0.5
            else:
                query_match = 0.0
            
            return Text2SQLEvaluationMetrics(
                execution_accuracy=execution_accuracy,
                query_match=query_match,
                execution_time_ms=execution_time,
                query=example.question,
                expected_sql=example.expected_sql,
                generated_sql=generated_sql,
                execution_result_match=execution_result_match
            )
            
        except Exception as e:
            logger.error(f"Text2SQL evaluation failed: {e}")
            return Text2SQLEvaluationMetrics(
                execution_accuracy=0.0,
                query_match=0.0,
                execution_time_ms=(time.time() - start_time) * 1000,
                query=example.question,
                expected_sql=example.expected_sql
            )
    
    async def run_batch_evaluation(
        self,
        dataset: List[Text2SQLTestExample]
    ) -> Dict[str, Any]:
        """Run batch evaluation on Text2SQL dataset"""
        logger.info(f"Starting Text2SQL evaluation: {len(dataset)} queries")
        
        all_metrics = []
        error_analysis = []
        
        for i, example in enumerate(dataset):
            logger.info(f"Processing {i+1}/{len(dataset)}")
            
            metrics = await self.evaluate_query(example)
            all_metrics.append(metrics)
            
            # Collect errors for analysis
            if metrics.execution_accuracy == 0.0:
                error_analysis.append({
                    'query': example.question,
                    'expected_sql': example.expected_sql,
                    'generated_sql': metrics.generated_sql,
                    'difficulty': example.difficulty,
                    'operations': example.sql_operations
                })
        
        # Aggregate metrics
        execution_accuracies = [m.execution_accuracy for m in all_metrics]
        query_matches = [m.query_match for m in all_metrics if m.query_match is not None]
        
        summary = {
            'num_queries': len(dataset),
            'execution_accuracy': np.mean(execution_accuracies),
            'query_match_accuracy': np.mean(query_matches) if query_matches else 0.0,
            'avg_execution_time_ms': np.mean([m.execution_time_ms for m in all_metrics]),
            'error_analysis': error_analysis,
            'difficulty_breakdown': self._analyze_by_difficulty(all_metrics, dataset),
            'operation_breakdown': self._analyze_by_operations(all_metrics, dataset)
        }
        
        # Save raw outputs
        self.framework.save_raw_outputs([
            asdict(m) for m in all_metrics
        ])
        
        self.framework.results = summary
        return summary
    
    def _analyze_by_difficulty(
        self,
        metrics: List[Text2SQLEvaluationMetrics],
        dataset: List[Text2SQLTestExample]
    ) -> Dict[str, Dict[str, float]]:
        """Analyze metrics by difficulty level"""
        breakdown = {}
        
        for metric, example in zip(metrics, dataset):
            diff = example.difficulty
            if diff not in breakdown:
                breakdown[diff] = {'count': 0, 'accuracies': [], 'matches': []}
            
            breakdown[diff]['count'] += 1
            breakdown[diff]['accuracies'].append(metric.execution_accuracy)
            if metric.query_match is not None:
                breakdown[diff]['matches'].append(metric.query_match)
        
        # Compute averages
        result = {}
        for diff, data in breakdown.items():
            result[diff] = {
                'count': data['count'],
                'avg_execution_accuracy': np.mean(data['accuracies']),
                'avg_query_match': np.mean(data['matches']) if data['matches'] else 0.0
            }
        
        return result
    
    def _analyze_by_operations(
        self,
        metrics: List[Text2SQLEvaluationMetrics],
        dataset: List[Text2SQLTestExample]
    ) -> Dict[str, Dict[str, float]]:
        """Analyze metrics by SQL operation type"""
        breakdown = {}
        
        for metric, example in zip(metrics, dataset):
            if not example.sql_operations:
                continue
            
            for op in example.sql_operations:
                if op not in breakdown:
                    breakdown[op] = {'count': 0, 'accuracies': []}
                
                breakdown[op]['count'] += 1
                breakdown[op]['accuracies'].append(metric.execution_accuracy)
        
        # Compute averages
        result = {}
        for op, data in breakdown.items():
            result[op] = {
                'count': data['count'],
                'avg_execution_accuracy': np.mean(data['accuracies'])
            }
        
        return result

