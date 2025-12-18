#!/usr/bin/env python3
"""
Comprehensive Evaluation Runner
Runs all evaluation components for Chapter 5 report generation

Usage:
    python scripts/run_comprehensive_evaluation.py --component rag --dataset data/eval/rag_test.jsonl
    python scripts/run_comprehensive_evaluation.py --component all --output-dir results/
"""

import asyncio
import argparse
import json
import sys
from pathlib import Path
from datetime import datetime
import logging

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.evaluation.framework import (
    EvaluationConfig, EvaluationComponent
)
from app.core.evaluation.rag_evaluator import RAGEvaluator, RAGTestExample
from app.core.evaluation.text2sql_evaluator import Text2SQLEvaluator, Text2SQLTestExample
from app.core.evaluation.ml_categorization_evaluator import MLCategorizationEvaluator, CategorizationTestExample
from app.core.evaluation.system_performance_evaluator import SystemPerformanceEvaluator
from app.core.config import get_settings

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_rag_dataset(filepath: str) -> list[RAGTestExample]:
    """Load RAG evaluation dataset"""
    examples = []
    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue
            data = json.loads(line)
            examples.append(RAGTestExample(
                query=data['query'],
                expected_chunk_ids=data['expected_chunk_ids'],
                expected_answer=data.get('expected_answer'),
                category=data.get('category'),
                language=data.get('language', 'vi')
            ))
    return examples


def load_text2sql_dataset(filepath: str) -> list[Text2SQLTestExample]:
    """Load Text2SQL evaluation dataset"""
    examples = []
    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue
            data = json.loads(line)
            examples.append(Text2SQLTestExample(
                question=data['question'],
                expected_sql=data['expected_sql'],
                expected_result=data.get('expected_result'),
                schema_context=data.get('schema_context'),
                difficulty=data.get('difficulty', 'medium'),
                sql_operations=data.get('sql_operations', [])
            ))
    return examples


async def run_rag_evaluation(config: EvaluationConfig, dataset_path: str):
    """Run RAG evaluation"""
    logger.info("Starting RAG evaluation")
    
    dataset = load_rag_dataset(dataset_path)
    evaluator = RAGEvaluator(config)
    
    summary = await evaluator.run_batch_evaluation(dataset)
    
    evaluator.framework.save_report(format="json")
    evaluator.framework.save_report(format="markdown")
    
    logger.info(f"RAG evaluation complete. Avg Recall@10: {summary['rag_metrics']['avg_recall_at_10']:.3f}")
    return summary


async def run_text2sql_evaluation(config: EvaluationConfig, dataset_path: str):
    """Run Text2SQL evaluation"""
    logger.info("Starting Text2SQL evaluation")
    
    dataset = load_text2sql_dataset(dataset_path)
    evaluator = Text2SQLEvaluator(config)
    
    summary = await evaluator.run_batch_evaluation(dataset)
    
    evaluator.framework.save_report(format="json")
    
    logger.info(f"Text2SQL evaluation complete. Execution Accuracy: {summary['execution_accuracy']:.3f}")
    return summary


async def main():
    parser = argparse.ArgumentParser(description="Run comprehensive evaluation")
    parser.add_argument('--component', required=True, 
                       choices=['rag', 'text2sql', 'ml_categorization', 'system_performance', 'all'],
                       help='Component to evaluate')
    parser.add_argument('--dataset', help='Path to evaluation dataset')
    parser.add_argument('--output-dir', default='results/evaluation',
                       help='Output directory for results')
    parser.add_argument('--run-id', default=None,
                       help='Evaluation run ID (auto-generated if not provided)')
    
    args = parser.parse_args()
    
    # Generate run ID
    if args.run_id is None:
        args.run_id = f"eval_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    # Get model versions (placeholder - should read from actual system)
    model_versions = {
        'rag_engine': 'v1.0.0',
        'text2sql': 'v1.0.0',
        'categorization': 'v1.0.0'
    }
    
    # Get config snapshot
    settings = get_settings()
    config_snapshot = {
        'llm_model_priority': settings.LLM_MODEL_PRIORITY,
        'llm_timeout': settings.LLM_TIMEOUT,
        'top_k': settings.TOP_K,
        'similarity_threshold': settings.SIMILARITY_THRESHOLD
    }
    
    if args.component == 'rag':
        if not args.dataset:
            logger.error("--dataset required for RAG evaluation")
            return 1
        
        config = EvaluationConfig(
            run_id=args.run_id,
            component=EvaluationComponent.RAG,
            dataset_path=args.dataset,
            output_dir=args.output_dir,
            model_versions=model_versions,
            config_snapshot=config_snapshot
        )
        
        await run_rag_evaluation(config, args.dataset)
    
    elif args.component == 'text2sql':
        if not args.dataset:
            logger.error("--dataset required for Text2SQL evaluation")
            return 1
        
        config = EvaluationConfig(
            run_id=args.run_id,
            component=EvaluationComponent.TEXT2SQL,
            dataset_path=args.dataset,
            output_dir=args.output_dir,
            model_versions=model_versions,
            config_snapshot=config_snapshot
        )
        
        await run_text2sql_evaluation(config, args.dataset)
    
    else:
        logger.error(f"Component {args.component} not yet implemented")
        return 1
    
    logger.info("Evaluation complete!")
    return 0


if __name__ == '__main__':
    exit_code = asyncio.run(main())
    sys.exit(exit_code)

