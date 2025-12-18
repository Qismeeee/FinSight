-- Migration: Update fin_ed schema for RAG Phase 1
-- Run this if database already exists to add missing columns

-- Add missing columns to documents table
DO $$ 
BEGIN
    -- file_type column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'file_type') THEN
        ALTER TABLE fin_ed.documents ADD COLUMN file_type TEXT;
    END IF;
    
    -- total_pages column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'total_pages') THEN
        ALTER TABLE fin_ed.documents ADD COLUMN total_pages INT;
    END IF;
    
    -- total_chunks column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'total_chunks') THEN
        ALTER TABLE fin_ed.documents ADD COLUMN total_chunks INT DEFAULT 0;
    END IF;
    
    -- total_tokens column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'total_tokens') THEN
        ALTER TABLE fin_ed.documents ADD COLUMN total_tokens INT DEFAULT 0;
    END IF;
    
    -- content_hash column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'content_hash') THEN
        ALTER TABLE fin_ed.documents ADD COLUMN content_hash TEXT;
    END IF;
    
    -- version column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'version') THEN
        ALTER TABLE fin_ed.documents ADD COLUMN version INT DEFAULT 1;
    END IF;
    
    -- status column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'status') THEN
        ALTER TABLE fin_ed.documents ADD COLUMN status TEXT DEFAULT 'processing';
    END IF;
    
    -- indexed_at column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' AND table_name = 'documents' AND column_name = 'indexed_at') THEN
        ALTER TABLE fin_ed.documents ADD COLUMN indexed_at TIMESTAMPTZ;
    END IF;
    
    -- Add page_number to chunks if missing
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' AND table_name = 'chunks' AND column_name = 'page_number') THEN
        ALTER TABLE fin_ed.chunks ADD COLUMN page_number INT;
    END IF;
END $$;

-- Add unique constraint for deduplication (ignore if exists)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint 
        WHERE conname = 'unique_document_chunk_hash'
    ) THEN
        ALTER TABLE fin_ed.chunks 
        ADD CONSTRAINT unique_document_chunk_hash 
        UNIQUE (document_id, text_hash);
    END IF;
EXCEPTION WHEN duplicate_table THEN
    -- Constraint already exists
    NULL;
END $$;

-- Verify migration
SELECT 
    column_name, 
    data_type 
FROM information_schema.columns 
WHERE table_schema = 'fin_ed' 
  AND table_name = 'documents'
ORDER BY ordinal_position;
