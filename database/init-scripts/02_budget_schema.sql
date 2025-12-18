-- =====================================================
-- BUDGET SERVICE SCHEMA
-- Owner: budget-service (port 8002)
-- =====================================================
-- Tables: accounts, categories, merchants, transactions,
--         budgets, goals, notifications, recurring_transactions,
--         vnpay_transactions, receipts, vietnam_categories,
--         category_corrections
-- =====================================================
-- NOTE: user_id columns have NO foreign key to auth.users
-- Cross-service data access via internal HTTP APIs only
-- =====================================================

-- =====================================================
-- ACCOUNTS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,  -- No FK to auth.users (service boundary)
    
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
-- CATEGORIES TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID,  -- NULL for system categories
    
    -- Required fields (bilingual support)
    name VARCHAR(100) NOT NULL,
    name_en VARCHAR(100),
    category_type VARCHAR(20) NOT NULL DEFAULT 'expense' CHECK (category_type IN ('income', 'expense')),
    
    -- Hierarchy
    parent_category_id UUID REFERENCES budget.categories(id),
    
    -- Visual/metadata (nullable)
    icon VARCHAR(50),
    color VARCHAR(7),
    description TEXT,
    description_en TEXT,
    
    -- Flags
    is_system BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    UNIQUE(name, user_id)
);

-- =====================================================
-- MERCHANTS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.merchants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    merchant_name VARCHAR(255) NOT NULL UNIQUE,
    normalized_name VARCHAR(255) NOT NULL,
    merchant_type VARCHAR(100),
    default_category_id UUID REFERENCES budget.categories(id),
    metadata JSONB DEFAULT '{}',
    transaction_count INTEGER DEFAULT 1,
    last_seen_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- TRANSACTIONS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,  -- No FK to auth.users
    category_id UUID REFERENCES budget.categories(id) ON DELETE SET NULL,
    account_id UUID REFERENCES budget.accounts(id) ON DELETE CASCADE,
    merchant_id UUID REFERENCES budget.merchants(id),
    
    -- Core transaction data
    description TEXT NOT NULL,
    merchant_name VARCHAR(255),
    amount NUMERIC(12, 2) NOT NULL,
    currency VARCHAR(3) DEFAULT 'VND',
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
-- BUDGETS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.budgets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,  -- No FK to auth.users
    category_id UUID NOT NULL REFERENCES budget.categories(id),
    
    -- Budget details
    name VARCHAR(200) NOT NULL,
    description TEXT,
    
    -- Time period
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
-- GOALS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.goals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,  -- No FK to auth.users
    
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
-- NOTIFICATIONS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,  -- No FK to auth.users
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    notification_type VARCHAR(50) DEFAULT 'info',
    is_read BOOLEAN DEFAULT FALSE,
    related_entity_type VARCHAR(50),
    related_entity_id UUID,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- ALERT RULES TABLE (Smart Alerts configuration)
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.alert_rules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    alert_type VARCHAR(64) NOT NULL,
    scope_type VARCHAR(20) NOT NULL CHECK (scope_type IN ('global', 'category', 'account', 'goal', 'budget')),
    scope_ref UUID,
    params JSONB NOT NULL DEFAULT '{}'::jsonb,
    frequency VARCHAR(20) NOT NULL DEFAULT 'immediate' CHECK (frequency IN ('immediate', 'daily_digest', 'weekly_digest')),
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_budget_alert_rules_user_type ON budget.alert_rules (user_id, alert_type);
CREATE INDEX IF NOT EXISTS idx_budget_alert_rules_scope ON budget.alert_rules (scope_type, scope_ref);

-- =====================================================
-- RECURRING TRANSACTIONS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.recurring_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,  -- No FK to auth.users
    account_id UUID REFERENCES budget.accounts(id) ON DELETE CASCADE,
    category_id UUID REFERENCES budget.categories(id),
    amount NUMERIC(12, 2) NOT NULL,
    description TEXT NOT NULL,
    merchant_name VARCHAR(200),
    recurrence_type VARCHAR(20) NOT NULL CHECK (recurrence_type IN ('daily', 'weekly', 'monthly', 'yearly')),
    transaction_type VARCHAR(20) NOT NULL DEFAULT 'expense' CHECK (transaction_type IN ('income', 'expense')),
    start_date DATE NOT NULL,
    end_date DATE,
    next_occurrence DATE,
    last_generated DATE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- VNPAY TRANSACTIONS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.vnpay_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,  -- No FK to auth.users
    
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
-- RECEIPTS TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.receipts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,  -- No FK to auth.users
    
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
-- VIETNAM CATEGORIES TABLE
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.vietnam_categories (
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
-- CATEGORY CORRECTIONS TABLE (for ML online learning)
-- =====================================================
CREATE TABLE IF NOT EXISTS budget.category_corrections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,  -- No FK to auth.users
    
    -- Transaction data as JSON for retraining (no FK dependency)
    transaction_data TEXT,
    
    -- Category correction info (aligned with ML code)
    predicted_category_id UUID REFERENCES budget.categories(id),
    correct_category_id UUID NOT NULL REFERENCES budget.categories(id),
    
    -- ML metadata
    confidence_score NUMERIC(3, 2),
    
    -- Processing status for batch retraining
    is_processed BOOLEAN DEFAULT FALSE,
    
    -- Optional legacy fields
    transaction_id UUID REFERENCES budget.transactions(id) ON DELETE SET NULL,
    correction_reason VARCHAR(50) CHECK (correction_reason IN ('wrong_prediction', 'merchant_mismatch', 'amount_pattern', 'user_preference', 'other')),
    notes TEXT,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- =====================================================
-- INDEXES
-- =====================================================

-- Accounts
CREATE INDEX IF NOT EXISTS idx_budget_accounts_user_id ON budget.accounts(user_id);
CREATE INDEX IF NOT EXISTS idx_budget_accounts_type ON budget.accounts(account_type);

-- Categories
CREATE INDEX IF NOT EXISTS idx_budget_categories_user_id ON budget.categories(user_id);
CREATE INDEX IF NOT EXISTS idx_budget_categories_type ON budget.categories(category_type);
CREATE INDEX IF NOT EXISTS idx_budget_categories_parent ON budget.categories(parent_category_id);
CREATE INDEX IF NOT EXISTS idx_budget_categories_system ON budget.categories(is_system) WHERE is_system = TRUE;

-- Transactions
CREATE INDEX IF NOT EXISTS idx_budget_transactions_user_id ON budget.transactions(user_id);
CREATE INDEX IF NOT EXISTS idx_budget_transactions_account_id ON budget.transactions(account_id);
CREATE INDEX IF NOT EXISTS idx_budget_transactions_category_id ON budget.transactions(category_id);
CREATE INDEX IF NOT EXISTS idx_budget_transactions_posted_at ON budget.transactions(posted_at DESC);
CREATE INDEX IF NOT EXISTS idx_budget_transactions_type ON budget.transactions(transaction_type);
CREATE INDEX IF NOT EXISTS idx_budget_transactions_user_posted ON budget.transactions(user_id, posted_at DESC);

-- Budgets
CREATE INDEX IF NOT EXISTS idx_budget_budgets_user_id ON budget.budgets(user_id);
CREATE INDEX IF NOT EXISTS idx_budget_budgets_category_id ON budget.budgets(category_id);
CREATE INDEX IF NOT EXISTS idx_budget_budgets_status ON budget.budgets(status) WHERE status = 'active';

-- Goals
CREATE INDEX IF NOT EXISTS idx_budget_goals_user_id ON budget.goals(user_id);
CREATE INDEX IF NOT EXISTS idx_budget_goals_achieved ON budget.goals(achieved) WHERE achieved = FALSE;

-- Merchants
CREATE INDEX IF NOT EXISTS idx_budget_merchants_normalized ON budget.merchants(normalized_name);
CREATE INDEX IF NOT EXISTS idx_budget_merchants_category ON budget.merchants(default_category_id);

-- Notifications
CREATE INDEX IF NOT EXISTS idx_budget_notifications_user_id ON budget.notifications(user_id);
CREATE INDEX IF NOT EXISTS idx_budget_notifications_unread ON budget.notifications(user_id, is_read) WHERE is_read = FALSE;

-- Recurring transactions
CREATE INDEX IF NOT EXISTS idx_budget_recurring_user ON budget.recurring_transactions(user_id);
CREATE INDEX IF NOT EXISTS idx_budget_recurring_next ON budget.recurring_transactions(next_occurrence) WHERE is_active = TRUE;

-- VNPay
CREATE INDEX IF NOT EXISTS idx_budget_vnpay_user ON budget.vnpay_transactions(user_id);
CREATE INDEX IF NOT EXISTS idx_budget_vnpay_txn_id ON budget.vnpay_transactions(vnpay_transaction_id);

-- Receipts
CREATE INDEX IF NOT EXISTS idx_budget_receipts_user ON budget.receipts(user_id);
CREATE INDEX IF NOT EXISTS idx_budget_receipts_status ON budget.receipts(ocr_status);

-- Category corrections
CREATE INDEX IF NOT EXISTS idx_budget_corrections_user ON budget.category_corrections(user_id);
CREATE INDEX IF NOT EXISTS idx_budget_corrections_txn ON budget.category_corrections(transaction_id);

-- =====================================================
-- TRIGGER: Auto-update updated_at
-- =====================================================
CREATE OR REPLACE FUNCTION budget.update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_accounts_updated_at ON budget.accounts;
CREATE TRIGGER trg_accounts_updated_at
    BEFORE UPDATE ON budget.accounts
    FOR EACH ROW EXECUTE FUNCTION budget.update_updated_at();

DROP TRIGGER IF EXISTS trg_categories_updated_at ON budget.categories;
CREATE TRIGGER trg_categories_updated_at
    BEFORE UPDATE ON budget.categories
    FOR EACH ROW EXECUTE FUNCTION budget.update_updated_at();

DROP TRIGGER IF EXISTS trg_transactions_updated_at ON budget.transactions;
CREATE TRIGGER trg_transactions_updated_at
    BEFORE UPDATE ON budget.transactions
    FOR EACH ROW EXECUTE FUNCTION budget.update_updated_at();

DROP TRIGGER IF EXISTS trg_budgets_updated_at ON budget.budgets;
CREATE TRIGGER trg_budgets_updated_at
    BEFORE UPDATE ON budget.budgets
    FOR EACH ROW EXECUTE FUNCTION budget.update_updated_at();

DROP TRIGGER IF EXISTS trg_goals_updated_at ON budget.goals;
CREATE TRIGGER trg_goals_updated_at
    BEFORE UPDATE ON budget.goals
    FOR EACH ROW EXECUTE FUNCTION budget.update_updated_at();

DROP TRIGGER IF EXISTS trg_recurring_updated_at ON budget.recurring_transactions;
CREATE TRIGGER trg_recurring_updated_at
    BEFORE UPDATE ON budget.recurring_transactions
    FOR EACH ROW EXECUTE FUNCTION budget.update_updated_at();

DROP TRIGGER IF EXISTS trg_receipts_updated_at ON budget.receipts;
CREATE TRIGGER trg_receipts_updated_at
    BEFORE UPDATE ON budget.receipts
    FOR EACH ROW EXECUTE FUNCTION budget.update_updated_at();

DROP TRIGGER IF EXISTS trg_vietnam_categories_updated_at ON budget.vietnam_categories;
CREATE TRIGGER trg_vietnam_categories_updated_at
    BEFORE UPDATE ON budget.vietnam_categories
    FOR EACH ROW EXECUTE FUNCTION budget.update_updated_at();

-- =====================================================
-- SEED: System Categories (Vietnamese)
-- =====================================================
INSERT INTO budget.categories (name, name_en, category_type, icon, color, is_system, is_active) VALUES
    ('Ăn uống', 'Food & Dining', 'expense', 'restaurant', '#FF6B6B', true, true),
    ('Đi lại', 'Transportation', 'expense', 'car', '#4ECDC4', true, true),
    ('Mua sắm', 'Shopping', 'expense', 'shopping_cart', '#FFE66D', true, true),
    ('Giải trí', 'Entertainment', 'expense', 'movie', '#9B59B6', true, true),
    ('Hóa đơn & Tiện ích', 'Bills & Utilities', 'expense', 'receipt', '#3498DB', true, true),
    ('Y tế', 'Healthcare', 'expense', 'medical', '#E74C3C', true, true),
    ('Giáo dục', 'Education', 'expense', 'school', '#1ABC9C', true, true),
    ('Du lịch', 'Travel', 'expense', 'flight', '#F39C12', true, true),
    ('Nhà ở', 'Housing', 'expense', 'home', '#8E44AD', true, true),
    ('Bảo hiểm', 'Insurance', 'expense', 'security', '#2C3E50', true, true),
    ('Quà tặng', 'Gifts', 'expense', 'card_giftcard', '#E91E63', true, true),
    ('Khác', 'Other', 'expense', 'more_horiz', '#95A5A6', true, true),
    ('Lương', 'Salary', 'income', 'payments', '#2ECC71', true, true),
    ('Đầu tư', 'Investment', 'income', 'trending_up', '#9B59B6', true, true),
    ('Thu nhập phụ', 'Side Income', 'income', 'work', '#3498DB', true, true),
    ('Thưởng', 'Bonus', 'income', 'emoji_events', '#F1C40F', true, true)
ON CONFLICT DO NOTHING;

-- =====================================================
-- COMMENTS
-- =====================================================
COMMENT ON TABLE budget.accounts IS 'Bank accounts and financial accounts';
COMMENT ON TABLE budget.categories IS 'Transaction categories (system + user-defined)';
COMMENT ON TABLE budget.merchants IS 'Merchant information for categorization';
COMMENT ON TABLE budget.transactions IS 'Financial transactions - income and expenses';
COMMENT ON TABLE budget.budgets IS 'Budget limits per category and period';
COMMENT ON TABLE budget.goals IS 'Savings and financial goals';
COMMENT ON TABLE budget.notifications IS 'User notifications for alerts';
COMMENT ON TABLE budget.alert_rules IS 'User-configurable Smart Alert rules';
COMMENT ON TABLE budget.recurring_transactions IS 'Scheduled recurring transactions';
COMMENT ON TABLE budget.vnpay_transactions IS 'VNPay payment gateway transactions';
COMMENT ON TABLE budget.receipts IS 'Receipt images and OCR data';
COMMENT ON TABLE budget.vietnam_categories IS 'Vietnamese-specific category mappings';
COMMENT ON TABLE budget.category_corrections IS 'ML categorization correction feedback';

-- =====================================================
-- COMPLETION LOG
-- =====================================================
DO $$
BEGIN
    RAISE NOTICE 'Budget schema tables created: accounts, categories, merchants, transactions, budgets, goals, notifications, recurring_transactions, vnpay_transactions, receipts, vietnam_categories, category_corrections';
END $$;
