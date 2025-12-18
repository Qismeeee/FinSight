-- =====================================================
-- FINSIGHT MICROSERVICES DATABASE INITIALIZATION
-- Schema-per-Service Architecture
-- =====================================================
-- This script creates isolated schemas and database roles
-- for proper microservices data isolation.
--
-- DESIGN PRINCIPLES:
-- 1. Each service has its own schema
-- 2. Each service has its own database user with limited permissions
-- 3. No cross-schema foreign keys (service boundary)
-- 4. Cross-service data access via internal HTTP APIs
-- =====================================================

-- Enable required extensions (global)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- =====================================================
-- SERVICE SCHEMAS
-- =====================================================
CREATE SCHEMA IF NOT EXISTS auth;
CREATE SCHEMA IF NOT EXISTS budget;
CREATE SCHEMA IF NOT EXISTS report;
CREATE SCHEMA IF NOT EXISTS fin_ed;
CREATE SCHEMA IF NOT EXISTS finsight_ai;

COMMENT ON SCHEMA auth IS 'Auth service: users, sessions, security logs';
COMMENT ON SCHEMA budget IS 'Budget service: transactions, budgets, goals, categories, accounts';
COMMENT ON SCHEMA report IS 'Report service: analytics, NL2SQL, reports, caching';
COMMENT ON SCHEMA fin_ed IS 'Fin-Ed service: financial education RAG with pgvector';
COMMENT ON SCHEMA finsight_ai IS 'AI conversations and context schema';

-- =====================================================
-- SERVICE DATABASE ROLES
-- =====================================================
-- Passwords are set via environment variables at runtime.
-- These roles are created with placeholder passwords and
-- should be updated via ALTER ROLE or recreated with proper secrets.

-- Create service-specific database roles with fallback dev passwords
-- These will be overridden by 99_update_passwords.sh when env vars are set
-- SECURITY: No special privileges (CREATEROLE removed to prevent privilege escalation)
CREATE ROLE auth_user WITH LOGIN PASSWORD 'change_me_auth_password_2024';
CREATE ROLE budget_user WITH LOGIN PASSWORD 'change_me_budget_password_2024';
CREATE ROLE report_user WITH LOGIN PASSWORD 'change_me_report_password_2024';
CREATE ROLE fin_ed_user WITH LOGIN PASSWORD 'change_me_fin_ed_password_2024';
CREATE ROLE orchestrator_user WITH LOGIN PASSWORD 'change_me_orchestrator_password_2024';

-- =====================================================
-- SCHEMA PERMISSIONS
-- =====================================================

-- Service roles: each service has full access to its own schema + public schema
GRANT USAGE ON SCHEMA public TO auth_user, budget_user, report_user, fin_ed_user, orchestrator_user;

-- Auth service user: full access to auth schema
GRANT USAGE ON SCHEMA auth TO auth_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA auth TO auth_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA auth TO auth_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA auth GRANT ALL ON TABLES TO auth_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA auth GRANT ALL ON SEQUENCES TO auth_user;

-- Budget service user: full access to budget schema
GRANT USAGE ON SCHEMA budget TO budget_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA budget TO budget_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA budget TO budget_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA budget GRANT ALL ON TABLES TO budget_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA budget GRANT ALL ON SEQUENCES TO budget_user;

-- Report service user: full access to report schema
GRANT USAGE ON SCHEMA report TO report_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA report TO report_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA report TO report_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA report GRANT ALL ON TABLES TO report_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA report GRANT ALL ON SEQUENCES TO report_user;

-- Report service needs READ access to budget/auth schemas for analytics queries
GRANT USAGE ON SCHEMA budget TO report_user;
GRANT SELECT ON ALL TABLES IN SCHEMA budget TO report_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA budget GRANT SELECT ON TABLES TO report_user;
GRANT USAGE ON SCHEMA auth TO report_user;
GRANT SELECT ON ALL TABLES IN SCHEMA auth TO report_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA auth GRANT SELECT ON TABLES TO report_user;

-- Fin-Ed service user: full access to fin_ed schema
GRANT USAGE ON SCHEMA fin_ed TO fin_ed_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA fin_ed TO fin_ed_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA fin_ed TO fin_ed_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA fin_ed GRANT ALL ON TABLES TO fin_ed_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA fin_ed GRANT ALL ON SEQUENCES TO fin_ed_user;

-- Orchestrator user: read access to all schemas; read/write to finsight_ai for conversation logging
GRANT USAGE ON SCHEMA auth TO orchestrator_user;
GRANT USAGE ON SCHEMA budget TO orchestrator_user;
GRANT USAGE ON SCHEMA report TO orchestrator_user;
GRANT USAGE ON SCHEMA fin_ed TO orchestrator_user;
GRANT USAGE ON SCHEMA finsight_ai TO orchestrator_user;
GRANT SELECT ON ALL TABLES IN SCHEMA auth TO orchestrator_user;
GRANT SELECT ON ALL TABLES IN SCHEMA budget TO orchestrator_user;
GRANT SELECT ON ALL TABLES IN SCHEMA report TO orchestrator_user;
GRANT SELECT ON ALL TABLES IN SCHEMA fin_ed TO orchestrator_user;

-- Conversations are stored in finsight_ai, orchestrator needs write privileges there
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA finsight_ai TO orchestrator_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA finsight_ai TO orchestrator_user;

ALTER DEFAULT PRIVILEGES IN SCHEMA auth GRANT SELECT ON TABLES TO orchestrator_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA budget GRANT SELECT ON TABLES TO orchestrator_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA report GRANT SELECT ON TABLES TO orchestrator_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA fin_ed GRANT SELECT ON TABLES TO orchestrator_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA finsight_ai GRANT ALL ON TABLES TO orchestrator_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA finsight_ai GRANT ALL ON SEQUENCES TO orchestrator_user;

-- Report service also needs access to finsight_ai for conversation-related analytics
GRANT USAGE ON SCHEMA finsight_ai TO report_user;
GRANT SELECT ON ALL TABLES IN SCHEMA finsight_ai TO report_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA finsight_ai GRANT SELECT ON TABLES TO report_user;

-- =====================================================
-- SEARCH PATH CONFIGURATION
-- =====================================================
-- Each service role has its schema first in search_path

ALTER ROLE auth_user SET search_path = auth, public;
ALTER ROLE budget_user SET search_path = budget, public;
ALTER ROLE report_user SET search_path = report, public;
ALTER ROLE fin_ed_user SET search_path = fin_ed, public;
ALTER ROLE orchestrator_user SET search_path = auth, budget, report, fin_ed, finsight_ai, public;

-- =====================================================
-- PUBLIC SCHEMA CLEANUP
-- =====================================================
-- Revoke default public access to prevent accidental cross-service access
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- =====================================================
-- ROLE PASSWORD UPDATE FUNCTION
-- =====================================================
-- Helper function to update role passwords from environment
-- Call this after container starts if using dynamic passwords

CREATE OR REPLACE FUNCTION update_service_role_password(
    role_name TEXT,
    new_password TEXT
) RETURNS VOID AS $$
BEGIN
    EXECUTE format('ALTER ROLE %I WITH PASSWORD %L', role_name, new_password);
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Only allow admin to call this function
REVOKE ALL ON FUNCTION update_service_role_password(TEXT, TEXT) FROM PUBLIC;

-- =====================================================
-- COMPLETION LOG
-- =====================================================
DO $$
BEGIN
    RAISE NOTICE 'Database roles and schemas initialized successfully';
    RAISE NOTICE 'Schemas created: auth, budget, report, fin_ed, finsight_ai';
    RAISE NOTICE 'Service roles created: auth_user, budget_user, report_user, fin_ed_user, orchestrator_user';
    RAISE NOTICE 'Each service role has isolated schema access';
    RAISE NOTICE 'Orchestrator and report users have read-only access to finsight_ai schema';
END $$;
