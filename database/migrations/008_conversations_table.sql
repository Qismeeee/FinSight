-- Migration: 008_conversations_table.sql
-- Description: Create conversations table for orchestrator service
-- Created: 2024
-- Schema: finsight_ai

-- Create schema if not exists
CREATE SCHEMA IF NOT EXISTS finsight_ai;

-- Conversations table for storing chat history
CREATE TABLE IF NOT EXISTS finsight_ai.conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    session_id VARCHAR(255) NOT NULL,
    conversation_id UUID NOT NULL,
    message_type VARCHAR(20) NOT NULL CHECK (message_type IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    content_type VARCHAR(50) DEFAULT 'text',
    ai_model_used VARCHAR(100),
    confidence_score FLOAT,
    response_time_ms INTEGER,
    tokens_used INTEGER,
    relevant_documents UUID[],
    relevant_chunks UUID[],
    processing_steps JSONB DEFAULT '{}',
    user_context JSONB DEFAULT '{}',
    helpful_rating INTEGER CHECK (helpful_rating >= 1 AND helpful_rating <= 5),
    user_feedback TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON finsight_ai.conversations(user_id);
CREATE INDEX IF NOT EXISTS idx_conversations_conversation_id ON finsight_ai.conversations(conversation_id);
CREATE INDEX IF NOT EXISTS idx_conversations_session_id ON finsight_ai.conversations(session_id);
CREATE INDEX IF NOT EXISTS idx_conversations_created_at ON finsight_ai.conversations(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_conversations_user_conversation ON finsight_ai.conversations(user_id, conversation_id);

-- Trigger for updated_at
CREATE OR REPLACE FUNCTION finsight_ai.update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS tr_conversations_updated_at ON finsight_ai.conversations;
CREATE TRIGGER tr_conversations_updated_at
    BEFORE UPDATE ON finsight_ai.conversations
    FOR EACH ROW
    EXECUTE FUNCTION finsight_ai.update_updated_at_column();

COMMENT ON TABLE finsight_ai.conversations IS 'Chat conversations between users and AI orchestrator';
