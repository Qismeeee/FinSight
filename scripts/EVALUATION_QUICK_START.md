# Evaluation Quick Start Guide

## ✅ Đã hoàn thành

1. ✓ Tạo evaluation datasets (RAG, Text2SQL, ML Categorization)
2. ✓ Setup evaluation framework
3. ✓ Test imports và dependencies

## 📋 Các bước tiếp theo

### Bước 1: Chạy RAG Evaluation

```powershell
python scripts/run_comprehensive_evaluation.py `
    --component rag `
    --dataset data/eval/rag_test.jsonl `
    --output-dir results/evaluation `
    --run-id eval_rag_20241218
```

**Lưu ý:** 
- Cần RAG engine đã được initialize
- Cần database connection
- Cần LLM API keys (OpenAI/Gemini/Deepseek)

### Bước 2: Chạy Text2SQL Evaluation

```powershell
python scripts/run_comprehensive_evaluation.py `
    --component text2sql `
    --dataset data/eval/text2sql_test.jsonl `
    --output-dir results/evaluation `
    --run-id eval_text2sql_20241218
```

**Lưu ý:**
- Cần database connection để execute SQL
- Cần Text2SQL engine initialized

### Bước 3: Chạy ML Categorization Evaluation

```powershell
# Cần implement predict function
python scripts/run_comprehensive_evaluation.py `
    --component ml_categorization `
    --dataset data/eval/ml_test.jsonl `
    --output-dir results/evaluation `
    --run-id eval_ml_20241218
```

### Bước 4: Generate Chapter 5 Report

```powershell
python scripts/generate_chapter5_report.py `
    --results-dir results/evaluation `
    --output-dir results/evaluation
```

Report sẽ được tạo tại: `results/evaluation/chapter5_evaluation_report.md`

## 📊 Kết quả mong đợi

Sau khi chạy evaluation, bạn sẽ có:

1. **JSON Results**: `results/evaluation/report_{run_id}.json`
   - Metrics chi tiết cho từng query/example
   - Aggregated statistics

2. **Raw Outputs**: `results/evaluation/raw_outputs_{run_id}.jsonl`
   - Tất cả predictions để audit
   - Intermediate results

3. **Markdown Report**: `results/evaluation/report_{run_id}.md`
   - Formatted results per component

4. **Chapter 5 Report**: `results/evaluation/chapter5_evaluation_report.md`
   - Full report theo format Chapter 5
   - Cần điền thêm: dataset info, error analysis, discussion

## 🔧 Troubleshooting

### Lỗi: DATABASE_URL not found
- Set environment variable hoặc tạo `.env` file
- Hoặc chạy trong Docker container đã có env vars

### Lỗi: RAG engine not initialized
- Cần chạy ingestion trước để có documents trong vector store
- Hoặc skip RAG evaluation nếu chưa có data

### Lỗi: LLM API keys missing
- Set OPENAI_API_KEY, GEMINI_API_KEY, hoặc DEEPSEEK_API_KEY
- Hoặc chỉ chạy evaluation không cần LLM (chỉ metrics retrieval)

## 📝 Điền thông tin vào Chapter 5 Report

Sau khi generate report, cần điền:

1. **5.1.2 Test Dataset**: Số liệu thực tế về datasets
2. **5.2.3 Results and Analysis**: Phân tích chi tiết kết quả
3. **5.3.3 Error Analysis**: Phân tích lỗi Text2SQL
4. **5.4.2 Confusion Matrix**: Thêm confusion matrix table
5. **5.6.1 Survey Methodology**: Mô tả user survey
6. **5.7 Discussion**: Strengths và limitations

## 🚀 Advanced Usage

### Chạy tất cả components cùng lúc

```powershell
# Tạo script batch
python scripts/run_all_evaluations.py
```

### Custom metrics

Chỉnh sửa trong:
- `app/core/evaluation/rag_evaluator.py` - RAG metrics
- `app/core/evaluation/text2sql_evaluator.py` - Text2SQL metrics
- `app/core/evaluation/ml_categorization_evaluator.py` - ML metrics

### Export to Excel

```python
import pandas as pd
import json

with open('results/evaluation/report_eval_rag_20241218.json') as f:
    data = json.load(f)

# Convert to DataFrame and export
df = pd.DataFrame(data['results'])
df.to_excel('results/evaluation/rag_results.xlsx')
```

