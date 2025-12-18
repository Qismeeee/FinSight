-- =====================================================
-- FIN-SIGHT UNIFIED DATABASE INITIALIZATION
-- Matches SQLAlchemy models EXACTLY
-- Updated: 2025-12-08
-- =====================================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";  -- For gen_random_uuid()

-- =====================================================
-- CORE: USERS (matches auth/app/models/user.py EXACTLY)
-- =====================================================
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    phone VARCHAR(20),
    avatar_url VARCHAR(500),
    date_of_birth DATE,
    
    -- Financial profile
    monthly_income NUMERIC(12, 2),
    employment_status VARCHAR(50),
    risk_tolerance VARCHAR(20) DEFAULT 'moderate',
    investment_horizon VARCHAR(20) DEFAULT 'medium',
    
    -- AI preferences
    ai_model_preference VARCHAR(50) DEFAULT 'gpt-3.5-turbo',
    notification_preferences JSONB DEFAULT '{"email": true, "push": true, "sms": false}',
    language_preference VARCHAR(10) DEFAULT 'en',
    timezone VARCHAR(50) DEFAULT 'UTC',
    
    -- Subscription
    subscription_tier VARCHAR(50) DEFAULT 'free',
    subscription_expires_at TIMESTAMP WITH TIME ZONE,
    api_quota_remaining INTEGER DEFAULT 1000,
    
    -- System fields
    is_active BOOLEAN DEFAULT TRUE,
    is_verified BOOLEAN DEFAULT FALSE,
    email_verified BOOLEAN DEFAULT FALSE,
    phone_verified BOOLEAN DEFAULT FALSE,
    last_login_at TIMESTAMP WITH TIME ZONE,
    failed_login_attempts INTEGER DEFAULT 0,
    locked_until TIMESTAMP WITH TIME ZONE,
    
    -- Preferences (text for flexibility)
    preferences TEXT,
    
    -- Metadata
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    version INTEGER DEFAULT 1
);

-- =====================================================
-- ACCOUNTS (matches vietnam_models.Account)
-- =====================================================
CREATE TABLE IF NOT EXISTS accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    
    -- Account details
    account_name VARCHAR(200) NOT NULL,
    account_type VARCHAR(20) NOT NULL CHECK (account_type IN ('checking', 'savings', 'credit_card', 'investment', 'loan', 'other')),
    institution_name VARCHAR(200),
    account_number_last4 VARCHAR(4),
    
    -- Balance tracking
    current_balance NUMERIC(12, 2) DEFAULT 0,
    available_balance NUMERIC(12, 2) DEFAULT 0,
    credit_limit NUMERIC(12, 2),
    
    -- Currency
    currency VARCHAR(3) DEFAULT 'VND',
    
    -- External integration
    external_account_id VARCHAR(255),
    plaid_account_id VARCHAR(255),
    last_synced_at TIMESTAMP WITH TIME ZONE,
    
    -- Status
    is_active BOOLEAN DEFAULT TRUE,
    is_hidden BOOLEAN DEFAULT FALSE,
    
    -- Metadata
    extra_data JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    UNIQUE(user_id, account_name)
);

-- =====================================================
-- CATEGORIES (matches category.py Category model)
-- =====================================================
CREATE TABLE IF NOT EXISTS categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    
    -- Required fields
    name VARCHAR(100) NOT NULL,
    category_type VARCHAR(20) NOT NULL DEFAULT 'expense' CHECK (category_type IN ('income', 'expense')),
    
    -- Hierarchy
    parent_category_id UUID REFERENCES categories(id),
    
    -- Visual/metadata (nullable)
    icon VARCHAR(50),
    color VARCHAR(7),
    description TEXT,
    
    -- Flags
    is_system BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    UNIQUE(name, user_id)
);

-- =====================================================
-- MERCHANTS (matches transaction.py FK reference)
-- =====================================================
CREATE TABLE IF NOT EXISTS merchants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    merchant_name VARCHAR(255) NOT NULL UNIQUE,
    normalized_name VARCHAR(255) NOT NULL,
    merchant_type VARCHAR(100),
    default_category_id UUID REFERENCES categories(id),
    metadata JSONB DEFAULT '{}',
    transaction_count INTEGER DEFAULT 1,
    last_seen_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- TRANSACTIONS (matches transaction.py Transaction model)
-- =====================================================
CREATE TABLE IF NOT EXISTS transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id UUID REFERENCES categories(id) ON DELETE SET NULL,
    account_id UUID REFERENCES accounts(id) ON DELETE CASCADE,
    merchant_id UUID REFERENCES merchants(id),
    
    -- Core transaction data
    description TEXT NOT NULL,
    merchant_name VARCHAR(255),
    amount NUMERIC(12, 2) NOT NULL,
    transaction_type VARCHAR(20) NOT NULL DEFAULT 'expense' CHECK (transaction_type IN ('income', 'expense', 'transfer')),
    
    -- Date fields
    posted_at DATE NOT NULL,
    transaction_date DATE,
    
    -- Location and metadata
    location VARCHAR(255),
    notes TEXT,
    tags TEXT[],
    
    -- External integration
    external_transaction_id VARCHAR(255),
    plaid_transaction_id VARCHAR(255),
    
    -- Categorization tracking
    category_source VARCHAR(50) DEFAULT 'manual' CHECK (category_source IN ('manual', 'ml', 'rule', 'merchant')),
    ml_confidence NUMERIC(3, 2),
    
    -- Status flags
    is_recurring BOOLEAN DEFAULT FALSE,
    is_pending BOOLEAN DEFAULT FALSE,
    is_excluded_from_budget BOOLEAN DEFAULT FALSE,
    
    -- Metadata (JSON)
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- BUDGETS (matches budget.py Budget model)
-- =====================================================
CREATE TABLE IF NOT EXISTS budgets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id UUID NOT NULL REFERENCES categories(id),
    
    -- Budget details
    name VARCHAR(200) NOT NULL,
    description TEXT,
    
    -- Time period (matches PeriodType enum: weekly, monthly, yearly)
    period_type VARCHAR(20) NOT NULL CHECK (period_type IN ('weekly', 'monthly', 'yearly')),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    
    -- Amount
    amount NUMERIC(12, 2) NOT NULL,
    
    -- Alert threshold
    alert_threshold NUMERIC(3, 2) NOT NULL DEFAULT 0.8,
    
    -- Status
    status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused', 'completed', 'archived')),
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    CONSTRAINT budgets_date_check CHECK (end_date > start_date),
    CONSTRAINT budgets_amount_check CHECK (amount > 0)
);

-- =====================================================
-- GOALS (matches goal.py Goal model)
-- =====================================================
CREATE TABLE IF NOT EXISTS goals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    
    name VARCHAR(200) NOT NULL,
    target_amount NUMERIC(12, 2) NOT NULL,
    current_amount NUMERIC(12, 2) NOT NULL DEFAULT 0,
    monthly_target NUMERIC(12, 2),
    target_date DATE,
    category VARCHAR(100),
    achieved BOOLEAN NOT NULL DEFAULT FALSE,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- NOTIFICATIONS (matches notification.py)
-- =====================================================
CREATE TABLE IF NOT EXISTS notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    notification_type VARCHAR(50) DEFAULT 'info',
    is_read BOOLEAN DEFAULT FALSE,
    related_entity_type VARCHAR(50),
    related_entity_id UUID,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- RECURRING TRANSACTIONS (matches recurring_transaction.py)
-- =====================================================
CREATE TABLE IF NOT EXISTS recurring_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    account_id UUID REFERENCES accounts(id) ON DELETE CASCADE,
    category_id UUID REFERENCES categories(id),
    amount NUMERIC(12, 2) NOT NULL,
    description TEXT NOT NULL,
    merchant_name VARCHAR(200),
    recurrence_type VARCHAR(20) NOT NULL CHECK (recurrence_type IN ('daily', 'weekly', 'monthly', 'yearly')),
    start_date DATE NOT NULL,
    end_date DATE,
    next_occurrence DATE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- VNPAY TRANSACTIONS (matches vietnam_models.VNPayTransaction)
-- =====================================================
CREATE TABLE IF NOT EXISTS vnpay_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    
    vnpay_transaction_id VARCHAR(100) UNIQUE NOT NULL,
    vnpay_order_id VARCHAR(100),
    transaction_data JSONB,
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'processed', 'error')),
    error_message TEXT,
    
    transaction_date TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    processed_at TIMESTAMP WITH TIME ZONE
);

-- =====================================================
-- RECEIPTS (matches vietnam_models.Receipt)
-- =====================================================
CREATE TABLE IF NOT EXISTS receipts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    
    file_path VARCHAR(500) NOT NULL,
    file_name VARCHAR(200) NOT NULL,
    file_size INTEGER,
    mime_type VARCHAR(50),
    
    merchant_name VARCHAR(200),
    merchant_address VARCHAR(500),
    merchant_tax_code VARCHAR(50),
    receipt_number VARCHAR(100),
    
    total_amount VARCHAR(50),
    tax_amount VARCHAR(50),
    service_charge VARCHAR(50),
    
    receipt_date TIMESTAMP WITH TIME ZONE,
    receipt_type VARCHAR(50),
    
    ocr_status VARCHAR(20) DEFAULT 'pending' CHECK (ocr_status IN ('pending', 'processed', 'failed')),
    ocr_confidence INTEGER CHECK (ocr_confidence >= 0 AND ocr_confidence <= 100),
    extracted_data JSONB,
    
    is_verified BOOLEAN DEFAULT FALSE,
    transaction_id UUID,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- VIETNAM CATEGORIES (matches vietnam_models.VietnamCategory)
-- =====================================================
CREATE TABLE IF NOT EXISTS vietnam_categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    name_vi VARCHAR(100) NOT NULL,
    name_en VARCHAR(100),
    description_vi TEXT,
    description_en TEXT,
    
    parent_id UUID,
    level INTEGER DEFAULT 1,
    
    mcc_codes JSONB,
    vietnam_merchants JSONB,
    
    icon VARCHAR(50),
    color VARCHAR(7),
    
    is_system BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    sort_order INTEGER DEFAULT 0,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- CATEGORY CORRECTIONS (matches category_correction.py)
-- =====================================================
CREATE TABLE IF NOT EXISTS category_corrections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    transaction_id UUID NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
    original_category_id UUID REFERENCES categories(id),
    corrected_category_id UUID NOT NULL REFERENCES categories(id),
    correction_reason VARCHAR(50) CHECK (correction_reason IN ('wrong_prediction', 'merchant_mismatch', 'amount_pattern', 'user_preference', 'other')),
    original_confidence NUMERIC(3, 2),
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(transaction_id)
);

-- =====================================================
-- SECURITY LOGS (matches auth security_log.py)
-- =====================================================
CREATE TABLE IF NOT EXISTS security_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    event_type VARCHAR NOT NULL,
    event_details TEXT,
    ip_address VARCHAR,
    user_agent VARCHAR,
    success VARCHAR NOT NULL DEFAULT 'true',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- USER SESSIONS (matches auth user_session.py)
-- =====================================================
CREATE TABLE IF NOT EXISTS user_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_token VARCHAR UNIQUE NOT NULL,
    refresh_token VARCHAR UNIQUE NOT NULL,
    ip_address INET,
    user_agent VARCHAR,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- =====================================================
-- REPORTS (matches report/app/models/report.py)
-- =====================================================
DO $$ BEGIN
    CREATE TYPE reporttype AS ENUM (
        'spending_analysis', 'goal_progress', 'budget_summary', 
        'investment_review', 'custom'
    );
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

CREATE TABLE IF NOT EXISTS reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    title VARCHAR(200) NOT NULL,
    report_type reporttype NOT NULL DEFAULT 'custom',
    sql_query TEXT NOT NULL,
    data JSONB NOT NULL,
    summary JSONB,
    chart_config JSONB,
    generated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    expires_at TIMESTAMP WITH TIME ZONE,
    row_count INTEGER DEFAULT 0,
    data_start_date TIMESTAMP WITH TIME ZONE,
    data_end_date TIMESTAMP WITH TIME ZONE
);

-- Report template enums
DO $$ BEGIN
    CREATE TYPE templatecategory AS ENUM ('spending', 'budgeting', 'goals', 'investments', 'overview');
EXCEPTION WHEN duplicate_object THEN null;
END $$;

-- Report templates table
CREATE TABLE IF NOT EXISTS report_templates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    category templatecategory NOT NULL,
    sql_template TEXT NOT NULL,
    parameters JSONB NOT NULL,
    chart_config JSONB,
    is_active VARCHAR(10) DEFAULT 'true'
);

-- =====================================================
-- INDEXES
-- =====================================================

-- Users
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_active ON users(is_active) WHERE is_active = TRUE;

-- Accounts
CREATE INDEX IF NOT EXISTS idx_accounts_user_id ON accounts(user_id);
CREATE INDEX IF NOT EXISTS idx_accounts_type ON accounts(account_type);

-- Categories
CREATE INDEX IF NOT EXISTS idx_categories_user_id ON categories(user_id);
CREATE INDEX IF NOT EXISTS idx_categories_type ON categories(category_type);
CREATE INDEX IF NOT EXISTS idx_categories_parent ON categories(parent_category_id);

-- Transactions
CREATE INDEX IF NOT EXISTS idx_transactions_user_id ON transactions(user_id);
CREATE INDEX IF NOT EXISTS idx_transactions_account_id ON transactions(account_id);
CREATE INDEX IF NOT EXISTS idx_transactions_category_id ON transactions(category_id);
CREATE INDEX IF NOT EXISTS idx_transactions_posted_at ON transactions(posted_at DESC);
CREATE INDEX IF NOT EXISTS idx_transactions_type ON transactions(transaction_type);
CREATE INDEX IF NOT EXISTS idx_transactions_user_posted ON transactions(user_id, posted_at DESC);

-- Budgets
CREATE INDEX IF NOT EXISTS idx_budgets_user_id ON budgets(user_id);
CREATE INDEX IF NOT EXISTS idx_budgets_category_id ON budgets(category_id);
CREATE INDEX IF NOT EXISTS idx_budgets_status ON budgets(status) WHERE status = 'active';

-- Goals
CREATE INDEX IF NOT EXISTS idx_goals_user_id ON goals(user_id);
CREATE INDEX IF NOT EXISTS idx_goals_achieved ON goals(achieved) WHERE achieved = FALSE;

-- Merchants
CREATE INDEX IF NOT EXISTS idx_merchants_normalized ON merchants(normalized_name);
CREATE INDEX IF NOT EXISTS idx_merchants_category ON merchants(default_category_id);

-- Notifications
CREATE INDEX IF NOT EXISTS idx_notifications_user_id ON notifications(user_id);
CREATE INDEX IF NOT EXISTS idx_notifications_unread ON notifications(user_id, is_read) WHERE is_read = FALSE;

-- Recurring transactions
CREATE INDEX IF NOT EXISTS idx_recurring_user ON recurring_transactions(user_id);
CREATE INDEX IF NOT EXISTS idx_recurring_next ON recurring_transactions(next_occurrence) WHERE is_active = TRUE;

-- VNPay
CREATE INDEX IF NOT EXISTS idx_vnpay_user ON vnpay_transactions(user_id);
CREATE INDEX IF NOT EXISTS idx_vnpay_txn_id ON vnpay_transactions(vnpay_transaction_id);

-- Receipts
CREATE INDEX IF NOT EXISTS idx_receipts_user ON receipts(user_id);
CREATE INDEX IF NOT EXISTS idx_receipts_status ON receipts(ocr_status);

-- Security logs
CREATE INDEX IF NOT EXISTS idx_security_user ON security_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_security_created ON security_logs(created_at DESC);

-- =====================================================
-- SAMPLE DATA (System Categories)
-- =====================================================
INSERT INTO categories (name, category_type, icon, color, is_system, is_active) VALUES
    ('Ăn uống', 'expense', 'restaurant', '#FF6B6B', true, true),
    ('Đi lại', 'expense', 'car', '#4ECDC4', true, true),
    ('Mua sắm', 'expense', 'shopping_cart', '#FFE66D', true, true),
    ('Giải trí', 'expense', 'movie', '#9B59B6', true, true),
    ('Hóa đơn & Tiện ích', 'expense', 'receipt', '#3498DB', true, true),
    ('Y tế', 'expense', 'medical', '#E74C3C', true, true),
    ('Giáo dục', 'expense', 'school', '#1ABC9C', true, true),
    ('Du lịch', 'expense', 'flight', '#F39C12', true, true),
    ('Lương', 'income', 'payments', '#2ECC71', true, true),
    ('Đầu tư', 'income', 'trending_up', '#9B59B6', true, true),
    ('Thu nhập phụ', 'income', 'work', '#3498DB', true, true)
ON CONFLICT DO NOTHING;

-- =====================================================
-- COMPLETION LOG
-- =====================================================
DO $$
BEGIN
    RAISE NOTICE 'Database initialization completed successfully';
    RAISE NOTICE 'Tables created: users, accounts, categories, merchants, transactions, budgets, goals, notifications, recurring_transactions, vnpay_transactions, receipts, vietnam_categories, category_corrections, security_logs';
END $$;
