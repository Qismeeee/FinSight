# Chapter 5: Experiments and Evaluation Guide

Hướng dẫn chạy evaluation và tạo báo cáo Chapter 5.

## Quick Start

### 1. Tạo Test Datasets

```bash
# RAG dataset
python scripts/create_eval_datasets.py --type rag --output data/eval/rag_test.jsonl --num-examples 50

# Text2SQL dataset
python scripts/create_eval_datasets.py --type text2sql --output data/eval/text2sql_test.jsonl --num-examples 50

# ML Categorization dataset
python scripts/create_eval_datasets.py --type ml_categorization --output data/eval/ml_test.jsonl --num-examples 100
```

### 2. Chạy Evaluation

```bash
# RAG evaluation
python scripts/run_comprehensive_evaluation.py \
    --component rag \
    --dataset data/eval/rag_test.jsonl \
    --output-dir results/evaluation \
    --run-id eval_rag_20241218

# Text2SQL evaluation
python scripts/run_comprehensive_evaluation.py \
    --component text2sql \
    --dataset data/eval/text2sql_test.jsonl \
    --output-dir results/evaluation \
    --run-id eval_text2sql_20241218
```

### 3. Generate Report

```python
from app.core.evaluation.report_generator import Chapter5ReportGenerator

generator = Chapter5ReportGenerator("results/evaluation")

# Load results from JSON files
import json
with open("results/evaluation/report_eval_rag_20241218.json") as f:
    rag_results = json.load(f)

with open("results/evaluation/report_eval_text2sql_20241218.json") as f:
    text2sql_results = json.load(f)

# Generate full report
report_path = generator.generate_full_report(
    rag_results=rag_results.get('results'),
    text2sql_results=text2sql_results.get('results'),
    dataset_info={
        'rag_documents': 1000,
        'rag_questions': 50,
        'text2sql_queries': 50
    }
)

print(f"Report saved to: {report_path}")
```

## Evaluation Components

### 5.2 RAG System Evaluation

**Metrics:**
- Recall@5, Recall@10
- MRR@10
- NDCG@5, NDCG@10
- Human Rating (1-5 scale)
- Comparison: Direct LLM vs RAG

**Dataset Format (JSONL):**
```json
{"query": "Câu hỏi tài chính", "expected_chunk_ids": [1, 5, 12], "category": "budgeting", "language": "vi"}
```

### 5.3 Text2SQL Evaluation

**Metrics:**
- Execution Accuracy: % queries returning correct results
- Query Match: Exact/normalized SQL matching

**Dataset Format (JSONL):**
```json
{"question": "Tổng chi tiêu tháng này?", "expected_sql": "SELECT SUM(...)", "difficulty": "medium", "sql_operations": ["SELECT", "SUM"]}
```

### 5.4 ML Categorization Evaluation

**Metrics:**
- Accuracy, Macro F1, Weighted F1
- Precision, Recall per class
- Confusion Matrix

**Dataset Format (JSONL):**
```json
{"text": "Mua đồ ăn", "true_label": "groceries", "category": "expense"}
```

### 5.5 System Performance Evaluation

**Metrics:**
- Latency: p50, p95, p99
- Throughput: requests/second
- Resource Utilization: CPU, Memory

### 5.6 User Evaluation

**Metrics:**
- Average Satisfaction (1-5)
- Average Usefulness
- Response Rate

## Output Structure

```
results/evaluation/
├── report_eval_rag_20241218.json          # JSON results
├── report_eval_rag_20241218.md            # Markdown report
├── raw_outputs_eval_rag_20241218.jsonl    # Raw predictions
└── chapter5_evaluation_report.md           # Full Chapter 5 report
```

## Filling Chapter 5 Report

Sau khi chạy evaluation, mở `chapter5_evaluation_report.md` và điền:

1. **5.1.2 Test Dataset**: Điền số liệu thực tế về datasets
2. **5.2.3 Results and Analysis**: Phân tích chi tiết kết quả RAG
3. **5.3.3 Error Analysis**: Phân tích lỗi Text2SQL
4. **5.4.2 Confusion Matrix**: Thêm confusion matrix table
5. **5.6.1 Survey Methodology**: Mô tả survey design
6. **5.7 Discussion**: Điền strengths và limitations

## Best Practices

1. **Lock Versions**: Ghi lại model versions và config trước khi chạy
2. **Save Raw Outputs**: Lưu tất cả predictions để audit
3. **Repeatable**: Scripts phải chạy lại được với cùng kết quả
4. **Document**: Ghi lại mọi thay đổi trong evaluation process

