#!/usr/bin/env python3
"""
RAG Evaluation Runner - Offline batch evaluation script.

Loads evaluation dataset from JSONL file, runs evaluations,
and generates reports.

Usage:
    python -m scripts.run_rag_eval --dataset data/eval_dataset.jsonl --run-id eval_2024_01
    python -m scripts.run_rag_eval --dataset data/eval_dataset.jsonl --output results.csv
"""

import asyncio
import argparse
import json
import csv
import sys
import os
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.rag.evaluation import RAGEvaluator
from app.core.rag.engine import RAGEngine
from app.core.config import get_settings
from app.core.embeddings.gemma_onnx_embedder import GemmaONNXEmbedder

import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_jsonl_dataset(filepath: str) -> List[Dict[str, Any]]:
    """
    Load evaluation dataset from JSONL file.
    
    Expected format per line:
    {
        "query": "Làm thế nào để lập ngân sách?",
        "expected_chunk_ids": [1, 5, 12],
        "expected_answer": "Để lập ngân sách...",
        "category": "budgeting"
    }
    
    Args:
        filepath: Path to JSONL file
        
    Returns:
        List of evaluation examples
    """
    dataset = []
    
    with open(filepath, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            
            try:
                example = json.loads(line)
                
                # Validate required fields
                if 'query' not in example:
                    logger.error(f"Line {line_num}: Missing 'query' field")
                    continue
                
                if 'expected_chunk_ids' not in example:
                    logger.error(f"Line {line_num}: Missing 'expected_chunk_ids' field")
                    continue
                
                dataset.append(example)
                
            except json.JSONDecodeError as e:
                logger.error(f"Line {line_num}: Invalid JSON - {e}")
                continue
    
    logger.info(f"Loaded {len(dataset)} examples from {filepath}")
    return dataset


def save_csv_report(summary: Dict[str, Any], metrics_list: List[Dict], output_path: str):
    """
    Save evaluation results to CSV file.
    
    Args:
        summary: Aggregated summary metrics
        metrics_list: List of per-query metrics
        output_path: Output CSV file path
    """
    fieldnames = [
        'query',
        'category',
        'ndcg@5',
        'ndcg@10',
        'mrr@10',
        'recall@5',
        'recall@10',
        'precision@5',
        'precision@10',
        'retrieved_chunks',
        'expected_chunks',
        'relevant_in_top5',
        'relevant_in_top10',
        'answer_similarity',
        'retrieval_time_ms',
        'generation_time_ms',
        'total_time_ms'
    ]
    
    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        
        for metrics in metrics_list:
            # Filter to only include CSV fields
            row = {k: metrics.get(k, '') for k in fieldnames}
            writer.writerow(row)
    
    logger.info(f"CSV report saved to {output_path}")
    
    # Also save summary
    summary_path = output_path.replace('.csv', '_summary.json')
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    logger.info(f"Summary saved to {summary_path}")


def print_summary(summary: Dict[str, Any]):
    """Print evaluation summary to console."""
    print("\n" + "="*80)
    print(f"EVALUATION SUMMARY - Run ID: {summary['run_id']}")
    print("="*80)
    print(f"Total Queries:     {summary['num_queries']}")
    print(f"Successful:        {summary['num_successful']}")
    print()
    print("RETRIEVAL METRICS:")
    print(f"  NDCG@5:          {summary['avg_ndcg@5']:.4f}")
    print(f"  NDCG@10:         {summary['avg_ndcg@10']:.4f}")
    print(f"  MRR@10:          {summary['avg_mrr@10']:.4f}")
    print(f"  Recall@5:        {summary['avg_recall@5']:.4f}")
    print(f"  Recall@10:       {summary['avg_recall@10']:.4f}")
    print(f"  Precision@5:     {summary['avg_precision@5']:.4f}")
    print(f"  Precision@10:    {summary['avg_precision@10']:.4f}")
    print()
    print("ANSWER QUALITY:")
    print(f"  Similarity:      {summary['avg_answer_similarity']:.4f}")
    print()
    print("PERFORMANCE:")
    print(f"  Retrieval:       {summary['avg_retrieval_time_ms']:.1f} ms")
    print(f"  Generation:      {summary['avg_generation_time_ms']:.1f} ms")
    print(f"  Total:           {summary['avg_total_time_ms']:.1f} ms")
    print()
    
    # Category breakdown
    if summary.get('category_breakdown'):
        print("CATEGORY BREAKDOWN:")
        for category, metrics in summary['category_breakdown'].items():
            print(f"  {category}:")
            print(f"    Queries:    {metrics['num_queries']}")
            print(f"    NDCG@5:     {metrics['avg_ndcg@5']:.4f}")
            print(f"    MRR@10:     {metrics['avg_mrr@10']:.4f}")
            print(f"    Recall@5:   {metrics['avg_recall@5']:.4f}")
        print()
    
    print("="*80)


async def main():
    """Main evaluation runner."""
    parser = argparse.ArgumentParser(description="Run RAG evaluation")
    parser.add_argument(
        '--dataset',
        required=True,
        help='Path to evaluation dataset (JSONL format)'
    )
    parser.add_argument(
        '--run-id',
        default=None,
        help='Evaluation run ID (auto-generated if not provided)'
    )
    parser.add_argument(
        '--output',
        default=None,
        help='Output CSV file path (default: results_{run_id}.csv)'
    )
    parser.add_argument(
        '--limit',
        type=int,
        default=None,
        help='Limit number of queries to evaluate'
    )
    
    args = parser.parse_args()
    
    # Load dataset
    dataset = load_jsonl_dataset(args.dataset)
    
    if not dataset:
        logger.error("No valid examples in dataset")
        return 1
    
    # Apply limit if specified
    if args.limit:
        dataset = dataset[:args.limit]
        logger.info(f"Limited to {args.limit} queries")
    
    # Initialize components
    logger.info("Initializing RAG engine...")
    settings = get_settings()
    
    # Create RAG engine
    rag_engine = RAGEngine(config=settings)
    await rag_engine.initialize()
    
    # Create evaluator
    evaluator = RAGEvaluator(
        rag_engine=rag_engine,
        database_url=settings.DATABASE_URL
    )
    await evaluator.connect()
    
    try:
        # Run evaluation
        logger.info(f"Starting evaluation of {len(dataset)} queries...")
        summary = await evaluator.run_batch_evaluation(
            dataset=dataset,
            run_id=args.run_id
        )
        
        # Print summary
        print_summary(summary)
        
        # Save CSV report if requested
        if args.output:
            output_path = args.output
        else:
            output_path = f"results_{summary['run_id']}.csv"
        
        # For CSV, we need individual metrics (modify evaluator to return them)
        # For now, save summary only
        summary_path = output_path.replace('.csv', '_summary.json')
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Summary saved to {summary_path}")
        logger.info("Evaluation complete!")
        
        return 0
        
    finally:
        await evaluator.close()
        await rag_engine.cleanup()


if __name__ == '__main__':
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
