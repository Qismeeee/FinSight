# RAG Evaluation System - Complete Guide

Comprehensive evaluation framework for the FinSight RAG (Retrieval-Augmented Generation) system with NDCG, MRR, Recall, and answer accuracy metrics.

## 📊 Overview

The evaluation system measures two key aspects:

1. **Retrieval Quality**: How well the system finds relevant documents
   - NDCG (Normalized Discounted Cumulative Gain)
   - MRR (Mean Reciprocal Rank)
   - Recall@k
   - Precision@k

2. **Answer Quality**: How accurate the generated answers are
   - Cosine similarity with expected answers
   - LLM-as-judge (optional)

## 🏗️ Architecture

```
services/fin-ed/
├── app/core/rag/
│   └── evaluation.py              # Core evaluation metrics & RAGEvaluator class
├── app/api/v1/
│   └── eval_endpoints.py          # REST API for evaluation
├── scripts/
│   ├── run_rag_eval.py           # Offline batch evaluation
│   └── create_eval_dataset.py    # Dataset creation helper
└── data/eval_examples/
    ├── sample_eval_dataset.jsonl  # Example evaluation dataset
    └── template_queries.txt       # Template queries for annotation
```

## 📈 Metrics Explained

### NDCG@k (Normalized Discounted Cumulative Gain)

Measures ranking quality by considering both **relevance** and **position**.

- **Range**: 0.0 to 1.0
- **Higher is better**
- **Interpretation**:
  - 1.0 = Perfect ranking (all relevant docs at top)
  - 0.8+ = Excellent
  - 0.6-0.8 = Good
  - 0.4-0.6 = Fair
  - <0.4 = Poor

**Formula**:
```
DCG@k = Σ (relevance_i / log2(position_i + 1))
NDCG@k = DCG@k / IDCG@k
```

**Example**:
```python
relevant_ids = [1, 3, 5]      # Ground truth
ranked_ids = [1, 2, 3, 4, 5]  # Retrieved results

ndcg@5 = compute_ndcg(relevant_ids, ranked_ids, k=5)
# → 0.836 (excellent - 2 of 3 relevant docs in top 3)
```

### MRR@k (Mean Reciprocal Rank)

Measures how quickly the **first relevant result** appears.

- **Range**: 0.0 to 1.0
- **Higher is better**
- **Interpretation**:
  - 1.0 = First result is relevant
  - 0.5 = Second result is first relevant
  - 0.33 = Third result is first relevant
  - 0.0 = No relevant results in top-k

**Formula**:
```
MRR@k = 1 / rank_of_first_relevant_doc
```

**Example**:
```python
relevant_ids = [5, 7]
ranked_ids = [1, 2, 5, 3, 7]  # First relevant at position 3

mrr@10 = compute_mrr(relevant_ids, ranked_ids, k=10)
# → 0.333 (first relevant doc at rank 3)
```

### Recall@k

Percentage of relevant documents found in top-k.

- **Range**: 0.0 to 1.0
- **Higher is better**
- **Formula**: `Recall@k = (relevant docs in top-k) / (total relevant docs)`

**Example**:
```python
relevant_ids = [1, 3, 5, 7]   # 4 relevant docs
ranked_ids = [1, 2, 3, 4, 5]  # Found 3 of them

recall@5 = compute_recall_at_k(relevant_ids, ranked_ids, k=5)
# → 0.75 (found 3 out of 4 relevant docs)
```

### Precision@k

Percentage of top-k results that are relevant.

- **Range**: 0.0 to 1.0
- **Higher is better**
- **Formula**: `Precision@k = (relevant docs in top-k) / k`

**Example**:
```python
relevant_ids = [1, 3, 5]
ranked_ids = [1, 2, 3, 4, 5]  # 2 relevant in top 5

precision@5 = compute_precision_at_k(relevant_ids, ranked_ids, k=5)
# → 0.4 (2 out of 5 results are relevant)
```

## 🚀 Quick Start

### 1. Create Evaluation Dataset

**Option A: Interactive Mode**

```bash
cd services/fin-ed
python -m scripts.create_eval_dataset \
  --output data/my_eval_dataset.jsonl \
  --interactive
```

The script will:
1. Prompt for a query
2. Search for relevant chunks
3. Let you select relevant chunks
4. Annotate with category and expected answer
5. Save to JSONL file

**Option B: Template Mode**

```bash
# Create a file with queries (one per line)
python -m scripts.create_eval_dataset \
  --output data/my_eval_dataset.jsonl \
  --template data/eval_examples/template_queries.txt
```

### 2. Run Evaluation

**Offline (Script)**

```bash
python -m scripts.run_rag_eval \
  --dataset data/eval_examples/sample_eval_dataset.jsonl \
  --run-id eval_2024_01 \
  --output results.csv
```

**Online (API)**

```bash
# Upload dataset via API
curl -X POST "http://localhost:8001/api/fin-ed/eval/run/upload" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@data/eval_examples/sample_eval_dataset.jsonl" \
  -F "run_id=eval_api_test"
```

### 3. View Results

**Get evaluation run details:**

```bash
curl "http://localhost:8001/api/fin-ed/eval/runs/eval_2024_01"
```

**Get category breakdown:**

```bash
curl "http://localhost:8001/api/fin-ed/eval/categories"
```

**Get aggregate summary:**

```bash
curl "http://localhost:8001/api/fin-ed/eval/summary?limit_runs=10"
```

## 📝 Dataset Format

### JSONL Format

Each line is a JSON object:

```jsonl
{"query": "Làm thế nào để lập ngân sách?", "expected_chunk_ids": [1, 5, 12], "expected_answer": "Để lập ngân sách hiệu quả...", "category": "budgeting"}
{"query": "Quỹ khẩn cấp là gì?", "expected_chunk_ids": [3, 8], "category": "saving"}
```

**Required Fields**:
- `query` (string): The user question
- `expected_chunk_ids` (list of int): Ground truth relevant chunk IDs

**Optional Fields**:
- `expected_answer` (string): Expected answer text (for answer similarity)
- `category` (string): Query category (budgeting, saving, investing, etc.)

### How to Find Chunk IDs

**Method 1: Use create_eval_dataset.py**
```bash
python -m scripts.create_eval_dataset --output data/my_dataset.jsonl --interactive
```

The script will search and display chunk IDs for you.

**Method 2: Query the database**
```sql
SELECT id, text, document_id 
FROM fin_ed.chunks 
WHERE text ILIKE '%ngân sách%' 
LIMIT 10;
```

**Method 3: Test query via API**
```bash
curl -X POST "http://localhost:8001/api/fin-ed/query" \
  -H "Content-Type: application/json" \
  -d '{"query": "ngân sách", "top_k": 10}'
```

Check the `citations` field for chunk IDs.

## 🔧 API Reference

### POST /api/fin-ed/eval/run

Run evaluation on provided dataset.

**Request Body**:
```json
{
  "examples": [
    {
      "query": "Làm thế nào để lập ngân sách?",
      "expected_chunk_ids": [1, 5, 12],
      "expected_answer": "Để lập ngân sách...",
      "category": "budgeting"
    }
  ],
  "run_id": "eval_2024_01"
}
```

**Response**:
```json
{
  "run_id": "eval_2024_01",
  "num_queries": 10,
  "num_successful": 10,
  "avg_ndcg_at_5": 0.7823,
  "avg_ndcg_at_10": 0.8156,
  "avg_mrr_at_10": 0.6542,
  "avg_recall_at_5": 0.6234,
  "avg_recall_at_10": 0.7891,
  "avg_precision_at_5": 0.4567,
  "avg_precision_at_10": 0.3821,
  "avg_answer_similarity": 0.8234,
  "avg_retrieval_time_ms": 45.3,
  "avg_generation_time_ms": 1234.5,
  "avg_total_time_ms": 1279.8,
  "category_breakdown": {
    "budgeting": {
      "num_queries": 3,
      "avg_ndcg_at_5": 0.8123,
      "avg_mrr_at_10": 0.7012,
      "avg_recall_at_5": 0.6789
    }
  }
}
```

### POST /api/fin-ed/eval/run/upload

Run evaluation from uploaded JSONL file.

**Request**:
```bash
curl -X POST "http://localhost:8001/api/fin-ed/eval/run/upload" \
  -F "file=@data/eval_dataset.jsonl" \
  -F "run_id=eval_upload_test"
```

### GET /api/fin-ed/eval/runs

List all evaluation runs.

**Response**:
```json
[
  {
    "run_id": "eval_2024_01",
    "num_queries": 10,
    "created_at": "2024-01-15T10:30:00",
    "avg_ndcg_at_5": 0.7823,
    "avg_mrr_at_10": 0.6542
  }
]
```

### GET /api/fin-ed/eval/runs/{run_id}

Get detailed results for a specific run.

**Response**:
```json
{
  "summary": {
    "run_id": "eval_2024_01",
    "num_queries": 10,
    "avg_ndcg_at_5": 0.7823,
    "..."
  },
  "metrics": [
    {
      "query": "Làm thế nào để lập ngân sách?",
      "category": "budgeting",
      "ndcg_at_5": 0.8234,
      "mrr_at_10": 0.7012,
      "recall_at_5": 0.6667,
      "..."
    }
  ]
}
```

### GET /api/fin-ed/eval/categories

Get per-category performance.

**Response**:
```json
{
  "budgeting": {
    "num_queries": 15,
    "avg_ndcg_at_5": 0.8123,
    "avg_mrr_at_10": 0.7234,
    "avg_recall_at_5": 0.6789
  },
  "investing": {
    "num_queries": 12,
    "avg_ndcg_at_5": 0.7456,
    "..."
  }
}
```

## 📊 Interpreting Results

### Good Performance Targets

| Metric | Excellent | Good | Fair | Poor |
|--------|-----------|------|------|------|
| NDCG@5 | >0.8 | 0.6-0.8 | 0.4-0.6 | <0.4 |
| NDCG@10 | >0.8 | 0.6-0.8 | 0.4-0.6 | <0.4 |
| MRR@10 | >0.7 | 0.5-0.7 | 0.3-0.5 | <0.3 |
| Recall@5 | >0.7 | 0.5-0.7 | 0.3-0.5 | <0.3 |
| Recall@10 | >0.8 | 0.6-0.8 | 0.4-0.6 | <0.4 |
| Answer Sim | >0.8 | 0.6-0.8 | 0.4-0.6 | <0.4 |

### Common Issues & Solutions

**Low NDCG but high Recall**: 
- Relevant docs are retrieved but ranked poorly
- → Improve reranker or scoring function

**High MRR but low Recall**:
- First result is good but missing other relevant docs
- → Increase top_k or improve retrieval coverage

**Low Answer Similarity**:
- Retrieved docs are relevant but answer generation is off
- → Improve prompts or use better LLM

**High variance across categories**:
- System performs well on some topics but not others
- → Add more training data for weak categories

## 🔄 Continuous Evaluation

### Set up periodic evaluation

```bash
# Create cron job (Linux/Mac)
0 2 * * * cd /path/to/fin-ed && python -m scripts.run_rag_eval --dataset data/eval_dataset.jsonl --run-id "daily_$(date +\%Y\%m\%d)"

# Or use Task Scheduler (Windows)
schtasks /create /tn "RAG Evaluation" /tr "python -m scripts.run_rag_eval --dataset data/eval_dataset.jsonl" /sc daily /st 02:00
```

### Monitor trends over time

```python
# Fetch last 30 days of evaluations
import requests
response = requests.get("http://localhost:8001/api/fin-ed/eval/summary?limit_runs=30")
data = response.json()

# Plot metrics over time
import matplotlib.pyplot as plt
# ... plotting code
```

## 🎯 Best Practices

1. **Start Small**: Begin with 10-20 high-quality examples
2. **Diverse Coverage**: Include queries from all categories
3. **Regular Updates**: Add new examples as system evolves
4. **Version Control**: Track dataset changes in git
5. **Monitor Trends**: Run evaluations regularly (daily/weekly)
6. **Category Balance**: Ensure each category has enough examples
7. **Edge Cases**: Include difficult/ambiguous queries
8. **Human Review**: Periodically validate auto-metrics with human judgment

## 📚 Example Workflow

### Initial Setup

```bash
# 1. Create evaluation dataset
python -m scripts.create_eval_dataset \
  --interactive \
  --output data/eval_v1.jsonl

# 2. Run baseline evaluation
python -m scripts.run_rag_eval \
  --dataset data/eval_v1.jsonl \
  --run-id baseline_v1

# 3. View results
curl "http://localhost:8001/api/fin-ed/eval/runs/baseline_v1"
```

### After System Changes

```bash
# 1. Run evaluation with new version
python -m scripts.run_rag_eval \
  --dataset data/eval_v1.jsonl \
  --run-id after_reranker_update

# 2. Compare with baseline
curl "http://localhost:8001/api/fin-ed/eval/summary?run_ids=baseline_v1,after_reranker_update"
```

## 🐛 Troubleshooting

**Error: "Chunk IDs not found"**
- Check that chunk IDs exist in database
- Run: `SELECT COUNT(*) FROM fin_ed.chunks WHERE id IN (1,2,3)`

**Error: "Database connection failed"**
- Verify DATABASE_URL in .env
- Check PostgreSQL is running

**Low metrics across all queries**
- Verify embedding model is loaded correctly
- Check if documents are ingested: `SELECT COUNT(*) FROM fin_ed.chunks`
- Review retrieval logs for errors

## 📖 References

- NDCG: https://en.wikipedia.org/wiki/Discounted_cumulative_gain
- MRR: https://en.wikipedia.org/wiki/Mean_reciprocal_rank
- RAG Evaluation: https://arxiv.org/abs/2404.10067

## 🎉 Production Ready!

This evaluation system is production-ready with:
- ✅ Comprehensive metrics (NDCG, MRR, Recall, Precision)
- ✅ Database logging for trend analysis
- ✅ REST API for integration
- ✅ CLI scripts for automation
- ✅ Example datasets and templates
- ✅ Full documentation
- ✅ Error handling and logging

Start evaluating your RAG system today! 🚀
