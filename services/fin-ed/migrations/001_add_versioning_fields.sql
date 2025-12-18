-- Migration 001: Add versioning and metadata fields to knowledge_documents and knowledge_chunks
-- Purpose: Support content versioning, source tracking, and language detection
-- Date: 2025-11-22

-- ==========================================
-- 1. Add columns to knowledge_documents
-- ==========================================

ALTER TABLE knowledge_documents
    ADD COLUMN IF NOT EXISTS source_type VARCHAR(50),
    ADD COLUMN IF NOT EXISTS language VARCHAR(10) DEFAULT 'vi' NOT NULL,
    ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'completed' NOT NULL,
    ADD COLUMN IF NOT EXISTS content_hash VARCHAR(64),
    ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1,
    ADD COLUMN IF NOT EXISTS total_chunks INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS total_tokens INTEGER,
    ADD COLUMN IF NOT EXISTS indexed_at TIMESTAMP;

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_kdocs_content_hash ON knowledge_documents (content_hash);
CREATE INDEX IF NOT EXISTS idx_kdocs_source_type_lang ON knowledge_documents (source_type, language);
CREATE INDEX IF NOT EXISTS idx_kdocs_status_created ON knowledge_documents (status, created_at);

-- ==========================================
-- 2. Add columns to knowledge_chunks
-- ==========================================

ALTER TABLE knowledge_chunks
    ADD COLUMN IF NOT EXISTS token_count INTEGER,
    ADD COLUMN IF NOT EXISTS rerank_score DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS classification_score DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS z_score DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS similarity_score DOUBLE PRECISION;

-- ==========================================
-- 3. Fix FTS index for Vietnamese (use 'simple' instead of 'english')
-- ==========================================

DROP INDEX IF EXISTS idx_chunks_fts;

CREATE INDEX IF NOT EXISTS idx_chunks_fts 
ON knowledge_chunks USING GIN(to_tsvector('simple', text));

-- ==========================================
-- 4. Create content_sources table for web crawling
-- ==========================================

CREATE TYPE source_kind_enum AS ENUM ('website', 'rss', 'api', 'file_share', 'manual');

CREATE TABLE IF NOT EXISTS content_sources (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    institution_code VARCHAR(50),               -- e.g. 'VCB', 'NHNN', 'TCB'
    source_kind source_kind_enum NOT NULL,      -- website/rss/api/manual
    base_url TEXT,                              -- for website/api/rss
    start_urls TEXT[],                          -- seed URLs
    allowed_url_patterns TEXT[],                -- regex or glob patterns
    denied_url_patterns TEXT[],
    default_source_type VARCHAR(50) NOT NULL DEFAULT 'web_scrape',
    default_language VARCHAR(10) NOT NULL DEFAULT 'vi',
    crawl_depth INTEGER DEFAULT 2,
    max_pages INTEGER DEFAULT 1000,
    schedule_cron VARCHAR(100),                 -- e.g. '0 */6 * * *'
    enabled BOOLEAN NOT NULL DEFAULT TRUE,

    parser_config JSONB DEFAULT '{}'::jsonb,    -- CSS selectors, PDF link patterns, etc.
    auth_config JSONB DEFAULT '{}'::jsonb,      -- if login/API keys needed
    last_run_at TIMESTAMP,
    last_success_at TIMESTAMP,
    last_status VARCHAR(20),
    last_error TEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_content_sources_enabled ON content_sources (enabled);
CREATE INDEX IF NOT EXISTS idx_content_sources_institution ON content_sources (institution_code);

-- ==========================================
-- 5. Seed initial content_sources for Vietnamese banks and NHNN
-- ==========================================

INSERT INTO content_sources (name, institution_code, source_kind, base_url, start_urls, enabled, parser_config, schedule_cron)
VALUES
    -- NHNN (State Bank of Vietnam) - Legal documents
    ('NHNN - Thông tư/Quyết định', 'NHNN', 'website', 'https://www.sbv.gov.vn', 
     ARRAY['https://www.sbv.gov.vn/webcenter/portal/vi/menu/rm/ldpl/vbpl'],
     TRUE, '{"main_content_selector": ".content", "pdf_link_pattern": ".*\\.pdf$"}'::jsonb, '0 0 * * 1'),
    
    -- Vietcombank
    ('Vietcombank - Lãi suất', 'VCB', 'website', 'https://www.vietcombank.com.vn',
     ARRAY['https://www.vietcombank.com.vn/KHCN/Lai-suat'],
     TRUE, '{"main_content_selector": ".interest-rate-table"}'::jsonb, '0 */6 * * *'),
    
    -- Techcombank
    ('Techcombank - Biểu phí & Lãi suất', 'TCB', 'website', 'https://www.techcombank.com.vn',
     ARRAY['https://www.techcombank.com.vn/lai-suat', 'https://www.techcombank.com.vn/bieu-phi'],
     TRUE, '{"main_content_selector": ".rate-table"}'::jsonb, '0 */6 * * *'),
    
    -- ACB
    ('ACB - Sản phẩm thẻ & Lãi suất', 'ACB', 'website', 'https://www.acb.com.vn',
     ARRAY['https://www.acb.com.vn/wps/portal/acb/vi/ca-nhan/the/the-tin-dung'],
     TRUE, '{}'::jsonb, '0 */12 * * *'),
    
    -- Manual ingestion placeholder
    ('Manual Upload', 'MANUAL', 'manual', NULL, ARRAY[]::TEXT[], 
     TRUE, '{}'::jsonb, NULL)
ON CONFLICT DO NOTHING;

-- ==========================================
-- 6. Comments for documentation
-- ==========================================

COMMENT ON TABLE knowledge_documents IS 'Source documents with versioning and content tracking';
COMMENT ON TABLE knowledge_chunks IS 'Text chunks with embeddings (384-dim GemmaONNX)';
COMMENT ON TABLE content_sources IS 'Configuration for automated web crawling sources';

COMMENT ON COLUMN knowledge_documents.source_type IS 'Document source type (pdf, web_scrape, api, etc.)';
COMMENT ON COLUMN knowledge_documents.language IS 'Primary language (vi for Vietnamese)';
COMMENT ON COLUMN knowledge_documents.status IS 'Processing status (pending, processing, completed, failed)';
COMMENT ON COLUMN knowledge_documents.content_hash IS 'SHA256 hash for deduplication and version detection';
COMMENT ON COLUMN knowledge_documents.version IS 'Version counter (incremented on content change)';
COMMENT ON COLUMN knowledge_documents.total_chunks IS 'Number of chunks created from this document';
COMMENT ON COLUMN knowledge_documents.total_tokens IS 'Approximate total tokens in document';
COMMENT ON COLUMN knowledge_documents.indexed_at IS 'Timestamp when fully indexed';
