-- =====================================================
-- REPORT SERVICE SCHEMA
-- Owner: report-service (port 8004)
-- =====================================================
-- Tables: reports, report_templates, query_cache
-- For analytics, NL2SQL, and report generation
-- =====================================================
-- NOTE: Report service does NOT directly access budget tables.
-- For analytics data, it calls budget service internal APIs.
-- =====================================================

-- =====================================================
-- ENUM TYPES (schema-qualified)
-- =====================================================
DO $$ BEGIN
    CREATE TYPE report.report_type AS ENUM (
        'spending_analysis', 
        'goal_progress', 
        'budget_summary', 
        'investment_review', 
        'custom'
    );
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE report.template_category AS ENUM (
        'spending', 
        'budgeting', 
        'goals', 
        'investments', 
        'overview'
    );
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- =====================================================
-- REPORTS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS report.reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,  -- No FK to auth.users (service boundary)
    
    -- Report metadata
    title VARCHAR(200) NOT NULL,
    report_type report.report_type NOT NULL DEFAULT 'custom',
    
    -- Query that generated this report
    sql_query TEXT NOT NULL,
    
    -- Report data
    data JSONB NOT NULL,
    summary JSONB,
    chart_config JSONB,
    
    -- Metrics
    row_count INTEGER DEFAULT 0,
    data_start_date TIMESTAMP WITH TIME ZONE,
    data_end_date TIMESTAMP WITH TIME ZONE,
    
    -- Data source tracking (which service provided the data)
    source_service VARCHAR(50) DEFAULT 'budget',
    
    -- Timestamps
    generated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    expires_at TIMESTAMP WITH TIME ZONE
);

-- =====================================================
-- REPORT TEMPLATES TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS report.report_templates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Template metadata
    name VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    category report.template_category NOT NULL,
    
    -- Template definition
    sql_template TEXT NOT NULL,
    parameters JSONB NOT NULL,
    chart_config JSONB,
    
    -- Status
    is_active BOOLEAN DEFAULT TRUE,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- QUERY CACHE TABLE
-- =====================================================
-- Caches NL2SQL query results to avoid redundant processing
CREATE TABLE IF NOT EXISTS report.query_cache (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,  -- No FK to auth.users
    
    -- Query information
    query_text TEXT NOT NULL,  -- Original natural language query
    query_hash VARCHAR(64) NOT NULL,  -- SHA256 hash for lookup
    
    -- Generated SQL
    sql_query TEXT NOT NULL,
    
    -- Cached result
    result JSONB NOT NULL,
    row_count INTEGER DEFAULT 0,
    
    -- Source tracking
    source_service VARCHAR(50) NOT NULL DEFAULT 'budget',
    
    -- Cache metadata
    cache_hit_count INTEGER DEFAULT 0,
    last_accessed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    expires_at TIMESTAMP WITH TIME ZONE,
    
    -- Unique constraint for cache lookup
    UNIQUE(user_id, query_hash)
);

-- =====================================================
-- NL2SQL ALLOWED TABLES VIEW
-- =====================================================
-- Defines which tables/columns NL2SQL can query
-- This is a configuration view, not actual data access
CREATE TABLE IF NOT EXISTS report.nl2sql_schema_config (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    table_name VARCHAR(100) NOT NULL,
    column_name VARCHAR(100) NOT NULL,
    column_type VARCHAR(50) NOT NULL,
    is_queryable BOOLEAN DEFAULT TRUE,
    is_sensitive BOOLEAN DEFAULT FALSE,  -- PII columns
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(table_name, column_name)
);

-- Seed NL2SQL schema config for budget tables
-- Report service uses this to validate queries before forwarding to budget service
INSERT INTO report.nl2sql_schema_config (table_name, column_name, column_type, is_queryable, is_sensitive, description) VALUES
    -- Transactions
    ('transactions', 'id', 'UUID', true, false, 'Transaction ID'),
    ('transactions', 'user_id', 'UUID', true, true, 'User ID (auto-filtered)'),
    ('transactions', 'category_id', 'UUID', true, false, 'Category reference'),
    ('transactions', 'account_id', 'UUID', true, false, 'Account reference'),
    ('transactions', 'description', 'TEXT', true, false, 'Transaction description'),
    ('transactions', 'merchant_name', 'VARCHAR', true, false, 'Merchant name'),
    ('transactions', 'amount', 'NUMERIC', true, false, 'Transaction amount'),
    ('transactions', 'transaction_type', 'VARCHAR', true, false, 'income/expense/transfer'),
    ('transactions', 'posted_at', 'DATE', true, false, 'Transaction date'),
    ('transactions', 'tags', 'TEXT[]', true, false, 'Transaction tags'),
    
    -- Categories
    ('categories', 'id', 'UUID', true, false, 'Category ID'),
    ('categories', 'name', 'VARCHAR', true, false, 'Category name'),
    ('categories', 'category_type', 'VARCHAR', true, false, 'income/expense'),
    ('categories', 'icon', 'VARCHAR', true, false, 'Category icon'),
    ('categories', 'color', 'VARCHAR', true, false, 'Category color'),
    
    -- Budgets
    ('budgets', 'id', 'UUID', true, false, 'Budget ID'),
    ('budgets', 'user_id', 'UUID', true, true, 'User ID (auto-filtered)'),
    ('budgets', 'category_id', 'UUID', true, false, 'Category reference'),
    ('budgets', 'name', 'VARCHAR', true, false, 'Budget name'),
    ('budgets', 'amount', 'NUMERIC', true, false, 'Budget amount'),
    ('budgets', 'period_type', 'VARCHAR', true, false, 'weekly/monthly/yearly'),
    ('budgets', 'start_date', 'DATE', true, false, 'Budget start date'),
    ('budgets', 'end_date', 'DATE', true, false, 'Budget end date'),
    ('budgets', 'status', 'VARCHAR', true, false, 'Budget status'),
    
    -- Goals
    ('goals', 'id', 'UUID', true, false, 'Goal ID'),
    ('goals', 'user_id', 'UUID', true, true, 'User ID (auto-filtered)'),
    ('goals', 'name', 'VARCHAR', true, false, 'Goal name'),
    ('goals', 'target_amount', 'NUMERIC', true, false, 'Target amount'),
    ('goals', 'current_amount', 'NUMERIC', true, false, 'Current progress'),
    ('goals', 'target_date', 'DATE', true, false, 'Target date'),
    ('goals', 'achieved', 'BOOLEAN', true, false, 'Achieved status')
ON CONFLICT (table_name, column_name) DO NOTHING;

-- =====================================================
-- INDEXES
-- =====================================================
CREATE INDEX IF NOT EXISTS idx_report_reports_user_id ON report.reports(user_id);
CREATE INDEX IF NOT EXISTS idx_report_reports_type ON report.reports(report_type);
CREATE INDEX IF NOT EXISTS idx_report_reports_generated ON report.reports(generated_at DESC);
CREATE INDEX IF NOT EXISTS idx_report_reports_expires ON report.reports(expires_at) WHERE expires_at IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_report_templates_category ON report.report_templates(category);
CREATE INDEX IF NOT EXISTS idx_report_templates_active ON report.report_templates(is_active) WHERE is_active = TRUE;

CREATE INDEX IF NOT EXISTS idx_report_cache_user ON report.query_cache(user_id);
CREATE INDEX IF NOT EXISTS idx_report_cache_hash ON report.query_cache(query_hash);
CREATE INDEX IF NOT EXISTS idx_report_cache_expires ON report.query_cache(expires_at) WHERE expires_at IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_report_nl2sql_table ON report.nl2sql_schema_config(table_name);
CREATE INDEX IF NOT EXISTS idx_report_nl2sql_queryable ON report.nl2sql_schema_config(is_queryable) WHERE is_queryable = TRUE;

-- =====================================================
-- TRIGGER: Auto-update updated_at
-- =====================================================
CREATE OR REPLACE FUNCTION report.update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_templates_updated_at ON report.report_templates;
CREATE TRIGGER trg_templates_updated_at
    BEFORE UPDATE ON report.report_templates
    FOR EACH ROW EXECUTE FUNCTION report.update_updated_at();

-- =====================================================
-- SEED: Default Report Templates
-- =====================================================
INSERT INTO report.report_templates (name, description, category, sql_template, parameters, chart_config) VALUES
    (
        'Monthly Spending Summary',
        'Overview of spending by category for a given month',
        'spending',
        'SELECT c.name as category, SUM(t.amount) as total FROM transactions t JOIN categories c ON t.category_id = c.id WHERE t.user_id = :user_id AND t.transaction_type = ''expense'' AND t.posted_at >= :start_date AND t.posted_at <= :end_date GROUP BY c.name ORDER BY total DESC',
        '{"start_date": "date", "end_date": "date"}',
        '{"type": "pie", "title": "Spending by Category"}'
    ),
    (
        'Budget vs Actual',
        'Compare budgeted amounts to actual spending',
        'budgeting',
        'SELECT b.name, b.amount as budgeted, COALESCE(SUM(t.amount), 0) as actual FROM budgets b LEFT JOIN transactions t ON t.category_id = b.category_id AND t.user_id = b.user_id AND t.posted_at BETWEEN b.start_date AND b.end_date WHERE b.user_id = :user_id AND b.status = ''active'' GROUP BY b.id, b.name, b.amount',
        '{}',
        '{"type": "bar", "title": "Budget vs Actual"}'
    ),
    (
        'Goal Progress',
        'Track progress towards savings goals',
        'goals',
        'SELECT name, target_amount, current_amount, ROUND(current_amount / target_amount * 100, 1) as progress_percent, target_date FROM goals WHERE user_id = :user_id AND achieved = false ORDER BY target_date',
        '{}',
        '{"type": "progress", "title": "Goal Progress"}'
    ),
    (
        'Income vs Expenses',
        'Monthly comparison of income and expenses',
        'overview',
        'SELECT DATE_TRUNC(''month'', posted_at) as month, transaction_type, SUM(amount) as total FROM transactions WHERE user_id = :user_id AND posted_at >= :start_date GROUP BY month, transaction_type ORDER BY month',
        '{"start_date": "date"}',
        '{"type": "line", "title": "Income vs Expenses"}'
    )
ON CONFLICT DO NOTHING;

-- =====================================================
-- COMMENTS
-- =====================================================
COMMENT ON TABLE report.reports IS 'Generated reports with cached data';
COMMENT ON TABLE report.report_templates IS 'Reusable report templates with SQL queries';
COMMENT ON TABLE report.query_cache IS 'NL2SQL query result cache';
COMMENT ON TABLE report.nl2sql_schema_config IS 'Schema configuration for NL2SQL validation';

-- =====================================================
-- COMPLETION LOG
-- =====================================================
DO $$
BEGIN
    RAISE NOTICE 'Report schema tables created: reports, report_templates, query_cache, nl2sql_schema_config';
END $$;
