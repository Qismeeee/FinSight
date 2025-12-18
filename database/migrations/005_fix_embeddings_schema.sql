-- Migration: Fix embeddings schema for pgvector support
-- Addresses: ERROR: type "vector" does not exist

-- First ensure pgvector extension is created with proper permissions
CREATE EXTENSION IF NOT EXISTS vector SCHEMA public;

-- Create embeddings schema if it doesn't exist
CREATE SCHEMA IF NOT EXISTS finsight_embeddings;

-- Create documents table for embeddings
CREATE TABLE IF NOT EXISTS finsight_embeddings.documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    filename VARCHAR(255) NOT NULL,
    original_url TEXT,
    file_type VARCHAR(50) DEFAULT 'pdf',
    file_size BIGINT,
    content_type VARCHAR(100),
    title TEXT,
    description TEXT,
    upload_source VARCHAR(50) DEFAULT 'manual',
    processing_status VARCHAR(20) DEFAULT 'pending',
    error_message TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create document_chunks table for embeddings
CREATE TABLE IF NOT EXISTS finsight_embeddings.document_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES finsight_embeddings.documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    chunk_text TEXT NOT NULL,
    token_count INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create document_embeddings table with VECTOR support
CREATE TABLE IF NOT EXISTS finsight_embeddings.document_embeddings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES finsight_embeddings.documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    chunk_text TEXT NOT NULL,
    embedding VECTOR(384), -- Using 384 dimensions for typical embedding models
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    FOREIGN KEY (document_id) REFERENCES finsight_embeddings.documents(id) ON DELETE CASCADE
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_embeddings_document_id ON finsight_embeddings.document_embeddings(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON finsight_embeddings.document_chunks(document_id);

-- Create vector index for similarity search (create after data insertion for better performance)
-- CREATE INDEX IF NOT EXISTS idx_embeddings_vector_cosine ON finsight_embeddings.document_embeddings
-- USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- Grant permissions
GRANT ALL ON SCHEMA finsight_embeddings TO finsight;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA finsight_embeddings TO finsight;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA finsight_embeddings TO finsight;

-- Add comments
COMMENT ON SCHEMA finsight_embeddings IS 'Document embedding storage and retrieval system';
COMMENT ON TABLE finsight_embeddings.documents IS 'Original documents metadata';
COMMENT ON TABLE finsight_embeddings.document_chunks IS 'Split document chunks for processing';
COMMENT ON TABLE finsight_embeddings.document_embeddings IS 'Document chunks with vector embeddings';