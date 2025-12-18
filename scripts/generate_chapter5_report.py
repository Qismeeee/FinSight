#!/usr/bin/env python3
"""
Generate Chapter 5 Report
Tạo báo cáo Chapter 5 từ các kết quả evaluation
"""

import sys
import json
from pathlib import Path

# Add fin-ed to path
fin_ed_dir = Path(__file__).parent.parent / "services" / "fin-ed"
sys.path.insert(0, str(fin_ed_dir))

from app.core.evaluation.report_generator import Chapter5ReportGenerator


def load_results(results_dir: Path):
    """Load evaluation results from JSON files"""
    results = {}
    
    # Find all report JSON files
    for json_file in results_dir.glob("report_*.json"):
        run_id = json_file.stem.replace("report_", "")
        
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
            # Determine component type from run_id or file name
            if 'rag' in run_id.lower():
                results['rag'] = data.get('results', {})
            elif 'text2sql' in run_id.lower():
                results['text2sql'] = data.get('results', {})
            elif 'ml' in run_id.lower() or 'categorization' in run_id.lower():
                results['ml_categorization'] = data.get('results', {})
            elif 'performance' in run_id.lower() or 'system' in run_id.lower():
                results['system_performance'] = data.get('results', {})
    
    return results


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Generate Chapter 5 report")
    parser.add_argument('--results-dir', default='results/evaluation',
                       help='Directory containing evaluation results')
    parser.add_argument('--output-dir', default='results/evaluation',
                       help='Output directory for report')
    
    args = parser.parse_args()
    
    results_dir = Path(args.results_dir)
    output_dir = Path(args.output_dir)
    
    if not results_dir.exists():
        print(f"Error: Results directory not found: {results_dir}")
        return 1
    
    # Load results
    print(f"Loading results from {results_dir}...")
    results = load_results(results_dir)
    
    if not results:
        print("Warning: No evaluation results found. Creating template report.")
        results = {}
    
    # Dataset info (cần điền thông tin thực tế)
    dataset_info = {
        'rag_documents': 1000,  # TODO: Điền số thực tế
        'rag_volume': '50MB',  # TODO: Điền số thực tế
        'rag_domains': 'Financial statements, FAQs, policies',  # TODO: Điền chi tiết
        'rag_questions': 50,  # TODO: Điền số thực tế
        'text2sql_schema': 'transactions, categories, budgets',  # TODO: Điền chi tiết
        'text2sql_queries': 50,  # TODO: Điền số thực tế
        'text2sql_ops': 'SELECT, SUM, GROUP BY, JOIN, WHERE',  # TODO: Điền chi tiết
        'ml_categories': 'groceries, salary, utilities, etc.',  # TODO: Điền chi tiết
        'ml_split': '70/15/15',  # TODO: Điền số thực tế
        'ml_distribution': 'Balanced'  # TODO: Điền chi tiết
    }
    
    # Config info
    config_info = {
        'model_versions': 'v1.0.0',  # TODO: Điền version thực tế
        'config_snapshot': 'Frozen config'  # TODO: Điền config thực tế
    }
    
    # Generate report
    print(f"Generating Chapter 5 report...")
    generator = Chapter5ReportGenerator(str(output_dir))
    
    report_path = generator.generate_full_report(
        rag_results=results.get('rag'),
        text2sql_results=results.get('text2sql'),
        ml_categorization_results=results.get('ml_categorization'),
        system_performance_results=results.get('system_performance'),
        user_evaluation_results=results.get('user_evaluation'),
        dataset_info=dataset_info,
        config_info=config_info
    )
    
    print(f"\n✓ Chapter 5 report generated: {report_path}")
    print(f"\nNext steps:")
    print(f"1. Review the report: {report_path}")
    print(f"2. Fill in TODO sections with actual data")
    print(f"3. Add error analysis and discussion sections")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())

