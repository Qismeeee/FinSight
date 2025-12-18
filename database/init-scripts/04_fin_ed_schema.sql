-- =====================================================
-- FIN-ED SERVICE SCHEMA (pgvector)
-- Owner: fin-ed-service (port 8003)
-- =====================================================
-- Tables: documents, chunks (with vector embeddings)
-- For financial education RAG with pgvector
-- =====================================================
-- NOTE: Extensions and schema created in 00_roles_and_schemas.sql
-- This file creates tables only
-- =====================================================

-- Documents table: stores metadata about source PDFs/articles
CREATE TABLE IF NOT EXISTS fin_ed.documents (
  id              BIGSERIAL PRIMARY KEY,
  external_id     TEXT UNIQUE,                   -- filename or business ID
  title           TEXT NOT NULL,
  source_type     TEXT DEFAULT 'pdf',            -- 'pdf', 'html', 'txt', 'faq'
  language        TEXT DEFAULT 'vi',
  file_path       TEXT,
  file_type       TEXT,                          -- file extension (pdf, docx, etc.)
  file_size       BIGINT,
  total_pages     INT,                           -- number of pages (for PDFs)
  total_chunks    INT DEFAULT 0,                 -- total chunks after processing
  total_tokens    INT DEFAULT 0,                 -- approximate total tokens
  content_hash    TEXT,                          -- SHA256 for content change detection
  version         INT DEFAULT 1,                 -- document version for updates
  status          TEXT DEFAULT 'processing',     -- uploaded, processing, completed, failed
  error_message   TEXT,                          -- error details if status = 'failed'
  indexed_at      TIMESTAMPTZ,                   -- when document was indexed
  metadata        JSONB DEFAULT '{}'::JSONB,     -- additional metadata
  created_at      TIMESTAMPTZ DEFAULT now(),
  updated_at      TIMESTAMPTZ DEFAULT now()
);

-- Chunks table: stores document chunks with embeddings and FTS support
-- EMBEDDING_DIM = 768 (for multilingual-e5-base or similar)
-- Adjust if using different embedding model
CREATE TABLE IF NOT EXISTS fin_ed.chunks (
  id                   BIGSERIAL PRIMARY KEY,
  document_id          BIGINT NOT NULL REFERENCES fin_ed.documents(id) ON DELETE CASCADE,
  chunk_index          INT NOT NULL DEFAULT 0,    -- position in document
  page_number          INT,                       -- page number in document
  text                 TEXT NOT NULL,
  text_hash            TEXT,                      -- SHA256 for deduplication
  embedding            VECTOR(768) NOT NULL,      -- dense embedding vector
  
  -- Full-text search support (generated column for automatic updates)
  fts_tsv              TSVECTOR GENERATED ALWAYS AS
                        (to_tsvector('simple', coalesce(text, ''))) STORED,
  
  -- Retrieval quality metrics (computed during retrieval)
  rerank_score         REAL,
  classification_score REAL,
  z_score              REAL,
  
  -- Metadata
  metadata             JSONB DEFAULT '{}'::JSONB,
  created_at           TIMESTAMPTZ DEFAULT now(),
  
  -- Unique constraint for deduplication
  CONSTRAINT unique_document_chunk_hash UNIQUE (document_id, text_hash)
);

-- Indexes for efficient retrieval
-- Note: Build IVFFlat AFTER initial bulk load to avoid slow inserts
-- For development, start without this index and add it when you have data

-- Dense vector search index (IVFFlat for production)
-- Lists parameter: sqrt(total_rows) is a good starting point
-- Start with 100 lists, adjust based on data size
CREATE INDEX IF NOT EXISTS idx_chunks_embedding_ivfflat
  ON fin_ed.chunks
  USING ivfflat (embedding vector_cosine_ops)
  WITH (lists = 100);

-- Full-text search index (GIN for fast text search)
CREATE INDEX IF NOT EXISTS idx_chunks_fts
  ON fin_ed.chunks
  USING gin (fts_tsv);

-- Trigram index for fuzzy text matching (optional, for better Vietnamese support)
CREATE INDEX IF NOT EXISTS idx_chunks_text_trgm
  ON fin_ed.chunks
  USING gin (text gin_trgm_ops);

-- Foreign key and hash indexes
CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON fin_ed.chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_text_hash ON fin_ed.chunks(text_hash);
CREATE INDEX IF NOT EXISTS idx_documents_external_id ON fin_ed.documents(external_id);

-- Function to update document updated_at timestamp
CREATE OR REPLACE FUNCTION fin_ed.update_document_timestamp()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to auto-update document timestamp
CREATE TRIGGER trg_documents_updated_at
BEFORE UPDATE ON fin_ed.documents
FOR EACH ROW
EXECUTE FUNCTION fin_ed.update_document_timestamp();

-- View for document statistics
CREATE OR REPLACE VIEW fin_ed.document_stats AS
SELECT 
  d.id,
  d.title,
  d.external_id,
  d.source_type,
  d.language,
  COUNT(c.id) as chunk_count,
  AVG(LENGTH(c.text)) as avg_chunk_length,
  d.created_at,
  d.updated_at
FROM fin_ed.documents d
LEFT JOIN fin_ed.chunks c ON d.id = c.document_id
GROUP BY d.id, d.title, d.external_id, d.source_type, d.language, d.created_at, d.updated_at;

-- Grant permissions to fin_ed service user (created in 00_roles_and_schemas.sql)
-- Note: fin_ed_user already has grants from 00_roles_and_schemas.sql
-- These are for backwards compatibility with admin user
GRANT USAGE ON SCHEMA fin_ed TO finsight;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA fin_ed TO finsight;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA fin_ed TO finsight;

-- =====================================================
-- CHAT SESSIONS AND MESSAGES (Chatbot History)
-- =====================================================
CREATE TABLE IF NOT EXISTS fin_ed.chat_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,  -- No FK to auth.users (service boundary)
    title VARCHAR(255) DEFAULT 'New conversation',
    is_active BOOLEAN DEFAULT TRUE,
    message_count INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT now(),
    last_message_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS fin_ed.chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES fin_ed.chat_sessions(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    
    -- AI metadata
    model_used VARCHAR(50),
    confidence_score REAL,
    processing_time_ms INTEGER,
    tokens_used INTEGER,
    
    -- User feedback
    helpful_rating INTEGER CHECK (helpful_rating >= 1 AND helpful_rating <= 5),
    feedback_text TEXT,
    feedback_categories TEXT[],
    
    -- RAG citations
    citations JSONB DEFAULT '[]'::JSONB,
    
    -- Metadata
    metadata JSONB DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Indexes for chat tables
CREATE INDEX IF NOT EXISTS idx_chat_sessions_user_id ON fin_ed.chat_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_last_message ON fin_ed.chat_sessions(last_message_at DESC);
CREATE INDEX IF NOT EXISTS idx_chat_messages_session_id ON fin_ed.chat_messages(session_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_created ON fin_ed.chat_messages(created_at DESC);

-- Function to update chat session on new message
CREATE OR REPLACE FUNCTION fin_ed.update_chat_session_on_message()
RETURNS TRIGGER AS $$
BEGIN
    UPDATE fin_ed.chat_sessions 
    SET 
        last_message_at = NEW.created_at,
        message_count = message_count + 1
    WHERE id = NEW.session_id;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_chat_message_insert
AFTER INSERT ON fin_ed.chat_messages
FOR EACH ROW
EXECUTE FUNCTION fin_ed.update_chat_session_on_message();

-- =====================================================
-- USER LEARNING PROGRESS (for personalization)
-- =====================================================
CREATE TABLE IF NOT EXISTS fin_ed.user_learning_progress (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    document_id BIGINT REFERENCES fin_ed.documents(id) ON DELETE CASCADE,
    topic VARCHAR(100),
    progress_percentage INTEGER DEFAULT 0 CHECK (progress_percentage >= 0 AND progress_percentage <= 100),
    quiz_score INTEGER,
    time_spent_seconds INTEGER DEFAULT 0,
    last_accessed_at TIMESTAMPTZ DEFAULT now(),
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_learning_progress_user ON fin_ed.user_learning_progress(user_id);

-- Comments for documentation
COMMENT ON SCHEMA fin_ed IS 'Financial education RAG system - vector storage and retrieval';
COMMENT ON TABLE fin_ed.documents IS 'Source documents (PDFs, articles) metadata';
COMMENT ON TABLE fin_ed.chunks IS 'Document chunks with embeddings and FTS support';
COMMENT ON TABLE fin_ed.chat_sessions IS 'User chat conversation sessions';
COMMENT ON TABLE fin_ed.chat_messages IS 'Individual chat messages with AI metadata';
COMMENT ON TABLE fin_ed.user_learning_progress IS 'User progress tracking for financial education';
COMMENT ON COLUMN fin_ed.chunks.embedding IS 'Dense vector embedding (dim=768) for semantic search';
COMMENT ON COLUMN fin_ed.chunks.fts_tsv IS 'Full-text search vector for lexical retrieval';
COMMENT ON COLUMN fin_ed.chunks.text_hash IS 'SHA256 hash for deduplication';
