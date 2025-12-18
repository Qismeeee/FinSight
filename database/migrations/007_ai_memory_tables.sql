-- Migration: 007_ai_memory_tables.sql
-- Description: AI Memory System tables for FinSight
-- Created: 2024
-- Schema: fin_ed

-- Ensure pgvector extension is available
CREATE EXTENSION IF NOT EXISTS vector;

-- ============================================
-- AI Chat Sessions
-- ============================================
CREATE TABLE IF NOT EXISTS fin_ed.ai_sessions (
    id SERIAL PRIMARY KEY,
    session_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    user_id INTEGER NOT NULL,
    title VARCHAR(255),
    session_type VARCHAR(50) DEFAULT 'chat',  -- chat, analysis, planning
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ,
    is_active BOOLEAN DEFAULT TRUE
);

CREATE INDEX IF NOT EXISTS idx_ai_sessions_user_id ON fin_ed.ai_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_ai_sessions_session_id ON fin_ed.ai_sessions(session_id);
CREATE INDEX IF NOT EXISTS idx_ai_sessions_active ON fin_ed.ai_sessions(user_id, is_active) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_ai_sessions_created ON fin_ed.ai_sessions(created_at DESC);

-- ============================================
-- AI Conversation Messages
-- ============================================
CREATE TABLE IF NOT EXISTS fin_ed.ai_messages (
    id SERIAL PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES fin_ed.ai_sessions(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant', 'system', 'tool')),
    content TEXT NOT NULL,
    content_type VARCHAR(50) DEFAULT 'text',  -- text, markdown, json, tool_call, tool_result
    embedding vector(384),  -- Smaller dimension for memory (faster)
    token_count INTEGER,
    metadata JSONB DEFAULT '{}',  -- tool_calls, citations, model_used, etc.
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ai_messages_session ON fin_ed.ai_messages(session_id);
CREATE INDEX IF NOT EXISTS idx_ai_messages_role ON fin_ed.ai_messages(session_id, role);
CREATE INDEX IF NOT EXISTS idx_ai_messages_created ON fin_ed.ai_messages(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ai_messages_embedding ON fin_ed.ai_messages 
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)
    WHERE embedding IS NOT NULL;

-- ============================================
-- AI User Memories (Long-term)
-- ============================================
CREATE TABLE IF NOT EXISTS fin_ed.ai_user_memories (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    memory_type VARCHAR(50) NOT NULL,  -- preference, fact, summary, goal, behavior
    category VARCHAR(100),  -- spending, saving, investment, budget, general
    key VARCHAR(255),  -- unique key within user+type+category
    content TEXT NOT NULL,
    embedding vector(384),
    confidence FLOAT DEFAULT 1.0 CHECK (confidence >= 0 AND confidence <= 1),
    source_session_id INTEGER REFERENCES fin_ed.ai_sessions(id) ON DELETE SET NULL,
    source_message_id INTEGER REFERENCES fin_ed.ai_messages(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    access_count INTEGER DEFAULT 0,
    last_accessed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ,
    is_active BOOLEAN DEFAULT TRUE,
    
    CONSTRAINT unique_user_memory UNIQUE (user_id, memory_type, category, key)
);

CREATE INDEX IF NOT EXISTS idx_ai_user_memories_user ON fin_ed.ai_user_memories(user_id);
CREATE INDEX IF NOT EXISTS idx_ai_user_memories_type ON fin_ed.ai_user_memories(user_id, memory_type);
CREATE INDEX IF NOT EXISTS idx_ai_user_memories_category ON fin_ed.ai_user_memories(user_id, category);
CREATE INDEX IF NOT EXISTS idx_ai_user_memories_active ON fin_ed.ai_user_memories(user_id, is_active) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_ai_user_memories_embedding ON fin_ed.ai_user_memories 
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)
    WHERE embedding IS NOT NULL;

-- ============================================
-- AI Tasks (Working Memory for Multi-step)
-- ============================================
CREATE TABLE IF NOT EXISTS fin_ed.ai_tasks (
    id SERIAL PRIMARY KEY,
    task_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    session_id INTEGER REFERENCES fin_ed.ai_sessions(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL,
    task_type VARCHAR(100) NOT NULL,  -- budget_analysis, spending_review, goal_planning
    status VARCHAR(50) DEFAULT 'pending',  -- pending, in_progress, completed, failed, cancelled
    description TEXT,
    steps JSONB DEFAULT '[]',  -- [{step_id, name, status, result, error}]
    current_step INTEGER DEFAULT 0,
    context JSONB DEFAULT '{}',  -- accumulated context/state
    result JSONB,
    error_message TEXT,
    priority INTEGER DEFAULT 5 CHECK (priority >= 1 AND priority <= 10),
    retry_count INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_ai_tasks_user ON fin_ed.ai_tasks(user_id);
CREATE INDEX IF NOT EXISTS idx_ai_tasks_session ON fin_ed.ai_tasks(session_id);
CREATE INDEX IF NOT EXISTS idx_ai_tasks_status ON fin_ed.ai_tasks(status);
CREATE INDEX IF NOT EXISTS idx_ai_tasks_task_id ON fin_ed.ai_tasks(task_id);
CREATE INDEX IF NOT EXISTS idx_ai_tasks_pending ON fin_ed.ai_tasks(user_id, status, priority DESC) 
    WHERE status IN ('pending', 'in_progress');

-- ============================================
-- Triggers for updated_at
-- ============================================
CREATE OR REPLACE FUNCTION fin_ed.update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS tr_ai_sessions_updated_at ON fin_ed.ai_sessions;
CREATE TRIGGER tr_ai_sessions_updated_at
    BEFORE UPDATE ON fin_ed.ai_sessions
    FOR EACH ROW
    EXECUTE FUNCTION fin_ed.update_updated_at_column();

DROP TRIGGER IF EXISTS tr_ai_user_memories_updated_at ON fin_ed.ai_user_memories;
CREATE TRIGGER tr_ai_user_memories_updated_at
    BEFORE UPDATE ON fin_ed.ai_user_memories
    FOR EACH ROW
    EXECUTE FUNCTION fin_ed.update_updated_at_column();

DROP TRIGGER IF EXISTS tr_ai_tasks_updated_at ON fin_ed.ai_tasks;
CREATE TRIGGER tr_ai_tasks_updated_at
    BEFORE UPDATE ON fin_ed.ai_tasks
    FOR EACH ROW
    EXECUTE FUNCTION fin_ed.update_updated_at_column();

-- ============================================
-- Comments
-- ============================================
COMMENT ON TABLE fin_ed.ai_sessions IS 'AI chat sessions with users';
COMMENT ON TABLE fin_ed.ai_messages IS 'Conversation history with optional embeddings for semantic search';
COMMENT ON TABLE fin_ed.ai_user_memories IS 'Long-term user memories: preferences, facts, summaries';
COMMENT ON TABLE fin_ed.ai_tasks IS 'Working memory for multi-step AI tasks';
