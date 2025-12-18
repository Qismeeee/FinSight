"""
Chapter 5 Report Generator
Generates formatted evaluation report for Chapter 5: Experiments and Evaluation
"""

import json
from pathlib import Path
from typing import Dict, List, Any
from datetime import datetime
import pandas as pd

from app.core.evaluation.framework import EvaluationConfig, EvaluationComponent


class Chapter5ReportGenerator:
    """Generate Chapter 5 evaluation report"""
    
    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_full_report(
        self,
        rag_results: Dict[str, Any] = None,
        text2sql_results: Dict[str, Any] = None,
        ml_categorization_results: Dict[str, Any] = None,
        system_performance_results: Dict[str, Any] = None,
        user_evaluation_results: Dict[str, Any] = None,
        dataset_info: Dict[str, Any] = None,
        config_info: Dict[str, Any] = None
    ) -> str:
        """
        Generate complete Chapter 5 report in Markdown format.
        
        Returns:
            Path to generated report file
        """
        report_lines = []
        
        # Title
        report_lines.append("# CHAPTER 5: EXPERIMENTS AND EVALUATION\n")
        
        # Section 5.1: Experimental Setup
        report_lines.extend(self._generate_section_5_1(dataset_info, config_info))
        
        # Section 5.2: RAG System Evaluation
        if rag_results:
            report_lines.extend(self._generate_section_5_2(rag_results))
        
        # Section 5.3: Text2SQL Evaluation
        if text2sql_results:
            report_lines.extend(self._generate_section_5_3(text2sql_results))
        
        # Section 5.4: ML Categorization Evaluation
        if ml_categorization_results:
            report_lines.extend(self._generate_section_5_4(ml_categorization_results))
        
        # Section 5.5: System Performance Evaluation
        if system_performance_results:
            report_lines.extend(self._generate_section_5_5(system_performance_results))
        
        # Section 5.6: User Evaluation
        if user_evaluation_results:
            report_lines.extend(self._generate_section_5_6(user_evaluation_results))
        
        # Section 5.7: Discussion
        report_lines.extend(self._generate_section_5_7(
            rag_results, text2sql_results, ml_categorization_results
        ))
        
        # Write report
        report_path = self.output_dir / "chapter5_evaluation_report.md"
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(report_lines))
        
        return str(report_path)
    
    def _generate_section_5_1(self, dataset_info: Dict, config_info: Dict) -> List[str]:
        """Generate Section 5.1: Experimental Setup"""
        lines = []
        lines.append("## 5.1 EXPERIMENTAL SETUP\n")
        
        # 5.1.1 Evaluation Objectives
        lines.append("### 5.1.1 Evaluation Objectives\n")
        lines.append("Set clear, measurable targets for each subsystem:\n")
        lines.append("- **RAG**: Improve retrieval performance on Vietnamese financial queries")
        lines.append("  - Target: Recall@10 ≥ 0.75, MRR@10 ≥ 0.60")
        lines.append("  - Answer quality: Human rating ≥ 4.0/5.0")
        lines.append("- **Text2SQL**: Execution Accuracy ≥ 85% on Vietnamese test set")
        lines.append("- **ML Categorization**: Macro F1-score ≥ 0.85")
        lines.append("- **System Performance**: p95 latency < 3.0s, throughput ≥ 10 req/s")
        lines.append("- **User Evaluation**: Average satisfaction ≥ 4.0/5.0\n")
        
        # 5.1.2 Test Dataset
        lines.append("### 5.1.2 Test Dataset\n")
        
        if dataset_info:
            lines.append("**RAG Corpus and Query Set:**")
            lines.append(f"- Documents: {dataset_info.get('rag_documents', 'N/A')}")
            lines.append(f"- Total volume: {dataset_info.get('rag_volume', 'N/A')}")
            lines.append(f"- Domains: {dataset_info.get('rag_domains', 'N/A')}")
            lines.append(f"- Evaluation questions: {dataset_info.get('rag_questions', 'N/A')}")
            lines.append("")
            
            lines.append("**Text2SQL Evaluation Set:**")
            lines.append(f"- Schema: {dataset_info.get('text2sql_schema', 'N/A')}")
            lines.append(f"- Test queries: {dataset_info.get('text2sql_queries', 'N/A')}")
            lines.append(f"- SQL operations coverage: {dataset_info.get('text2sql_ops', 'N/A')}")
            lines.append("")
            
            lines.append("**ML Categorization Dataset:**")
            lines.append(f"- Categories: {dataset_info.get('ml_categories', 'N/A')}")
            lines.append(f"- Train/Val/Test split: {dataset_info.get('ml_split', 'N/A')}")
            lines.append(f"- Class distribution: {dataset_info.get('ml_distribution', 'N/A')}")
            lines.append("")
        
        # Dataset table
        lines.append("| Component | Source / Description | Size / Count | Notes |")
        lines.append("|-----------|---------------------|--------------|-------|")
        lines.append("| RAG Corpus | Financial documents, FAQs | [TO FILL] | Domains, formats |")
        lines.append("| RAG Questions | Synthetic + SME-authored | [TO FILL] | Question types |")
        lines.append("| Text2SQL | Vietnamese test set | [TO FILL] | SQL ops coverage |")
        lines.append("| ML Categorization | Transaction descriptions | [TO FILL] | Labels, split |")
        lines.append("")
        
        # 5.1.3 Evaluation Methods
        lines.append("### 5.1.3 Evaluation Methods\n")
        lines.append("1. **Lock versions and artifacts**: All model versions pinned")
        lines.append("2. **Freeze configuration parameters**: All settings recorded")
        lines.append("3. **Run standardized evaluation scripts**: Repeatable workflow")
        lines.append("4. **Persist raw outputs**: All predictions saved for audit")
        lines.append("5. **Compute metrics and populate report tables**: Automated reporting")
        lines.append("6. **Conduct error analysis**: Quantitative + manual inspection\n")
        
        return lines
    
    def _generate_section_5_2(self, results: Dict) -> List[str]:
        """Generate Section 5.2: RAG System Evaluation"""
        lines = []
        lines.append("## 5.2 RAG SYSTEM EVALUATION\n")
        
        # 5.2.1 Metrics
        lines.append("### 5.2.1 Metrics: Recall@K, MRR, Human Rating\n")
        
        rag_metrics = results.get('rag_metrics', {})
        lines.append(f"- **Average Recall@5**: {rag_metrics.get('avg_recall_at_5', 0):.3f}")
        lines.append(f"- **Average Recall@10**: {rag_metrics.get('avg_recall_at_10', 0):.3f}")
        lines.append(f"- **Average MRR@10**: {rag_metrics.get('avg_mrr_at_10', 0):.3f}")
        lines.append(f"- **Average NDCG@5**: {rag_metrics.get('avg_ndcg_at_5', 0):.3f}")
        lines.append(f"- **Average NDCG@10**: {rag_metrics.get('avg_ndcg_at_10', 0):.3f}")
        lines.append("")
        
        # 5.2.2 Comparison
        lines.append("### 5.2.2 Comparison: Direct LLM vs RAG\n")
        
        comparison = results.get('comparison', {})
        lines.append(f"- **Recall improvement**: {comparison.get('avg_recall_improvement', 0):.3f}")
        lines.append(f"- **MRR improvement**: {comparison.get('avg_mrr_improvement', 0):.3f}")
        lines.append("")
        
        # 5.2.3 Results and Analysis
        lines.append("### 5.2.3 Results and Analysis\n")
        lines.append("[TO FILL: Detailed analysis of results, error patterns, improvements]\n")
        
        return lines
    
    def _generate_section_5_3(self, results: Dict) -> List[str]:
        """Generate Section 5.3: Text2SQL Evaluation"""
        lines = []
        lines.append("## 5.3 TEXT2SQL EVALUATION\n")
        
        # 5.3.1 Metrics
        lines.append("### 5.3.1 Metrics: Execution Accuracy, Query Match\n")
        lines.append(f"- **Execution Accuracy**: {results.get('execution_accuracy', 0):.3f}")
        lines.append(f"- **Query Match Accuracy**: {results.get('query_match_accuracy', 0):.3f}")
        lines.append("")
        
        # 5.3.2 Vietnamese Test Set
        lines.append("### 5.3.2 Vietnamese Test Set (50–100 Queries)\n")
        lines.append(f"- **Total queries**: {results.get('num_queries', 0)}")
        lines.append(f"- **Average execution time**: {results.get('avg_execution_time_ms', 0):.1f} ms")
        lines.append("")
        
        # Difficulty breakdown
        if 'difficulty_breakdown' in results:
            lines.append("**Performance by Difficulty:**")
            for diff, metrics in results['difficulty_breakdown'].items():
                lines.append(f"- {diff}: Accuracy = {metrics.get('avg_execution_accuracy', 0):.3f}")
            lines.append("")
        
        # 5.3.3 Error Analysis
        lines.append("### 5.3.3 Error Analysis\n")
        error_count = len(results.get('error_analysis', []))
        lines.append(f"- **Total errors**: {error_count}")
        lines.append("[TO FILL: Common error patterns, root causes]\n")
        
        return lines
    
    def _generate_section_5_4(self, results: Dict) -> List[str]:
        """Generate Section 5.4: ML Categorization Evaluation"""
        lines = []
        lines.append("## 5.4 MACHINE LEARNING CATEGORIZATION EVALUATION\n")
        
        # 5.4.1 Metrics
        lines.append("### 5.4.1 Metrics: Accuracy, F1, Precision, Recall\n")
        lines.append(f"- **Accuracy**: {results.get('accuracy', 0):.3f}")
        lines.append(f"- **Macro F1**: {results.get('macro_f1', 0):.3f}")
        lines.append(f"- **Weighted F1**: {results.get('weighted_f1', 0):.3f}")
        lines.append(f"- **Precision**: {results.get('precision', 0):.3f}")
        lines.append(f"- **Recall**: {results.get('recall', 0):.3f}")
        lines.append("")
        
        # 5.4.2 Confusion Matrix
        lines.append("### 5.4.2 Category-Based Confusion Matrix\n")
        lines.append("[TO FILL: Confusion matrix table]\n")
        
        # 5.4.3 Comparison
        lines.append("### 5.4.3 Comparison Before/After Retraining\n")
        lines.append("[TO FILL: Before/after metrics comparison]\n")
        
        return lines
    
    def _generate_section_5_5(self, results: Dict) -> List[str]:
        """Generate Section 5.5: System Performance Evaluation"""
        lines = []
        lines.append("## 5.5 SYSTEM PERFORMANCE EVALUATION\n")
        
        # 5.5.1 Latency
        lines.append("### 5.5.1 Latency: p50, p95, p99\n")
        
        endpoint_metrics = results.get('endpoint_metrics', {})
        for endpoint, metrics in endpoint_metrics.items():
            lines.append(f"**{endpoint}:**")
            lines.append(f"- p50: {metrics.get('p50_latency_ms', 0):.1f} ms")
            lines.append(f"- p95: {metrics.get('p95_latency_ms', 0):.1f} ms")
            lines.append(f"- p99: {metrics.get('p99_latency_ms', 0):.1f} ms")
            lines.append(f"- Average: {metrics.get('avg_latency_ms', 0):.1f} ms")
            lines.append("")
        
        # 5.5.2 Throughput
        lines.append("### 5.5.2 Throughput\n")
        for endpoint, metrics in endpoint_metrics.items():
            lines.append(f"- **{endpoint}**: {metrics.get('throughput_rps', 0):.2f} req/s")
        lines.append("")
        
        # 5.5.3 Resource Utilization
        lines.append("### 5.5.3 Resource Utilization\n")
        resource = results.get('resource_utilization', {})
        if resource:
            cpu = resource.get('cpu', {})
            memory = resource.get('memory', {})
            lines.append(f"- **CPU**: Avg {cpu.get('avg', 0):.1f}%, Max {cpu.get('max', 0):.1f}%")
            lines.append(f"- **Memory**: Avg {memory.get('avg_mb', 0):.1f} MB, Max {memory.get('max_mb', 0):.1f} MB")
        lines.append("")
        
        return lines
    
    def _generate_section_5_6(self, results: Dict) -> List[str]:
        """Generate Section 5.6: User Evaluation"""
        lines = []
        lines.append("## 5.6 USER EVALUATION\n")
        
        # 5.6.1 Survey Methodology
        lines.append("### 5.6.1 Survey Methodology\n")
        lines.append("[TO FILL: Survey design, participants, questions]\n")
        
        # 5.6.2 Results
        lines.append("### 5.6.2 Evaluation Results\n")
        lines.append(f"- **Average Satisfaction**: {results.get('avg_satisfaction', 0):.2f}/5.0")
        lines.append(f"- **Average Usefulness**: {results.get('avg_usefulness', 0):.2f}/5.0")
        lines.append(f"- **Response Rate**: {results.get('response_rate', 0):.1f}%")
        lines.append("")
        
        return lines
    
    def _generate_section_5_7(self, rag_results, text2sql_results, ml_results) -> List[str]:
        """Generate Section 5.7: Discussion"""
        lines = []
        lines.append("## 5.7 DISCUSSION\n")
        
        # 5.7.1 Strengths
        lines.append("### 5.7.1 Strengths\n")
        lines.append("[TO FILL: Key strengths of the system]\n")
        
        # 5.7.2 Limitations
        lines.append("### 5.7.2 Limitations and Causes\n")
        lines.append("[TO FILL: Limitations, root causes, future improvements]\n")
        
        return lines

