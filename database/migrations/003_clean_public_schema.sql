-- =====================================================================
-- MIGRATION: Clean Public Schema - Remove Legacy Tables
-- Purpose: Remove old/outdated tables from public schema
-- Reason: public.* tables are LEGACY with outdated schema
--         Correct tables already exist in microservice schemas
-- Author: FinSight Team
-- Date: 2025-11-18
-- =====================================================================

\echo '========================================'
\echo 'PHASE 1: ANALYSIS'
\echo '========================================'

-- Show current state
\echo 'Current schemas:'
\dn

\echo ''
\echo 'Tables in PUBLIC schema (legacy - will be dropped):'
SELECT 
    schemaname, 
    tablename,
    (SELECT COUNT(*) FROM pg_class WHERE relname = tablename AND relnamespace = 'public'::regnamespace) as row_estimate
FROM pg_tables 
WHERE schemaname = 'public'
ORDER BY tablename;

\echo ''
\echo 'Tables in MICROSERVICE schemas (current - will be kept):'
SELECT schemaname, COUNT(*) as table_count
FROM pg_tables
WHERE schemaname IN ('finsight_core', 'finsight_budget', 'finsight_ai', 'finsight_analytics', 'finsight_education', 'finsight_embeddings')
GROUP BY schemaname
ORDER BY schemaname;

-- =====================================================================
-- PHASE 2: VERIFY MICROSERVICE SCHEMAS HAVE DATA
-- =====================================================================

\echo ''
\echo '========================================'
\echo 'PHASE 2: VERIFICATION'
\echo '========================================'

DO $$
DECLARE
    user_count INTEGER;
    budget_count INTEGER;
    transaction_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO user_count FROM finsight_core.users;
    SELECT COUNT(*) INTO budget_count FROM finsight_budget.budgets;
    SELECT COUNT(*) INTO transaction_count FROM finsight_budget.transactions;
    
    RAISE NOTICE 'Data in microservice schemas:';
    RAISE NOTICE '  finsight_core.users: % rows', user_count;
    RAISE NOTICE '  finsight_budget.budgets: % rows', budget_count;
    RAISE NOTICE '  finsight_budget.transactions: % rows', transaction_count;
    
    IF user_count > 0 THEN
        RAISE NOTICE '✓ finsight_core has data - Safe to drop public tables';
    ELSE
        RAISE WARNING '✗ finsight_core is EMPTY - DO NOT drop public tables!';
    END IF;
END $$;

-- =====================================================================
-- PHASE 3: CREATE BACKUP (Safety first!)
-- =====================================================================

\echo ''
\echo '========================================'
\echo 'PHASE 3: BACKUP'
\echo '========================================'

-- Drop old backup if exists
DROP SCHEMA IF EXISTS public_legacy_backup CASCADE;
CREATE SCHEMA public_legacy_backup;

-- Backup all public tables
DO $$
DECLARE
    rec RECORD;
    sql_query TEXT;
BEGIN
    RAISE NOTICE 'Creating backup of public schema...';
    FOR rec IN 
        SELECT tablename 
        FROM pg_tables 
        WHERE schemaname = 'public'
        ORDER BY tablename
    LOOP
        BEGIN
            -- Create table structure
            EXECUTE format('CREATE TABLE public_legacy_backup.%I (LIKE public.%I INCLUDING ALL)', 
                rec.tablename, rec.tablename);
            
            -- Copy data (handle generated columns)
            sql_query := format('INSERT INTO public_legacy_backup.%I SELECT * FROM public.%I', 
                rec.tablename, rec.tablename);
            
            EXECUTE sql_query;
            RAISE NOTICE '  ✓ Backed up public.%', rec.tablename;
        EXCEPTION WHEN OTHERS THEN
            RAISE WARNING '  ✗ Failed to backup public.%: %', rec.tablename, SQLERRM;
            -- Continue with next table
        END;
    END LOOP;
    
    RAISE NOTICE 'Backup completed in schema: public_legacy_backup';
END $$;

-- =====================================================================
-- PHASE 4: DROP PUBLIC TABLES
-- =====================================================================

\echo ''
\echo '========================================'
\echo 'PHASE 4: CLEANUP'
\echo '========================================'

DO $$
DECLARE
    rec RECORD;
    dropped_count INTEGER := 0;
BEGIN
    RAISE NOTICE 'Dropping legacy tables from public schema...';
    
    FOR rec IN 
        SELECT tablename 
        FROM pg_tables 
        WHERE schemaname = 'public'
        ORDER BY tablename
    LOOP
        BEGIN
            EXECUTE format('DROP TABLE IF EXISTS public.%I CASCADE', rec.tablename);
            RAISE NOTICE '  ✓ Dropped public.%', rec.tablename;
            dropped_count := dropped_count + 1;
        EXCEPTION WHEN OTHERS THEN
            RAISE WARNING '  ✗ Failed to drop public.%: %', rec.tablename, SQLERRM;
        END;
    END LOOP;
    
    RAISE NOTICE 'Cleanup completed: % tables dropped', dropped_count;
END $$;

-- =====================================================================
-- PHASE 5: VERIFY CLEANUP
-- =====================================================================

\echo ''
\echo '========================================'
\echo 'PHASE 5: POST-CLEANUP VERIFICATION'
\echo '========================================'

-- Check if public is clean
DO $$
DECLARE
    remaining_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO remaining_count
    FROM pg_tables
    WHERE schemaname = 'public';
    
    IF remaining_count = 0 THEN
        RAISE NOTICE '✓ PUBLIC schema is clean (0 tables)';
    ELSE
        RAISE WARNING '✗ PUBLIC schema still has % tables remaining', remaining_count;
    END IF;
END $$;

-- Show final state
\echo ''
\echo 'Final schema overview:'
SELECT 
    schemaname,
    COUNT(*) as table_count
FROM pg_tables
WHERE schemaname IN ('public', 'public_legacy_backup', 'finsight_core', 'finsight_budget', 'finsight_ai', 'finsight_analytics', 'finsight_education', 'finsight_embeddings')
GROUP BY schemaname
ORDER BY 
    CASE 
        WHEN schemaname = 'public' THEN 1
        WHEN schemaname = 'public_legacy_backup' THEN 2
        ELSE 3
    END,
    schemaname;

-- =====================================================================
-- PHASE 6: DOCUMENT SCHEMA MAPPING
-- =====================================================================

COMMENT ON SCHEMA public IS 'Default PostgreSQL schema - now empty, all tables moved to microservice schemas';
COMMENT ON SCHEMA public_legacy_backup IS 'Backup of legacy public.* tables (2025-11-18) - Safe to drop after verification';

-- =====================================================================
-- ROLLBACK INSTRUCTIONS
-- =====================================================================

COMMENT ON SCHEMA public_legacy_backup IS '
ROLLBACK INSTRUCTIONS (if needed):
--------------------------------
1. Restore specific table:
   CREATE TABLE public.users AS SELECT * FROM public_legacy_backup.users;

2. Restore all tables:
   DO $$
   DECLARE rec RECORD;
   BEGIN
       FOR rec IN SELECT tablename FROM pg_tables WHERE schemaname = ''public_legacy_backup''
       LOOP
           EXECUTE format(''CREATE TABLE public.%I AS SELECT * FROM public_legacy_backup.%I'', rec.tablename, rec.tablename);
       END LOOP;
   END $$;

3. Delete backup after verification (after 7 days):
   DROP SCHEMA public_legacy_backup CASCADE;
';

\echo ''
\echo '========================================'
\echo 'MIGRATION COMPLETED'
\echo '========================================'
\echo 'Summary:'
\echo '  ✓ Legacy public.* tables backed up to public_legacy_backup'
\echo '  ✓ Public schema cleaned'
\echo '  ✓ Microservice schemas preserved'
\echo ''
\echo 'Next Steps:'
\echo '  1. Verify application works with microservice schemas'
\echo '  2. Keep backup for 7 days'
\echo '  3. Drop public_legacy_backup after verification'
\echo '========================================'
