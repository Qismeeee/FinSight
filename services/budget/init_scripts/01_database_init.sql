-- Budget Service Database Initialization
-- Create tables and insert sample data

-- Categories table
CREATE TABLE IF NOT EXISTS categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL,
    description TEXT,
    color VARCHAR(7) NOT NULL DEFAULT '#000000',
    icon VARCHAR(50) NOT NULL DEFAULT 'default',
    type VARCHAR(20) NOT NULL DEFAULT 'system' CHECK (type IN ('system', 'custom')),
    parent_id UUID REFERENCES categories(id),
    user_id UUID,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Budgets table
CREATE TABLE IF NOT EXISTS budgets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(200) NOT NULL,
    category_id UUID NOT NULL REFERENCES categories(id),
    user_id UUID NOT NULL,
    amount DECIMAL(12,2) NOT NULL,
    spent DECIMAL(12,2) DEFAULT 0.00,
    remaining DECIMAL(12,2) GENERATED ALWAYS AS (amount - spent) STORED,
    percentage_used DECIMAL(5,4) GENERATED ALWAYS AS (CASE WHEN amount > 0 THEN (spent / amount) ELSE 0 END) STORED,
    period_type VARCHAR(20) NOT NULL CHECK (period_type IN ('daily', 'weekly', 'monthly', 'yearly')),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    alert_threshold DECIMAL(3,2) DEFAULT 0.8,
    status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('active', 'paused', 'completed')),
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Transactions table
CREATE TABLE IF NOT EXISTS transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    category_id UUID REFERENCES categories(id),
    amount DECIMAL(12,2) NOT NULL,
    description TEXT NOT NULL,
    merchant_name VARCHAR(200),
    mcc_code VARCHAR(10),
    posted_at DATE NOT NULL,
    transaction_date DATE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Budget Spending Analytics table
CREATE TABLE IF NOT EXISTS budget_spending (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    budget_id UUID NOT NULL REFERENCES budgets(id),
    transaction_id UUID REFERENCES transactions(id),
    amount DECIMAL(12,2) NOT NULL,
    transaction_date DATE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_categories_user_id ON categories(user_id);
CREATE INDEX IF NOT EXISTS idx_categories_type ON categories(type);
CREATE INDEX IF NOT EXISTS idx_budgets_user_id ON budgets(user_id);
CREATE INDEX IF NOT EXISTS idx_budgets_category_id ON budgets(category_id);
CREATE INDEX IF NOT EXISTS idx_budgets_status ON budgets(status);
CREATE INDEX IF NOT EXISTS idx_transactions_user_id ON transactions(user_id);
CREATE INDEX IF NOT EXISTS idx_transactions_category_id ON transactions(category_id);
CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_budget_spending_budget_id ON budget_spending(budget_id);

-- Insert system categories
INSERT INTO categories (id, name, description, color, icon, type) VALUES 
('550e8400-e29b-41d4-a716-446655440001', 'Food & Dining', 'Restaurants, groceries, and food delivery', '#FF6B6B', 'restaurant', 'system'),
('550e8400-e29b-41d4-a716-446655440002', 'Transportation', 'Gas, public transit, and vehicle expenses', '#4ECDC4', 'car', 'system'),
('550e8400-e29b-41d4-a716-446655440003', 'Shopping', 'Retail purchases and online shopping', '#95E77E', 'shopping-bag', 'system'),
('550e8400-e29b-41d4-a716-446655440004', 'Entertainment', 'Movies, games, and entertainment activities', '#FFE66D', 'gamepad', 'system'),
('550e8400-e29b-41d4-a716-446655440005', 'Bills & Utilities', 'Rent, electricity, internet, and other utilities', '#A8DADC', 'home', 'system'),
('550e8400-e29b-41d4-a716-446655440006', 'Healthcare', 'Medical expenses, pharmacy, and insurance', '#FFB6C1', 'medical', 'system'),
('550e8400-e29b-41d4-a716-446655440007', 'Education', 'Books, courses, and educational materials', '#DDA0DD', 'book', 'system'),
('550e8400-e29b-41d4-a716-446655440008', 'Travel', 'Flights, hotels, and vacation expenses', '#98D8C8', 'plane', 'system'),
('550e8400-e29b-41d4-a716-446655440009', 'Financial', 'Bank fees, investments, and financial services', '#F4A460', 'dollar-sign', 'system'),
('550e8400-e29b-41d4-a716-446655440010', 'Personal Care', 'Toiletries, grooming, and personal items', '#FFDAB9', 'user', 'system')
ON CONFLICT (id) DO NOTHING;

-- Insert sample budgets for demo user (demo@finsight.vn)
INSERT INTO budgets (id, name, category_id, user_id, amount, period_type, start_date, end_date, alert_threshold, description) VALUES
('650e8400-e29b-41d4-a716-446655440001', 'Monthly Food Budget', '550e8400-e29b-41d4-a716-446655440001', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 500.00, 'monthly', '2025-01-01', '2025-12-31', 0.8, 'Monthly budget for food and dining'),
('650e8400-e29b-41d4-a716-446655440002', 'Transportation Budget', '550e8400-e29b-41d4-a716-446655440002', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 200.00, 'monthly', '2025-01-01', '2025-12-31', 0.75, 'Monthly transportation and gas expenses'),
('650e8400-e29b-41d4-a716-446655440003', 'Shopping Budget', '550e8400-e29b-41d4-a716-446655440003', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 300.00, 'monthly', '2025-01-01', '2025-12-31', 0.8, 'Monthly shopping allowance'),
('650e8400-e29b-41d4-a716-446655440004', 'Entertainment Budget', '550e8400-e29b-41d4-a716-446655440004', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 150.00, 'monthly', '2025-01-01', '2025-12-31', 0.7, 'Monthly entertainment and fun activities')
ON CONFLICT (id) DO NOTHING;

-- Insert sample transactions (December 2025) for demo@finsight.vn
INSERT INTO transactions (id, user_id, category_id, amount, description, merchant_name, posted_at, transaction_date) VALUES
('750e8400-e29b-41d4-a716-446655440001', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '550e8400-e29b-41d4-a716-446655440001', 25.50, 'Dinner at Italian Restaurant', 'Roma Italia', '2025-12-05', '2025-12-05'),
('750e8400-e29b-41d4-a716-446655440002', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '550e8400-e29b-41d4-a716-446655440002', 45.00, 'Gas fill-up', 'Shell Gas Station', '2025-12-06', '2025-12-06'),
('750e8400-e29b-41d4-a716-446655440003', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '550e8400-e29b-41d4-a716-446655440003', 89.99, 'New running shoes', 'Nike Store', '2025-12-07', '2025-12-07'),
('750e8400-e29b-41d4-a716-446655440004', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '550e8400-e29b-41d4-a716-446655440001', 12.75, 'Coffee and pastries', 'Starbucks', '2025-12-08', '2025-12-08'),
('750e8400-e29b-41d4-a716-446655440005', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '550e8400-e29b-41d4-a716-446655440005', 150.00, 'Monthly internet bill', 'Comcast', '2025-12-10', '2025-12-10'),
('750e8400-e29b-41d4-a716-446655440006', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '550e8400-e29b-41d4-a716-446655440002', 35.00, 'Uber ride', 'Uber', '2025-12-11', '2025-12-11'),
('750e8400-e29b-41d4-a716-446655440007', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '550e8400-e29b-41d4-a716-446655440004', 45.00, 'Movie tickets and snacks', 'AMC Theater', '2025-12-12', '2025-12-12'),
('750e8400-e29b-41d4-a716-446655440008', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '550e8400-e29b-41d4-a716-446655440001', 8.50, 'Lunch sandwich', 'Subway', '2025-12-13', '2025-12-13')
ON CONFLICT (id) DO NOTHING;

-- Update budget spending
UPDATE budgets 
SET spent = (
    SELECT COALESCE(SUM(t.amount), 0)
    FROM transactions t
    WHERE t.category_id = budgets.category_id 
    AND t.user_id = budgets.user_id
    AND t.transaction_date BETWEEN budgets.start_date AND budgets.end_date
)
WHERE user_id = '550e8400-e29b-41d4-a716-446655440001';