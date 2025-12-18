#!/usr/bin/env python3
"""
Test Evaluation Setup
Kiểm tra xem evaluation framework có sẵn sàng không
"""

import sys
from pathlib import Path

# Add fin-ed to path
fin_ed_dir = Path(__file__).parent.parent / "services" / "fin-ed"
sys.path.insert(0, str(fin_ed_dir))

def test_imports():
    """Test if all evaluation modules can be imported"""
    print("Testing evaluation framework imports...")
    
    # Set dummy env vars to avoid config validation errors
    import os
    if 'DATABASE_URL' not in os.environ:
        os.environ['DATABASE_URL'] = 'postgresql://dummy:dummy@localhost/dummy'
    if 'SECRET_KEY' not in os.environ:
        os.environ['SECRET_KEY'] = 'dummy_secret_key_for_testing_only_' * 2
    
    try:
        from app.core.evaluation.framework import (
            EvaluationConfig, EvaluationComponent, EvaluationFramework
        )
        print("✓ Framework imports OK")
    except Exception as e:
        print(f"✗ Framework import failed: {e}")
        return False
    
    try:
        from app.core.evaluation.rag_evaluator import RAGEvaluator, RAGTestExample
        print("✓ RAG evaluator imports OK")
    except Exception as e:
        print(f"✗ RAG evaluator import failed: {e}")
        return False
    
    try:
        from app.core.evaluation.text2sql_evaluator import Text2SQLEvaluator, Text2SQLTestExample
        print("✓ Text2SQL evaluator imports OK")
    except Exception as e:
        print(f"✗ Text2SQL evaluator import failed: {e}")
        return False
    
    try:
        from app.core.evaluation.ml_categorization_evaluator import MLCategorizationEvaluator
        print("✓ ML categorization evaluator imports OK")
    except Exception as e:
        print(f"✗ ML categorization evaluator import failed: {e}")
        return False
    
    try:
        from app.core.evaluation.report_generator import Chapter5ReportGenerator
        print("✓ Report generator imports OK")
    except Exception as e:
        print(f"✗ Report generator import failed: {e}")
        return False
    
    return True

def test_datasets():
    """Test if datasets exist"""
    print("\nTesting datasets...")
    
    datasets = [
        "data/eval/rag_test.jsonl",
        "data/eval/text2sql_test.jsonl",
        "data/eval/ml_test.jsonl"
    ]
    
    all_exist = True
    for dataset in datasets:
        path = Path(dataset)
        if path.exists():
            count = len(open(path, 'r', encoding='utf-8').readlines())
            print(f"✓ {dataset} exists ({count} examples)")
        else:
            print(f"✗ {dataset} not found")
            all_exist = False
    
    return all_exist

def main():
    print("=" * 60)
    print("EVALUATION SETUP TEST")
    print("=" * 60)
    
    imports_ok = test_imports()
    datasets_ok = test_datasets()
    
    print("\n" + "=" * 60)
    if imports_ok and datasets_ok:
        print("✓ All checks passed! Ready to run evaluation.")
        print("\nNext steps:")
        print("1. Run RAG evaluation:")
        print("   python scripts/run_comprehensive_evaluation.py --component rag --dataset data/eval/rag_test.jsonl --output-dir results/evaluation")
        print("\n2. Run Text2SQL evaluation:")
        print("   python scripts/run_comprehensive_evaluation.py --component text2sql --dataset data/eval/text2sql_test.jsonl --output-dir results/evaluation")
        print("\n3. Generate Chapter 5 report:")
        print("   python scripts/generate_chapter5_report.py")
        return 0
    else:
        print("✗ Some checks failed. Please fix errors above.")
        return 1

if __name__ == '__main__':
    sys.exit(main())

