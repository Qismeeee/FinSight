-- Migration: Add missing embedding column to fin_ed.chunks
-- Fixes: ERROR: column c.embedding does not exist
-- 
-- This migration adds the embedding column that should exist according to
-- the schema definition in 04_fin_ed_schema.sql

BEGIN;

-- Check if pgvector extension exists, create if not
CREATE EXTENSION IF NOT EXISTS vector;

-- Add embedding column if it doesn't exist
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' 
        AND table_name = 'chunks' 
        AND column_name = 'embedding'
    ) THEN
        -- Add embedding column with VECTOR(768) type
        -- Using 768 dimensions for multilingual-e5-base model
        ALTER TABLE fin_ed.chunks 
        ADD COLUMN embedding VECTOR(768);
        
        RAISE NOTICE 'Added embedding column to fin_ed.chunks';
    ELSE
        RAISE NOTICE 'embedding column already exists in fin_ed.chunks';
    END IF;
END $$;

-- Create vector index if it doesn't exist and there's data
DO $$
DECLARE
    chunk_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO chunk_count FROM fin_ed.chunks;
    
    IF chunk_count > 0 THEN
        -- Drop existing index if present
        DROP INDEX IF EXISTS fin_ed.idx_chunks_embedding_ivfflat;
        
        -- Calculate lists parameter (recommended: rows/1000, min 10)
        DECLARE
            lists INTEGER;
        BEGIN
            lists := GREATEST(10, chunk_count / 1000);
            
            -- Create IVFFlat index for cosine distance
            EXECUTE format('
                CREATE INDEX idx_chunks_embedding_ivfflat 
                ON fin_ed.chunks 
                USING ivfflat (embedding vector_cosine_ops)
                WITH (lists = %s)
            ', lists);
            
            RAISE NOTICE 'Created vector index for % chunks (lists=%)', chunk_count, lists;
        END;
    ELSE
        RAISE NOTICE 'No chunks found, skipping index creation';
    END IF;
END $$;

-- Analyze table for query optimizer
ANALYZE fin_ed.chunks;

COMMIT;

-- Verify migration
SELECT 
    column_name, 
    data_type,
    udt_name
FROM information_schema.columns 
WHERE table_schema = 'fin_ed' 
  AND table_name = 'chunks'
  AND column_name = 'embedding';

