-- Add production metrics columns (không cần ground truth)
-- These metrics can be computed from retrieval results and response

DO $$
BEGIN
    -- Average rerank score of top chunks
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' 
        AND table_name = 'rag_evaluations' 
        AND column_name = 'avg_rerank_score'
    ) THEN
        ALTER TABLE fin_ed.rag_evaluations ADD COLUMN avg_rerank_score REAL;
    END IF;

    -- Average citation relevance score
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' 
        AND table_name = 'rag_evaluations' 
        AND column_name = 'citations_avg_relevance'
    ) THEN
        ALTER TABLE fin_ed.rag_evaluations ADD COLUMN citations_avg_relevance REAL;
    END IF;

    -- Answer length in characters
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' 
        AND table_name = 'rag_evaluations' 
        AND column_name = 'answer_length_chars'
    ) THEN
        ALTER TABLE fin_ed.rag_evaluations ADD COLUMN answer_length_chars INT;
    END IF;

    -- Query complexity (simple/normal/high)
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' 
        AND table_name = 'rag_evaluations' 
        AND column_name = 'query_complexity'
    ) THEN
        ALTER TABLE fin_ed.rag_evaluations ADD COLUMN query_complexity TEXT;
    END IF;

    -- Has results flag (no_results_rate = 1 - has_results)
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' 
        AND table_name = 'rag_evaluations' 
        AND column_name = 'has_results'
    ) THEN
        ALTER TABLE fin_ed.rag_evaluations ADD COLUMN has_results BOOLEAN DEFAULT TRUE;
    END IF;

    -- Cache hit flag
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' 
        AND table_name = 'rag_evaluations' 
        AND column_name = 'cache_hit'
    ) THEN
        ALTER TABLE fin_ed.rag_evaluations ADD COLUMN cache_hit BOOLEAN DEFAULT FALSE;
    END IF;
END $$;

-- Add indexes for common queries
CREATE INDEX IF NOT EXISTS idx_rag_eval_has_results ON fin_ed.rag_evaluations(has_results);
CREATE INDEX IF NOT EXISTS idx_rag_eval_complexity ON fin_ed.rag_evaluations(query_complexity);
CREATE INDEX IF NOT EXISTS idx_rag_eval_avg_rerank ON fin_ed.rag_evaluations(avg_rerank_score) WHERE avg_rerank_score IS NOT NULL;

-- Comments
COMMENT ON COLUMN fin_ed.rag_evaluations.avg_rerank_score IS 'Average rerank score of retrieved chunks (0-1, higher = more relevant)';
COMMENT ON COLUMN fin_ed.rag_evaluations.citations_avg_relevance IS 'Average relevance score of citations (0-1)';
COMMENT ON COLUMN fin_ed.rag_evaluations.answer_length_chars IS 'Answer length in characters';
COMMENT ON COLUMN fin_ed.rag_evaluations.query_complexity IS 'Query complexity: simple/normal/high';
COMMENT ON COLUMN fin_ed.rag_evaluations.has_results IS 'Whether query returned any citations (for no_results_rate calculation)';
COMMENT ON COLUMN fin_ed.rag_evaluations.cache_hit IS 'Whether response was served from cache';


