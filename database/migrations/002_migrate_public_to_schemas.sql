-- =====================================================================
-- MIGRATION: Move tables from PUBLIC schema to Microservice schemas
-- Purpose: Implement proper schema isolation for microservices architecture
-- Author: FinSight Team
-- Date: 2025-11-18
-- =====================================================================

-- =====================================================================
-- PHASE 1: PRE-MIGRATION VERIFICATION
-- =====================================================================

DO $$
BEGIN
    RAISE NOTICE '========================================';
    RAISE NOTICE 'STARTING SCHEMA MIGRATION';
    RAISE NOTICE 'Timestamp: %', NOW();
    RAISE NOTICE '========================================';
END $$;

-- Count records in public schema
DO $$
DECLARE
    rec RECORD;
    row_count INTEGER;
BEGIN
    RAISE NOTICE 'Current PUBLIC schema data counts:';
    FOR rec IN 
        SELECT tablename 
        FROM pg_tables 
        WHERE schemaname = 'public' 
        ORDER BY tablename
    LOOP
        EXECUTE format('SELECT COUNT(*) FROM public.%I', rec.tablename) INTO row_count;
        RAISE NOTICE '  public.% : % rows', rec.tablename, row_count;
    END LOOP;
END $$;

-- =====================================================================
-- PHASE 2: CREATE BACKUP SCHEMA (Safety first!)
-- =====================================================================

DROP SCHEMA IF EXISTS public_backup CASCADE;
CREATE SCHEMA public_backup;

-- Copy all public tables to backup
DO $$
DECLARE
    rec RECORD;
BEGIN
    RAISE NOTICE 'Creating backup in public_backup schema...';
    FOR rec IN 
        SELECT tablename 
        FROM pg_tables 
        WHERE schemaname = 'public'
    LOOP
        EXECUTE format('CREATE TABLE public_backup.%I (LIKE public.%I INCLUDING ALL)', 
            rec.tablename, rec.tablename);
        EXECUTE format('INSERT INTO public_backup.%I SELECT * FROM public.%I', 
            rec.tablename, rec.tablename);
        RAISE NOTICE '  ✓ Backed up public.%', rec.tablename;
    END LOOP;
END $$;

-- =====================================================================
-- PHASE 3: MIGRATE CORE AUTHENTICATION TABLES
-- Schema: finsight_core (Auth Service)
-- =====================================================================

RAISE NOTICE '========================================';
RAISE NOTICE 'MIGRATING: finsight_core (Auth Service)';
RAISE NOTICE '========================================';

-- 3.1: Users table
DO $$
DECLARE
    source_count INTEGER;
    target_count INTEGER;
BEGIN
    -- Get counts
    SELECT COUNT(*) INTO source_count FROM public.users;
    SELECT COUNT(*) INTO target_count FROM finsight_core.users;
    
    RAISE NOTICE 'Users migration: public (%) → finsight_core (% existing)', source_count, target_count;
    
    -- Migrate only NEW users (avoid duplicates)
    INSERT INTO finsight_core.users 
    SELECT * FROM public.users pu
    WHERE NOT EXISTS (
        SELECT 1 FROM finsight_core.users fcu 
        WHERE fcu.id = pu.id OR fcu.email = pu.email
    );
    
    GET DIAGNOSTICS target_count = ROW_COUNT;
    RAISE NOTICE '  ✓ Migrated % new users', target_count;
END $$;

-- 3.2: Security logs
DO $$
DECLARE
    row_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO row_count FROM public.security_logs;
    RAISE NOTICE 'Migrating security_logs: % rows', row_count;
    
    -- Drop existing if empty, create from public
    TRUNCATE finsight_core.security_logs CASCADE;
    
    INSERT INTO finsight_core.security_logs 
    SELECT * FROM public.security_logs
    ON CONFLICT (id) DO NOTHING;
    
    GET DIAGNOSTICS row_count = ROW_COUNT;
    RAISE NOTICE '  ✓ Migrated % security logs', row_count;
END $$;

-- =====================================================================
-- PHASE 4: MIGRATE BUDGET & TRANSACTION TABLES
-- Schema: finsight_budget (Budget Service)
-- =====================================================================

RAISE NOTICE '========================================';
RAISE NOTICE 'MIGRATING: finsight_budget (Budget Service)';
RAISE NOTICE '========================================';

-- 4.1: Accounts
DO $$
DECLARE
    row_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO row_count FROM public.accounts;
    RAISE NOTICE 'Migrating accounts: % rows', row_count;
    
    TRUNCATE finsight_budget.accounts CASCADE;
    
    INSERT INTO finsight_budget.accounts 
    SELECT * FROM public.accounts
    ON CONFLICT (id) DO NOTHING;
    
    GET DIAGNOSTICS row_count = ROW_COUNT;
    RAISE NOTICE '  ✓ Migrated % accounts', row_count;
END $$;

-- 4.2: Budgets
DO $$
DECLARE
    row_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO row_count FROM public.budgets;
    RAISE NOTICE 'Migrating budgets: % rows', row_count;
    
    TRUNCATE finsight_budget.budgets CASCADE;
    
    INSERT INTO finsight_budget.budgets 
    SELECT * FROM public.budgets
    ON CONFLICT (id) DO NOTHING;
    
    GET DIAGNOSTICS row_count = ROW_COUNT;
    RAISE NOTICE '  ✓ Migrated % budgets', row_count;
END $$;

-- 4.3: Transactions
DO $$
DECLARE
    row_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO row_count FROM public.transactions;
    RAISE NOTICE 'Migrating transactions: % rows', row_count;
    
    TRUNCATE finsight_budget.transactions CASCADE;
    
    INSERT INTO finsight_budget.transactions 
    SELECT * FROM public.transactions
    ON CONFLICT (id) DO NOTHING;
    
    GET DIAGNOSTICS row_count = ROW_COUNT;
    RAISE NOTICE '  ✓ Migrated % transactions', row_count;
END $$;

-- 4.4: Category Corrections
DO $$
DECLARE
    row_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO row_count FROM public.category_corrections;
    RAISE NOTICE 'Migrating category_corrections: % rows', row_count;
    
    TRUNCATE finsight_budget.category_corrections CASCADE;
    
    INSERT INTO finsight_budget.category_corrections 
    SELECT * FROM public.category_corrections
    ON CONFLICT (id) DO NOTHING;
    
    GET DIAGNOSTICS row_count = ROW_COUNT;
    RAISE NOTICE '  ✓ Migrated % category corrections', row_count;
END $$;

-- =====================================================================
-- PHASE 5: MIGRATE AI/ML TABLES
-- Schema: finsight_ai (AI/ML Service)
-- =====================================================================

RAISE NOTICE '========================================';
RAISE NOTICE 'MIGRATING: finsight_ai (AI/ML Service)';
RAISE NOTICE '========================================';

-- 5.1: Create tables if not exist in finsight_ai
CREATE TABLE IF NOT EXISTS finsight_ai.ml_models (
    LIKE public.ml_models INCLUDING ALL
);

CREATE TABLE IF NOT EXISTS finsight_ai.predictions (
    LIKE public.predictions INCLUDING ALL
);

CREATE TABLE IF NOT EXISTS finsight_ai.feature_snapshots (
    LIKE public.feature_snapshots INCLUDING ALL
);

-- 5.2: Migrate ML Models
DO $$
DECLARE
    row_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO row_count FROM public.ml_models;
    RAISE NOTICE 'Migrating ml_models: % rows', row_count;
    
    INSERT INTO finsight_ai.ml_models 
    SELECT * FROM public.ml_models
    ON CONFLICT DO NOTHING;
    
    GET DIAGNOSTICS row_count = ROW_COUNT;
    RAISE NOTICE '  ✓ Migrated % ML models', row_count;
END $$;

-- 5.3: Migrate Predictions
DO $$
DECLARE
    row_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO row_count FROM public.predictions;
    RAISE NOTICE 'Migrating predictions: % rows', row_count;
    
    INSERT INTO finsight_ai.predictions 
    SELECT * FROM public.predictions
    ON CONFLICT DO NOTHING;
    
    GET DIAGNOSTICS row_count = ROW_COUNT;
    RAISE NOTICE '  ✓ Migrated % predictions', row_count;
END $$;

-- 5.4: Migrate Feature Snapshots
DO $$
DECLARE
    row_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO row_count FROM public.feature_snapshots;
    RAISE NOTICE 'Migrating feature_snapshots: % rows', row_count;
    
    INSERT INTO finsight_ai.feature_snapshots 
    SELECT * FROM public.feature_snapshots
    ON CONFLICT DO NOTHING;
    
    GET DIAGNOSTICS row_count = ROW_COUNT;
    RAISE NOTICE '  ✓ Migrated % feature snapshots', row_count;
END $$;

-- =====================================================================
-- PHASE 6: MIGRATE ANALYTICS TABLES
-- Schema: finsight_analytics (Analytics Service)
-- =====================================================================

RAISE NOTICE '========================================';
RAISE NOTICE 'MIGRATING: finsight_analytics (Analytics Service)';
RAISE NOTICE '========================================';

-- 6.1: Create tables if not exist
CREATE TABLE IF NOT EXISTS finsight_analytics.anomaly_alerts (
    LIKE public.anomaly_alerts INCLUDING ALL
);

CREATE TABLE IF NOT EXISTS finsight_analytics.query_cache (
    LIKE public.query_cache INCLUDING ALL
);

CREATE TABLE IF NOT EXISTS finsight_analytics.query_logs (
    LIKE public.query_logs INCLUDING ALL
);

CREATE TABLE IF NOT EXISTS finsight_analytics.report_templates (
    LIKE public.report_templates INCLUDING ALL
);

CREATE TABLE IF NOT EXISTS finsight_analytics.reports (
    LIKE public.reports INCLUDING ALL
);

CREATE TABLE IF NOT EXISTS finsight_analytics.system_metrics (
    LIKE public.system_metrics INCLUDING ALL
);

CREATE TABLE IF NOT EXISTS finsight_analytics.user_feedback (
    LIKE public.user_feedback INCLUDING ALL
);

-- 6.2: Migrate tables
DO $$
DECLARE
    rec RECORD;
    row_count INTEGER;
    tables TEXT[] := ARRAY['anomaly_alerts', 'query_cache', 'query_logs', 
                           'report_templates', 'reports', 'system_metrics', 'user_feedback'];
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY tables
    LOOP
        EXECUTE format('SELECT COUNT(*) FROM public.%I', tbl) INTO row_count;
        RAISE NOTICE 'Migrating %: % rows', tbl, row_count;
        
        EXECUTE format('INSERT INTO finsight_analytics.%I SELECT * FROM public.%I ON CONFLICT DO NOTHING', 
                      tbl, tbl);
        
        GET DIAGNOSTICS row_count = ROW_COUNT;
        RAISE NOTICE '  ✓ Migrated % rows to finsight_analytics.%', row_count, tbl;
    END LOOP;
END $$;

-- =====================================================================
-- PHASE 7: MIGRATE EDUCATION TABLES
-- Schema: finsight_education (Education Service)
-- =====================================================================

RAISE NOTICE '========================================';
RAISE NOTICE 'MIGRATING: finsight_education (Education Service)';
RAISE NOTICE '========================================';

CREATE TABLE IF NOT EXISTS finsight_education.educational_content (
    LIKE public.educational_content INCLUDING ALL
);

DO $$
DECLARE
    row_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO row_count FROM public.educational_content;
    RAISE NOTICE 'Migrating educational_content: % rows', row_count;
    
    INSERT INTO finsight_education.educational_content 
    SELECT * FROM public.educational_content
    ON CONFLICT DO NOTHING;
    
    GET DIAGNOSTICS row_count = ROW_COUNT;
    RAISE NOTICE '  ✓ Migrated % educational contents', row_count;
END $$;

-- =====================================================================
-- PHASE 8: VERIFICATION
-- =====================================================================

RAISE NOTICE '========================================';
RAISE NOTICE 'VERIFICATION: Comparing row counts';
RAISE NOTICE '========================================';

DO $$
DECLARE
    rec RECORD;
    public_count INTEGER;
    schema_count INTEGER;
    schema_name TEXT;
    table_mapping JSON := '{
        "users": "finsight_core",
        "security_logs": "finsight_core",
        "accounts": "finsight_budget",
        "budgets": "finsight_budget",
        "transactions": "finsight_budget",
        "category_corrections": "finsight_budget",
        "ml_models": "finsight_ai",
        "predictions": "finsight_ai",
        "feature_snapshots": "finsight_ai",
        "anomaly_alerts": "finsight_analytics",
        "query_cache": "finsight_analytics",
        "query_logs": "finsight_analytics",
        "report_templates": "finsight_analytics",
        "reports": "finsight_analytics",
        "system_metrics": "finsight_analytics",
        "user_feedback": "finsight_analytics",
        "educational_content": "finsight_education"
    }'::json;
BEGIN
    FOR rec IN 
        SELECT tablename 
        FROM pg_tables 
        WHERE schemaname = 'public' 
        ORDER BY tablename
    LOOP
        schema_name := table_mapping->>rec.tablename;
        
        EXECUTE format('SELECT COUNT(*) FROM public.%I', rec.tablename) INTO public_count;
        EXECUTE format('SELECT COUNT(*) FROM %I.%I', schema_name, rec.tablename) INTO schema_count;
        
        IF public_count = schema_count THEN
            RAISE NOTICE '✓ % : public(%) = %.%(%) - MATCH', 
                rec.tablename, public_count, schema_name, rec.tablename, schema_count;
        ELSE
            RAISE WARNING '✗ % : public(%) ≠ %.%(%) - MISMATCH!', 
                rec.tablename, public_count, schema_name, rec.tablename, schema_count;
        END IF;
    END LOOP;
END $$;

-- =====================================================================
-- PHASE 9: DROP PUBLIC TABLES (After manual verification!)
-- =====================================================================

-- UNCOMMENT AFTER VERIFYING DATA INTEGRITY:
/*
DO $$
DECLARE
    rec RECORD;
BEGIN
    RAISE NOTICE '========================================';
    RAISE NOTICE 'DROPPING PUBLIC TABLES';
    RAISE NOTICE '========================================';
    
    FOR rec IN 
        SELECT tablename 
        FROM pg_tables 
        WHERE schemaname = 'public'
    LOOP
        EXECUTE format('DROP TABLE IF EXISTS public.%I CASCADE', rec.tablename);
        RAISE NOTICE '✓ Dropped public.%', rec.tablename;
    END LOOP;
    
    RAISE NOTICE 'All public tables removed. Backup remains in public_backup schema.';
END $$;
*/

-- =====================================================================
-- ROLLBACK SCRIPT (In case of emergency)
-- =====================================================================

COMMENT ON SCHEMA public_backup IS 'ROLLBACK: Run these commands to restore -- DROP SCHEMA finsight_core CASCADE; -- DROP SCHEMA finsight_budget CASCADE; -- DROP SCHEMA finsight_ai CASCADE; -- DROP SCHEMA finsight_analytics CASCADE; -- DROP SCHEMA finsight_education CASCADE; -- ALTER SCHEMA public_backup RENAME TO public;';

RAISE NOTICE '========================================';
RAISE NOTICE 'MIGRATION COMPLETED';
RAISE NOTICE 'Next steps:';
RAISE NOTICE '1. Verify data counts above';
RAISE NOTICE '2. Test application with new schemas';
RAISE NOTICE '3. Uncomment Phase 9 to drop public tables';
RAISE NOTICE '4. Backup available in public_backup schema';
RAISE NOTICE '========================================';
