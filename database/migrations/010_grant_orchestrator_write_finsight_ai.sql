-- Migration: 010_grant_orchestrator_write_finsight_ai.sql
-- Purpose : Give orchestrator_user write access to finsight_ai schema for conversation logging
-- Safe    : Grants only, idempotent

DO $$
BEGIN
    -- Ensure schema exists
    EXECUTE 'CREATE SCHEMA IF NOT EXISTS finsight_ai';

    -- Grant usage and full table privileges for conversations
    EXECUTE 'GRANT USAGE ON SCHEMA finsight_ai TO orchestrator_user';
    EXECUTE 'GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA finsight_ai TO orchestrator_user';
    EXECUTE 'GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA finsight_ai TO orchestrator_user';

    -- Future-proof default privileges for new tables/sequences
    EXECUTE 'ALTER DEFAULT PRIVILEGES IN SCHEMA finsight_ai GRANT ALL ON TABLES TO orchestrator_user';
    EXECUTE 'ALTER DEFAULT PRIVILEGES IN SCHEMA finsight_ai GRANT ALL ON SEQUENCES TO orchestrator_user';
END$$;

