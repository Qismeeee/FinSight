#!/usr/bin/env python3
"""
Example: How to use the RAG evaluation system.

Demonstrates:
1. Running evaluations programmatically
2. Creating evaluation datasets
3. Analyzing results
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.rag.evaluation import (
    RAGEvaluator,
    compute_ndcg,
    compute_mrr,
    compute_recall_at_k,
    compute_precision_at_k
)
from app.core.rag.engine import RAGEngine
from app.core.config import get_settings


async def example_1_basic_metrics():
    """Example 1: Compute basic retrieval metrics."""
    print("\n" + "="*80)
    print("EXAMPLE 1: Basic Retrieval Metrics")
    print("="*80)
    
    # Ground truth: documents 1, 3, 5 are relevant
    relevant_ids = [1, 3, 5]
    
    # System retrieved: documents in this order
    ranked_ids = [1, 2, 3, 4, 5, 6, 7]
    
    # Compute metrics
    ndcg_5 = compute_ndcg(relevant_ids, ranked_ids, k=5)
    ndcg_10 = compute_ndcg(relevant_ids, ranked_ids, k=10)
    mrr = compute_mrr(relevant_ids, ranked_ids, k=10)
    recall_5 = compute_recall_at_k(relevant_ids, ranked_ids, k=5)
    recall_10 = compute_recall_at_k(relevant_ids, ranked_ids, k=10)
    precision_5 = compute_precision_at_k(relevant_ids, ranked_ids, k=5)
    
    print(f"\nRelevant IDs: {relevant_ids}")
    print(f"Ranked IDs:   {ranked_ids}")
    print(f"\nMetrics:")
    print(f"  NDCG@5:      {ndcg_5:.4f}")
    print(f"  NDCG@10:     {ndcg_10:.4f}")
    print(f"  MRR@10:      {mrr:.4f}")
    print(f"  Recall@5:    {recall_5:.4f}")
    print(f"  Recall@10:   {recall_10:.4f}")
    print(f"  Precision@5: {precision_5:.4f}")
    
    print("\n📊 Interpretation:")
    print(f"  - Found {int(recall_5 * len(relevant_ids))} of {len(relevant_ids)} relevant docs in top-5")
    print(f"  - {int(precision_5 * 5)} out of top-5 results are relevant")
    print(f"  - First relevant doc at position {int(1/mrr) if mrr > 0 else 'N/A'}")


async def example_2_evaluate_single_query():
    """Example 2: Evaluate a single query through full RAG pipeline."""
    print("\n" + "="*80)
    print("EXAMPLE 2: Evaluate Single Query")
    print("="*80)
    
    # Initialize components
    settings = get_settings()
    
    print("\n1. Initializing RAG engine...")
    rag_engine = RAGEngine(config=settings)
    await rag_engine.initialize()
    
    print("2. Creating evaluator...")
    evaluator = RAGEvaluator(
        rag_engine=rag_engine,
        database_url=settings.DATABASE_URL
    )
    await evaluator.connect()
    
    try:
        # Define evaluation example
        query = "Làm thế nào để lập ngân sách cá nhân?"
        expected_chunk_ids = [1, 5, 12]  # Replace with actual chunk IDs
        expected_answer = "Để lập ngân sách hiệu quả, bạn cần theo dõi thu nhập và chi tiêu..."
        
        print(f"\n3. Running evaluation...")
        print(f"   Query: {query}")
        print(f"   Expected chunks: {expected_chunk_ids}")
        
        # Run evaluation
        metrics = await evaluator.evaluate_query(
            query=query,
            expected_chunk_ids=expected_chunk_ids,
            expected_answer=expected_answer,
            category="budgeting"
        )
        
        # Display results
        print(f"\n📈 Results:")
        print(f"   NDCG@5:           {metrics.get('ndcg@5', 0):.4f}")
        print(f"   NDCG@10:          {metrics.get('ndcg@10', 0):.4f}")
        print(f"   MRR@10:           {metrics.get('mrr@10', 0):.4f}")
        print(f"   Recall@5:         {metrics.get('recall@5', 0):.4f}")
        print(f"   Recall@10:        {metrics.get('recall@10', 0):.4f}")
        print(f"   Answer Similarity: {metrics.get('answer_similarity', 0):.4f}")
        print(f"   Retrieval Time:    {metrics.get('retrieval_time_ms', 0)} ms")
        print(f"   Generation Time:   {metrics.get('generation_time_ms', 0)} ms")
        
        print(f"\n📝 Answer Preview:")
        answer = metrics.get('answer', '')
        print(f"   {answer[:200]}..." if len(answer) > 200 else f"   {answer}")
        
    finally:
        await evaluator.close()
        await rag_engine.cleanup()


async def example_3_batch_evaluation():
    """Example 3: Run batch evaluation on multiple queries."""
    print("\n" + "="*80)
    print("EXAMPLE 3: Batch Evaluation")
    print("="*80)
    
    # Initialize components
    settings = get_settings()
    
    rag_engine = RAGEngine(config=settings)
    await rag_engine.initialize()
    
    evaluator = RAGEvaluator(
        rag_engine=rag_engine,
        database_url=settings.DATABASE_URL
    )
    await evaluator.connect()
    
    try:
        # Create evaluation dataset
        dataset = [
            {
                'query': 'Làm thế nào để lập ngân sách?',
                'expected_chunk_ids': [1, 5, 12],
                'expected_answer': 'Để lập ngân sách...',
                'category': 'budgeting'
            },
            {
                'query': 'Quỹ khẩn cấp là gì?',
                'expected_chunk_ids': [3, 8, 15],
                'category': 'saving'
            },
            {
                'query': 'Đầu tư chứng khoán có rủi ro không?',
                'expected_chunk_ids': [20, 21, 22],
                'category': 'investing'
            }
        ]
        
        print(f"\nRunning evaluation on {len(dataset)} queries...")
        
        # Run batch evaluation
        summary = await evaluator.run_batch_evaluation(
            dataset=dataset,
            run_id="example_batch_eval"
        )
        
        # Display summary
        print(f"\n📊 Batch Evaluation Summary:")
        print(f"   Run ID:            {summary['run_id']}")
        print(f"   Total Queries:     {summary['num_queries']}")
        print(f"   Successful:        {summary['num_successful']}")
        print(f"\n   Average Metrics:")
        print(f"   NDCG@5:            {summary['avg_ndcg@5']:.4f}")
        print(f"   NDCG@10:           {summary['avg_ndcg@10']:.4f}")
        print(f"   MRR@10:            {summary['avg_mrr@10']:.4f}")
        print(f"   Recall@5:          {summary['avg_recall@5']:.4f}")
        print(f"   Recall@10:         {summary['avg_recall@10']:.4f}")
        
        # Category breakdown
        if summary.get('category_breakdown'):
            print(f"\n   Category Breakdown:")
            for category, metrics in summary['category_breakdown'].items():
                print(f"   {category}:")
                print(f"      Queries: {metrics['num_queries']}")
                print(f"      NDCG@5:  {metrics['avg_ndcg@5']:.4f}")
                print(f"      MRR@10:  {metrics['avg_mrr@10']:.4f}")
        
    finally:
        await evaluator.close()
        await rag_engine.cleanup()


async def example_4_metric_interpretation():
    """Example 4: Understanding metric interpretation."""
    print("\n" + "="*80)
    print("EXAMPLE 4: Metric Interpretation")
    print("="*80)
    
    scenarios = [
        {
            'name': 'Perfect Ranking',
            'relevant': [1, 2, 3],
            'ranked': [1, 2, 3, 4, 5]
        },
        {
            'name': 'Good Ranking',
            'relevant': [1, 3, 5],
            'ranked': [1, 2, 3, 4, 5]
        },
        {
            'name': 'Poor Ranking',
            'relevant': [1, 3, 5],
            'ranked': [4, 2, 6, 7, 1]
        },
        {
            'name': 'No Relevant Results',
            'relevant': [1, 3, 5],
            'ranked': [2, 4, 6, 7, 8]
        }
    ]
    
    for scenario in scenarios:
        relevant = scenario['relevant']
        ranked = scenario['ranked']
        
        ndcg = compute_ndcg(relevant, ranked, k=5)
        mrr = compute_mrr(relevant, ranked, k=10)
        recall = compute_recall_at_k(relevant, ranked, k=5)
        
        print(f"\n{scenario['name']}:")
        print(f"  Relevant: {relevant}")
        print(f"  Ranked:   {ranked}")
        print(f"  NDCG@5:   {ndcg:.4f} {'✅ Excellent' if ndcg > 0.8 else '⚠️ Poor' if ndcg < 0.4 else '📊 Fair'}")
        print(f"  MRR@10:   {mrr:.4f} {'✅ Excellent' if mrr > 0.7 else '⚠️ Poor' if mrr < 0.3 else '📊 Fair'}")
        print(f"  Recall@5: {recall:.4f} {'✅ Good' if recall > 0.7 else '⚠️ Poor' if recall < 0.3 else '📊 Fair'}")


async def main():
    """Run all examples."""
    print("\n" + "="*80)
    print("RAG EVALUATION SYSTEM - EXAMPLES")
    print("="*80)
    
    # Run examples
    await example_1_basic_metrics()
    await example_4_metric_interpretation()
    
    # Note: Examples 2 and 3 require a running RAG engine
    # Uncomment to run if RAG engine is initialized
    # await example_2_evaluate_single_query()
    # await example_3_batch_evaluation()
    
    print("\n" + "="*80)
    print("✅ All examples completed!")
    print("="*80)
    print("\nNext steps:")
    print("1. Create your evaluation dataset:")
    print("   python -m scripts.create_eval_dataset --interactive --output data/my_dataset.jsonl")
    print("\n2. Run evaluation:")
    print("   python -m scripts.run_rag_eval --dataset data/my_dataset.jsonl")
    print("\n3. View results:")
    print("   curl http://localhost:8001/api/fin-ed/eval/runs")
    print()


if __name__ == '__main__':
    asyncio.run(main())
