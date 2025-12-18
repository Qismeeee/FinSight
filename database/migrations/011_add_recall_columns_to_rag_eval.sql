-- Add recall_at_5 and recall_at_10 columns to rag_evaluations table
-- These columns are needed for metrics collection

DO $$
BEGIN
    -- Add recall_at_5 column if it doesn't exist
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' 
        AND table_name = 'rag_evaluations' 
        AND column_name = 'recall_at_5'
    ) THEN
        ALTER TABLE fin_ed.rag_evaluations ADD COLUMN recall_at_5 REAL;
    END IF;

    -- Add recall_at_10 column if it doesn't exist
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' 
        AND table_name = 'rag_evaluations' 
        AND column_name = 'recall_at_10'
    ) THEN
        ALTER TABLE fin_ed.rag_evaluations ADD COLUMN recall_at_10 REAL;
    END IF;
END $$;

-- Add comments
COMMENT ON COLUMN fin_ed.rag_evaluations.recall_at_5 IS 'Recall@5 metric - fraction of relevant chunks found in top 5';
COMMENT ON COLUMN fin_ed.rag_evaluations.recall_at_10 IS 'Recall@10 metric - fraction of relevant chunks found in top 10';

