"""
Evaluation Framework for FinSight System
Chapter 5: Experiments and Evaluation
"""

from app.core.evaluation.framework import (
    EvaluationFramework,
    EvaluationConfig,
    EvaluationComponent,
    RAGEvaluationMetrics,
    Text2SQLEvaluationMetrics,
    MLClassificationMetrics,
    SystemPerformanceMetrics,
    UserEvaluationMetrics
)

from app.core.evaluation.rag_evaluator import (
    RAGEvaluator,
    RAGTestExample
)

from app.core.evaluation.text2sql_evaluator import (
    Text2SQLEvaluator,
    Text2SQLTestExample
)

from app.core.evaluation.ml_categorization_evaluator import (
    MLCategorizationEvaluator,
    CategorizationTestExample
)

from app.core.evaluation.system_performance_evaluator import (
    SystemPerformanceEvaluator
)

from app.core.evaluation.report_generator import (
    Chapter5ReportGenerator
)

__all__ = [
    'EvaluationFramework',
    'EvaluationConfig',
    'EvaluationComponent',
    'RAGEvaluationMetrics',
    'Text2SQLEvaluationMetrics',
    'MLClassificationMetrics',
    'SystemPerformanceMetrics',
    'UserEvaluationMetrics',
    'RAGEvaluator',
    'RAGTestExample',
    'Text2SQLEvaluator',
    'Text2SQLTestExample',
    'MLCategorizationEvaluator',
    'CategorizationTestExample',
    'SystemPerformanceEvaluator',
    'Chapter5ReportGenerator'
]

