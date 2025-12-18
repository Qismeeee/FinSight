-- FinSight RAG Evaluation Metrics
-- Tracks retrieval quality (NDCG, MRR) and answer accuracy

CREATE TABLE IF NOT EXISTS fin_ed.rag_evaluations (
  id                    BIGSERIAL PRIMARY KEY,
  
  -- Query information
  query                 TEXT NOT NULL,
  query_language        TEXT DEFAULT 'vi',
  query_category        TEXT,                    -- e.g., 'budgeting', 'investment', 'credit'
  
  -- Retrieval metrics
  expected_chunk_ids    BIGINT[],                -- ground truth relevant chunks
  retrieved_chunk_ids   BIGINT[] NOT NULL,       -- actual retrieved chunks
  ndcg_at_5             REAL,                    -- Normalized Discounted Cumulative Gain @5
  ndcg_at_10            REAL,                    -- NDCG @10
  mrr_at_10             REAL,                    -- Mean Reciprocal Rank @10
  
  -- Retrieval stats
  dense_recall          REAL,                    -- recall from vector search
  fts_recall            REAL,                    -- recall from FTS
  rrf_score_avg         REAL,                    -- average RRF score
  rerank_score_avg      REAL,                    -- average reranking score
  
  -- Answer quality metrics
  answer_text           TEXT,
  expected_answer       TEXT,
  answer_correct        BOOLEAN,                 -- manual or auto-evaluated
  answer_quality_score  REAL,                    -- 0-1 quality score
  eval_method           TEXT,                    -- 'human', 'llm_auto', 'llm_judge'
  
  -- LLM information
  llm_model_used        TEXT,                    -- e.g., 'gpt-4o-mini', 'gpt-4o'
  llm_confidence        REAL,                    -- model confidence
  llm_tokens_used       INT,                     -- total tokens consumed
  
  -- Execution metrics
  retrieval_time_ms     INT,                     -- retrieval latency
  rerank_time_ms        INT,                     -- reranking latency
  llm_time_ms           INT,                     -- LLM generation latency
  total_time_ms         INT,                     -- end-to-end latency
  
  -- Metadata
  run_id                TEXT,                    -- batch evaluation ID
  user_id               TEXT,                    -- for user-specific analysis
  session_id            TEXT,
  metadata              JSONB DEFAULT '{}'::JSONB,
  created_at            TIMESTAMPTZ DEFAULT now()
);

-- Indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_rag_eval_run_id ON fin_ed.rag_evaluations(run_id);
CREATE INDEX IF NOT EXISTS idx_rag_eval_created_at ON fin_ed.rag_evaluations(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_rag_eval_category ON fin_ed.rag_evaluations(query_category);
CREATE INDEX IF NOT EXISTS idx_rag_eval_correct ON fin_ed.rag_evaluations(answer_correct) WHERE answer_correct IS NOT NULL;

-- View for evaluation summary statistics
CREATE OR REPLACE VIEW fin_ed.rag_evaluation_summary AS
SELECT
  run_id,
  COUNT(*) as total_queries,
  
  -- Retrieval metrics
  AVG(ndcg_at_5) as avg_ndcg_5,
  AVG(ndcg_at_10) as avg_ndcg_10,
  AVG(mrr_at_10) as avg_mrr_10,
  
  -- Answer accuracy
  COUNT(*) FILTER (WHERE answer_correct = true) as correct_answers,
  COUNT(*) FILTER (WHERE answer_correct = false) as incorrect_answers,
  ROUND(100.0 * COUNT(*) FILTER (WHERE answer_correct = true) / NULLIF(COUNT(*), 0), 2) as accuracy_percent,
  
  -- Performance
  AVG(retrieval_time_ms) as avg_retrieval_ms,
  AVG(rerank_time_ms) as avg_rerank_ms,
  AVG(llm_time_ms) as avg_llm_ms,
  AVG(total_time_ms) as avg_total_ms,
  
  -- LLM stats
  SUM(llm_tokens_used) as total_tokens,
  
  MIN(created_at) as eval_start,
  MAX(created_at) as eval_end
FROM fin_ed.rag_evaluations
GROUP BY run_id;

-- View for per-category performance
CREATE OR REPLACE VIEW fin_ed.rag_category_performance AS
SELECT
  query_category,
  COUNT(*) as query_count,
  AVG(ndcg_at_5) as avg_ndcg_5,
  AVG(answer_quality_score) as avg_quality,
  ROUND(100.0 * COUNT(*) FILTER (WHERE answer_correct = true) / NULLIF(COUNT(*), 0), 2) as accuracy_percent,
  AVG(total_time_ms) as avg_latency_ms
FROM fin_ed.rag_evaluations
WHERE query_category IS NOT NULL
GROUP BY query_category
ORDER BY query_count DESC;

-- Grant permissions
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA fin_ed TO finsight;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA fin_ed TO finsight;

-- Comments
COMMENT ON TABLE fin_ed.rag_evaluations IS 'RAG pipeline evaluation metrics and quality tracking';
COMMENT ON COLUMN fin_ed.rag_evaluations.ndcg_at_5 IS 'Normalized Discounted Cumulative Gain at rank 5';
COMMENT ON COLUMN fin_ed.rag_evaluations.mrr_at_10 IS 'Mean Reciprocal Rank at rank 10';
COMMENT ON VIEW fin_ed.rag_evaluation_summary IS 'Aggregated evaluation metrics per run';
