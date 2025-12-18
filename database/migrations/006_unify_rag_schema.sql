-- 006_unify_rag_schema.sql
-- Migration to unify RAG schema to fin_ed only
-- 
-- This migration:
-- 1. Adds error_message column to fin_ed.documents
-- 2. Adds rag_query_logs table to fin_ed schema
-- 3. Drops legacy RAG tables that are no longer used
--
-- Before running this migration, ensure:
-- - All RAG operations use fin_ed.documents and fin_ed.chunks
-- - No code references finsight_embeddings.documents or finsight_documents.financial_knowledge
--
-- Run with: psql -h localhost -p 5555 -U finsight -d finsight -f 006_unify_rag_schema.sql

BEGIN;

-- ============================================================================
-- STEP 1: Add error_message column to fin_ed.documents if missing
-- ============================================================================

DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'fin_ed' 
        AND table_name = 'documents' 
        AND column_name = 'error_message'
    ) THEN
        ALTER TABLE fin_ed.documents ADD COLUMN error_message TEXT;
        RAISE NOTICE 'Added error_message column to fin_ed.documents';
    ELSE
        RAISE NOTICE 'error_message column already exists in fin_ed.documents';
    END IF;
END $$;

-- ============================================================================
-- STEP 2: Create RAG query logs table in fin_ed schema
-- ============================================================================

CREATE TABLE IF NOT EXISTS fin_ed.rag_query_logs (
    id BIGSERIAL PRIMARY KEY,
    session_id VARCHAR(255) NOT NULL,
    question TEXT NOT NULL,
    answer TEXT,
    confidence_score INTEGER, -- 0-100
    response_time_ms INTEGER,
    citations_count INTEGER DEFAULT 0,
    model_used VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rag_query_logs_session 
ON fin_ed.rag_query_logs(session_id, created_at DESC);

COMMENT ON TABLE fin_ed.rag_query_logs IS 'RAG query logs for the fin-ed service';

-- ============================================================================
-- STEP 3: Drop legacy RAG tables (finsight_embeddings schema)
-- ============================================================================

-- Drop tables in correct order (respecting foreign keys)
DROP TABLE IF EXISTS finsight_embeddings.document_embeddings CASCADE;
DROP TABLE IF EXISTS finsight_embeddings.documents CASCADE;
DROP TABLE IF EXISTS finsight_embeddings.vector_query_logs CASCADE;
DROP TABLE IF EXISTS finsight_embeddings.document_chunks CASCADE;

RAISE NOTICE 'Dropped legacy tables from finsight_embeddings schema';

-- ============================================================================
-- STEP 4: Drop legacy RAG tables (finsight_documents schema)
-- ============================================================================

DROP TABLE IF EXISTS finsight_documents.financial_knowledge CASCADE;

RAISE NOTICE 'Dropped legacy tables from finsight_documents schema';

-- ============================================================================
-- STEP 5: Verify fin_ed schema is intact
-- ============================================================================

DO $$
DECLARE
    doc_count INTEGER;
    chunk_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO doc_count FROM fin_ed.documents;
    SELECT COUNT(*) INTO chunk_count FROM fin_ed.chunks;
    
    RAISE NOTICE 'fin_ed.documents: % rows', doc_count;
    RAISE NOTICE 'fin_ed.chunks: % rows', chunk_count;
    
    IF doc_count = 0 THEN
        RAISE WARNING 'fin_ed.documents is empty - you may need to re-ingest documents';
    END IF;
END $$;

-- ============================================================================
-- STEP 6: Grant permissions
-- ============================================================================

GRANT USAGE ON SCHEMA fin_ed TO finsight;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA fin_ed TO finsight;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA fin_ed TO finsight;

COMMIT;

-- ============================================================================
-- Summary of changes:
-- ============================================================================
-- 
-- ADDED:
--   - fin_ed.documents.error_message column
--   - fin_ed.rag_query_logs table
--
-- REMOVED:
--   - finsight_embeddings.documents
--   - finsight_embeddings.document_embeddings  
--   - finsight_embeddings.document_chunks
--   - finsight_embeddings.vector_query_logs
--   - finsight_documents.financial_knowledge
--
-- UNIFIED RAG SCHEMA:
--   - fin_ed.documents: Document metadata with status tracking
--   - fin_ed.chunks: Document chunks with vector embeddings (768 dim)
--   - fin_ed.rag_query_logs: Query logging for analytics
--
-- ============================================================================
