"""
Comprehensive Evaluation Framework for FinSight System
Implements Chapter 5: Experiments and Evaluation

Supports:
- RAG evaluation (Recall@K, MRR, human rating)
- Text2SQL evaluation (Execution Accuracy, Query Match)
- ML Categorization evaluation (F1, Precision, Recall, Confusion Matrix)
- System Performance (latency, throughput)
- User Evaluation (satisfaction surveys)
"""

import asyncio
import json
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class EvaluationComponent(Enum):
    """Evaluation component types"""
    RAG = "rag"
    TEXT2SQL = "text2sql"
    ML_CATEGORIZATION = "ml_categorization"
    SYSTEM_PERFORMANCE = "system_performance"
    USER_EVALUATION = "user_evaluation"


@dataclass
class EvaluationConfig:
    """Configuration for evaluation run"""
    run_id: str
    component: EvaluationComponent
    dataset_path: str
    output_dir: str
    model_versions: Dict[str, str]  # Component -> version/commit
    config_snapshot: Dict[str, Any]  # Frozen configuration
    test_split: str = "test"  # train/val/test
    random_seed: int = 42
    timestamp: str = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow().isoformat()


@dataclass
class RAGEvaluationMetrics:
    """RAG evaluation metrics"""
    # Retrieval metrics
    recall_at_5: float
    recall_at_10: float
    mrr_at_10: float
    ndcg_at_5: float
    ndcg_at_10: float
    
    # Answer quality
    answer_correct: Optional[bool] = None
    answer_quality_score: Optional[float] = None
    human_rating: Optional[float] = None  # 1-5 scale
    
    # Performance
    retrieval_time_ms: float = 0
    generation_time_ms: float = 0
    total_time_ms: float = 0
    
    # Metadata
    query: str = ""
    category: Optional[str] = None
    model_used: Optional[str] = None


@dataclass
class Text2SQLEvaluationMetrics:
    """Text2SQL evaluation metrics"""
    execution_accuracy: float  # 0-1
    query_match: Optional[float] = None  # Exact/normalized SQL match
    execution_time_ms: float = 0
    query: str = ""
    expected_sql: Optional[str] = None
    generated_sql: Optional[str] = None
    execution_result_match: bool = False


@dataclass
class MLClassificationMetrics:
    """ML categorization evaluation metrics"""
    accuracy: float
    macro_f1: float
    weighted_f1: float
    precision: float
    recall: float
    per_class_metrics: Dict[str, Dict[str, float]]  # category -> {precision, recall, f1}
    confusion_matrix: np.ndarray
    class_distribution: Dict[str, int]


@dataclass
class SystemPerformanceMetrics:
    """System performance metrics"""
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    avg_latency_ms: float
    max_latency_ms: float
    min_latency_ms: float
    throughput_rps: float  # requests per second
    error_rate: float
    endpoint: str
    requests_processed: int


@dataclass
class UserEvaluationMetrics:
    """User evaluation metrics"""
    avg_satisfaction: float  # 1-5 scale
    avg_usefulness: float
    avg_ease_of_use: float
    num_responses: int
    response_rate: float  # percentage
    qualitative_feedback: List[str]


class CustomJSONEncoder(json.JSONEncoder):
    """Custom JSON encoder to handle special types"""
    def default(self, obj):
        if isinstance(obj, Enum):
            return obj.value
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if hasattr(obj, '__dict__'):
            return obj.__dict__
        return super().default(obj)


class EvaluationFramework:
    """Main evaluation framework"""
    
    def __init__(self, config: EvaluationConfig):
        self.config = config
        self.results: Dict[str, Any] = {}
        self.raw_outputs: List[Dict[str, Any]] = []
        
        # Create output directory
        Path(config.output_dir).mkdir(parents=True, exist_ok=True)
    
    def save_raw_outputs(self, outputs: List[Dict[str, Any]]):
        """Save raw evaluation outputs for auditability"""
        output_file = Path(self.config.output_dir) / f"raw_outputs_{self.config.run_id}.jsonl"
        
        with open(output_file, 'w', encoding='utf-8') as f:
            for output in outputs:
                f.write(json.dumps(output, ensure_ascii=False, cls=CustomJSONEncoder) + '\n')
        
        logger.info(f"Saved {len(outputs)} raw outputs to {output_file}")
        self.raw_outputs = outputs
    
    def compute_aggregate_metrics(self, metrics_list: List[Any]) -> Dict[str, float]:
        """Compute aggregate metrics from list of individual metrics"""
        if not metrics_list:
            return {}
        
        # Extract numeric fields
        numeric_fields = {}
        for metrics in metrics_list:
            for key, value in asdict(metrics).items():
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    if key not in numeric_fields:
                        numeric_fields[key] = []
                    numeric_fields[key].append(value)
        
        # Compute statistics
        aggregates = {}
        for key, values in numeric_fields.items():
            if values:
                aggregates[f"{key}_mean"] = np.mean(values)
                aggregates[f"{key}_std"] = np.std(values)
                aggregates[f"{key}_min"] = np.min(values)
                aggregates[f"{key}_max"] = np.max(values)
                aggregates[f"{key}_median"] = np.median(values)
        
        return aggregates
    
    def generate_report_tables(self) -> Dict[str, pd.DataFrame]:
        """Generate report tables for Chapter 5"""
        tables = {}
        
        if self.config.component == EvaluationComponent.RAG:
            tables['rag_retrieval'] = self._generate_rag_retrieval_table()
            tables['rag_answer_quality'] = self._generate_rag_answer_table()
            tables['rag_performance'] = self._generate_rag_performance_table()
        
        elif self.config.component == EvaluationComponent.TEXT2SQL:
            tables['text2sql_accuracy'] = self._generate_text2sql_table()
            tables['text2sql_errors'] = self._generate_text2sql_errors_table()
        
        elif self.config.component == EvaluationComponent.ML_CATEGORIZATION:
            tables['classification_metrics'] = self._generate_classification_table()
            tables['confusion_matrix'] = self._generate_confusion_matrix_table()
        
        elif self.config.component == EvaluationComponent.SYSTEM_PERFORMANCE:
            tables['latency_breakdown'] = self._generate_latency_table()
            tables['throughput'] = self._generate_throughput_table()
        
        return tables
    
    def _generate_rag_retrieval_table(self) -> pd.DataFrame:
        """Generate RAG retrieval metrics table"""
        # Placeholder - implement based on actual results
        return pd.DataFrame()
    
    def _generate_rag_answer_table(self) -> pd.DataFrame:
        """Generate RAG answer quality table"""
        return pd.DataFrame()
    
    def _generate_rag_performance_table(self) -> pd.DataFrame:
        """Generate RAG performance table"""
        return pd.DataFrame()
    
    def _generate_text2sql_table(self) -> pd.DataFrame:
        """Generate Text2SQL accuracy table"""
        return pd.DataFrame()
    
    def _generate_text2sql_errors_table(self) -> pd.DataFrame:
        """Generate Text2SQL error analysis table"""
        return pd.DataFrame()
    
    def _generate_classification_table(self) -> pd.DataFrame:
        """Generate classification metrics table"""
        return pd.DataFrame()
    
    def _generate_confusion_matrix_table(self) -> pd.DataFrame:
        """Generate confusion matrix table"""
        return pd.DataFrame()
    
    def _generate_latency_table(self) -> pd.DataFrame:
        """Generate latency breakdown table"""
        return pd.DataFrame()
    
    def _generate_throughput_table(self) -> pd.DataFrame:
        """Generate throughput table"""
        return pd.DataFrame()
    
    def save_report(self, format: str = "json"):
        """Save evaluation report"""
        # Convert config to dict with proper serialization
        config_dict = asdict(self.config)
        # Ensure component is serialized as string
        if isinstance(config_dict.get('component'), EvaluationComponent):
            config_dict['component'] = config_dict['component'].value
        
        report = {
            'config': config_dict,
            'results': self.results,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        if format == "json":
            output_file = Path(self.config.output_dir) / f"report_{self.config.run_id}.json"
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False, cls=CustomJSONEncoder)
        
        elif format == "markdown":
            output_file = Path(self.config.output_dir) / f"report_{self.config.run_id}.md"
            self._save_markdown_report(report, output_file)
        
        logger.info(f"Report saved to {output_file}")
    
    def _save_markdown_report(self, report: Dict, output_file: Path):
        """Save report in Markdown format for Chapter 5"""
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(f"# Evaluation Report: {self.config.run_id}\n\n")
            component_value = self.config.component.value if isinstance(self.config.component, EvaluationComponent) else self.config.component
            f.write(f"**Component:** {component_value}\n")
            f.write(f"**Timestamp:** {report['timestamp']}\n\n")
            
            # Add results section
            f.write("## Results\n\n")
            f.write("```json\n")
            f.write(json.dumps(report['results'], indent=2, ensure_ascii=False, cls=CustomJSONEncoder))
            f.write("\n```\n")

