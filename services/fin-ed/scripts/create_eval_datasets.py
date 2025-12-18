#!/usr/bin/env python3
"""
Create Evaluation Datasets
Generates test datasets for Chapter 5 evaluation

Usage:
    python scripts/create_eval_datasets.py --type rag --output data/eval/rag_test.jsonl
    python scripts/create_eval_datasets.py --type text2sql --output data/eval/text2sql_test.jsonl
"""

import argparse
import json
import sys
from pathlib import Path
from typing import List, Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent))


def create_rag_dataset(output_path: Path, num_examples: int = 50):
    """Create RAG evaluation dataset"""
    
    # Sample questions covering different financial domains
    questions = [
        {
            "query": "Làm thế nào để lập ngân sách cá nhân?",
            "expected_chunk_ids": [1, 5, 12],  # Placeholder - should be actual chunk IDs
            "category": "budgeting",
            "language": "vi"
        },
        {
            "query": "Đầu tư chứng khoán có rủi ro như thế nào?",
            "expected_chunk_ids": [3, 7, 15],
            "category": "investment",
            "language": "vi"
        },
        {
            "query": "Cách tính lãi suất vay ngân hàng?",
            "expected_chunk_ids": [2, 8, 11],
            "category": "credit",
            "language": "vi"
        },
        # Add more examples...
    ]
    
    # Extend to requested number
    while len(questions) < num_examples:
        questions.extend(questions[:num_examples - len(questions)])
    
    # Write JSONL
    with open(output_path, 'w', encoding='utf-8') as f:
        for q in questions[:num_examples]:
            f.write(json.dumps(q, ensure_ascii=False) + '\n')
    
    print(f"Created RAG dataset: {output_path} ({num_examples} examples)")


def create_text2sql_dataset(output_path: Path, num_examples: int = 50):
    """Create Text2SQL evaluation dataset"""
    
    examples = [
        {
            "question": "Tổng chi tiêu trong tháng này là bao nhiêu?",
            "expected_sql": "SELECT SUM(amount) FROM transactions WHERE transaction_type = 'expense' AND EXTRACT(MONTH FROM created_at) = EXTRACT(MONTH FROM CURRENT_DATE)",
            "difficulty": "medium",
            "sql_operations": ["SELECT", "SUM", "WHERE", "EXTRACT"]
        },
        {
            "question": "Danh mục nào có chi tiêu cao nhất?",
            "expected_sql": "SELECT category_id, SUM(amount) as total FROM transactions WHERE transaction_type = 'expense' GROUP BY category_id ORDER BY total DESC LIMIT 1",
            "difficulty": "hard",
            "sql_operations": ["SELECT", "SUM", "GROUP BY", "ORDER BY", "LIMIT"]
        },
        # Add more examples...
    ]
    
    # Extend to requested number
    while len(examples) < num_examples:
        examples.extend(examples[:num_examples - len(examples)])
    
    # Write JSONL
    with open(output_path, 'w', encoding='utf-8') as f:
        for ex in examples[:num_examples]:
            f.write(json.dumps(ex, ensure_ascii=False) + '\n')
    
    print(f"Created Text2SQL dataset: {output_path} ({num_examples} examples)")


def create_ml_categorization_dataset(output_path: Path, num_examples: int = 100):
    """Create ML categorization dataset"""
    
    examples = [
        {
            "text": "Mua đồ ăn tại siêu thị Coopmart",
            "true_label": "groceries",
            "category": "expense"
        },
        {
            "text": "Lương tháng 12",
            "true_label": "salary",
            "category": "income"
        },
        {
            "text": "Thanh toán hóa đơn điện",
            "true_label": "utilities",
            "category": "expense"
        },
        # Add more examples...
    ]
    
    # Extend to requested number
    while len(examples) < num_examples:
        examples.extend(examples[:num_examples - len(examples)])
    
    # Write JSONL
    with open(output_path, 'w', encoding='utf-8') as f:
        for ex in examples[:num_examples]:
            f.write(json.dumps(ex, ensure_ascii=False) + '\n')
    
    print(f"Created ML categorization dataset: {output_path} ({num_examples} examples)")


def main():
    parser = argparse.ArgumentParser(description="Create evaluation datasets")
    parser.add_argument('--type', required=True,
                       choices=['rag', 'text2sql', 'ml_categorization'],
                       help='Dataset type')
    parser.add_argument('--output', required=True,
                       help='Output file path')
    parser.add_argument('--num-examples', type=int, default=50,
                       help='Number of examples to generate')
    
    args = parser.parse_args()
    
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    if args.type == 'rag':
        create_rag_dataset(output_path, args.num_examples)
    elif args.type == 'text2sql':
        create_text2sql_dataset(output_path, args.num_examples)
    elif args.type == 'ml_categorization':
        create_ml_categorization_dataset(output_path, args.num_examples)
    
    return 0


if __name__ == '__main__':
    sys.exit(main())

