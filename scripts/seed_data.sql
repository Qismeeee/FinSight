-- Seed Sample Data for FinSight
-- Run: docker exec -i finsight-postgres psql -U finsight -d finsight < scripts/seed_data.sql

DO $$
DECLARE
    v_user_id UUID;
    v_cat_food UUID;
    v_cat_transport UUID;
    v_cat_shopping UUID;
    v_cat_entertainment UUID;
    v_cat_bills UUID;
    v_cat_health UUID;
    v_cat_education UUID;
    v_cat_housing UUID;
    v_cat_travel UUID;
    v_cat_salary UUID;
    v_cat_bonus UUID;
    v_cat_investment UUID;
    v_acc_cash UUID;
    v_acc_vcb UUID;
    v_acc_tcb UUID;
    v_acc_momo UUID;
    v_budget_id UUID;
    i INTEGER;
    v_date DATE;
    v_amount DECIMAL(12,2);
    v_merchant TEXT;
BEGIN
    -- Get latest user
    SELECT id INTO v_user_id FROM finsight_core.users ORDER BY created_at DESC LIMIT 1;
    
    IF v_user_id IS NULL THEN
        RAISE EXCEPTION 'No user found. Please register first.';
    END IF;
    
    RAISE NOTICE 'Seeding data for user: %', v_user_id;
    
    -- ============= CATEGORIES =============
    -- Expense categories
    INSERT INTO finsight_budget.categories (user_id, name, category_type, icon, color)
    VALUES (v_user_id, 'Ăn uống', 'expense', '🍜', '#FF6B6B')
    ON CONFLICT (name, user_id) DO UPDATE SET icon = EXCLUDED.icon
    RETURNING id INTO v_cat_food;
    
    INSERT INTO finsight_budget.categories (user_id, name, category_type, icon, color)
    VALUES (v_user_id, 'Di chuyển', 'expense', '🚗', '#4ECDC4')
    ON CONFLICT (name, user_id) DO UPDATE SET icon = EXCLUDED.icon
    RETURNING id INTO v_cat_transport;
    
    INSERT INTO finsight_budget.categories (user_id, name, category_type, icon, color)
    VALUES (v_user_id, 'Mua sắm', 'expense', '🛒', '#45B7D1')
    ON CONFLICT (name, user_id) DO UPDATE SET icon = EXCLUDED.icon
    RETURNING id INTO v_cat_shopping;
    
    INSERT INTO finsight_budget.categories (user_id, name, category_type, icon, color)
    VALUES (v_user_id, 'Giải trí', 'expense', '🎮', '#96CEB4')
    ON CONFLICT (name, user_id) DO UPDATE SET icon = EXCLUDED.icon
    RETURNING id INTO v_cat_entertainment;
    
    INSERT INTO finsight_budget.categories (user_id, name, category_type, icon, color)
    VALUES (v_user_id, 'Hóa đơn & Tiện ích', 'expense', '💡', '#FF8C42')
    ON CONFLICT (name, user_id) DO UPDATE SET icon = EXCLUDED.icon
    RETURNING id INTO v_cat_bills;
    
    INSERT INTO finsight_budget.categories (user_id, name, category_type, icon, color)
    VALUES (v_user_id, 'Sức khỏe', 'expense', '💊', '#FFEAA7')
    ON CONFLICT (name, user_id) DO UPDATE SET icon = EXCLUDED.icon
    RETURNING id INTO v_cat_health;
    
    INSERT INTO finsight_budget.categories (user_id, name, category_type, icon, color)
    VALUES (v_user_id, 'Giáo dục', 'expense', '📚', '#DDA0DD')
    ON CONFLICT (name, user_id) DO UPDATE SET icon = EXCLUDED.icon
    RETURNING id INTO v_cat_education;
    
    INSERT INTO finsight_budget.categories (user_id, name, category_type, icon, color)
    VALUES (v_user_id, 'Nhà ở', 'expense', '🏠', '#98D8C8')
    ON CONFLICT (name, user_id) DO UPDATE SET icon = EXCLUDED.icon
    RETURNING id INTO v_cat_housing;
    
    INSERT INTO finsight_budget.categories (user_id, name, category_type, icon, color)
    VALUES (v_user_id, 'Du lịch', 'expense', '✈️', '#82E0AA')
    ON CONFLICT (name, user_id) DO UPDATE SET icon = EXCLUDED.icon
    RETURNING id INTO v_cat_travel;
    
    -- Income categories
    INSERT INTO finsight_budget.categories (user_id, name, category_type, icon, color)
    VALUES (v_user_id, 'Lương', 'income', '💰', '#27AE60')
    ON CONFLICT (name, user_id) DO UPDATE SET icon = EXCLUDED.icon
    RETURNING id INTO v_cat_salary;
    
    INSERT INTO finsight_budget.categories (user_id, name, category_type, icon, color)
    VALUES (v_user_id, 'Thưởng', 'income', '🎉', '#2ECC71')
    ON CONFLICT (name, user_id) DO UPDATE SET icon = EXCLUDED.icon
    RETURNING id INTO v_cat_bonus;
    
    INSERT INTO finsight_budget.categories (user_id, name, category_type, icon, color)
    VALUES (v_user_id, 'Đầu tư', 'income', '📈', '#1ABC9C')
    ON CONFLICT (name, user_id) DO UPDATE SET icon = EXCLUDED.icon
    RETURNING id INTO v_cat_investment;
    
    RAISE NOTICE 'Categories created';
    
    -- ============= ACCOUNTS =============
    INSERT INTO finsight_budget.accounts (user_id, account_name, account_type, institution_name, current_balance, currency)
    VALUES (v_user_id, 'Ví tiền mặt', 'checking', NULL, 2500000, 'VND')
    ON CONFLICT (user_id, account_name) DO UPDATE SET current_balance = EXCLUDED.current_balance
    RETURNING id INTO v_acc_cash;
    
    INSERT INTO finsight_budget.accounts (user_id, account_name, account_type, institution_name, current_balance, currency)
    VALUES (v_user_id, 'Vietcombank', 'checking', 'VCB', 15000000, 'VND')
    ON CONFLICT (user_id, account_name) DO UPDATE SET current_balance = EXCLUDED.current_balance
    RETURNING id INTO v_acc_vcb;
    
    INSERT INTO finsight_budget.accounts (user_id, account_name, account_type, institution_name, current_balance, currency)
    VALUES (v_user_id, 'Techcombank Tiết kiệm', 'savings', 'TCB', 50000000, 'VND')
    ON CONFLICT (user_id, account_name) DO UPDATE SET current_balance = EXCLUDED.current_balance
    RETURNING id INTO v_acc_tcb;
    
    INSERT INTO finsight_budget.accounts (user_id, account_name, account_type, institution_name, current_balance, currency)
    VALUES (v_user_id, 'MoMo', 'checking', 'MOMO', 1200000, 'VND')
    ON CONFLICT (user_id, account_name) DO UPDATE SET current_balance = EXCLUDED.current_balance
    RETURNING id INTO v_acc_momo;
    
    RAISE NOTICE 'Accounts created';
    
    -- ============= TRANSACTIONS =============
    -- Clear old sample transactions
    DELETE FROM finsight_budget.transactions WHERE user_id = v_user_id;
    
    -- Generate 3 months of transactions
    FOR i IN 0..90 LOOP
        v_date := CURRENT_DATE - (i || ' days')::INTERVAL;
        
        -- Food expenses (2-4 per day)
        FOR j IN 1..2 + floor(random() * 3)::int LOOP
            v_amount := (25 + floor(random() * 125)::int) * 1000;
            v_merchant := (ARRAY['Phở 24', 'Cơm tấm Sài Gòn', 'Highlands Coffee', 'The Coffee House', 
                'Bách Hóa Xanh', 'VinMart', 'Circle K', 'GrabFood', 'Bún bò Huế', 'Cơm văn phòng'])[1 + floor(random() * 10)::int];
            
            INSERT INTO finsight_budget.transactions 
                (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
            VALUES (v_user_id, v_acc_cash, v_cat_food, v_merchant, v_merchant, v_amount, 'expense', v_date, v_date, 'manual');
        END LOOP;
        
        -- Transport (1-2 per day)
        IF random() > 0.3 THEN
            v_amount := (15 + floor(random() * 85)::int) * 1000;
            v_merchant := (ARRAY['Grab', 'Be', 'Xăng Petrolimex', 'Gửi xe máy', 'Taxi Mai Linh'])[1 + floor(random() * 5)::int];
            
            INSERT INTO finsight_budget.transactions 
                (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
            VALUES (v_user_id, v_acc_momo, v_cat_transport, v_merchant, v_merchant, v_amount, 'expense', v_date, v_date, 'manual');
        END IF;
        
        -- Shopping (random, larger amounts)
        IF random() > 0.7 THEN
            v_amount := (100 + floor(random() * 900)::int) * 1000;
            v_merchant := (ARRAY['Shopee', 'Lazada', 'Tiki', 'Thế Giới Di Động', 'Uniqlo', 'Vincom'])[1 + floor(random() * 6)::int];
            
            INSERT INTO finsight_budget.transactions 
                (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
            VALUES (v_user_id, v_acc_vcb, v_cat_shopping, v_merchant, v_merchant, v_amount, 'expense', v_date, v_date, 'manual');
        END IF;
        
        -- Entertainment (weekend)
        IF EXTRACT(DOW FROM v_date) IN (0, 6) AND random() > 0.5 THEN
            v_amount := (50 + floor(random() * 250)::int) * 1000;
            v_merchant := (ARRAY['CGV Cinema', 'Netflix', 'Spotify', 'Karaoke iCool', 'Game Center'])[1 + floor(random() * 5)::int];
            
            INSERT INTO finsight_budget.transactions 
                (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
            VALUES (v_user_id, v_acc_momo, v_cat_entertainment, v_merchant, v_merchant, v_amount, 'expense', v_date, v_date, 'manual');
        END IF;
        
        -- Monthly bills (on specific days)
        IF EXTRACT(DAY FROM v_date) = 10 THEN
            INSERT INTO finsight_budget.transactions 
                (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
            VALUES (v_user_id, v_acc_vcb, v_cat_bills, 'Tiền điện EVN', 'EVN', 850000 + floor(random() * 300000)::int, 'expense', v_date, v_date, 'manual');
            
            INSERT INTO finsight_budget.transactions 
                (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
            VALUES (v_user_id, v_acc_vcb, v_cat_bills, 'Internet VNPT', 'VNPT', 220000, 'expense', v_date, v_date, 'manual');
        END IF;
        
        -- Salary (5th of month)
        IF EXTRACT(DAY FROM v_date) = 5 THEN
            INSERT INTO finsight_budget.transactions 
                (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
            VALUES (v_user_id, v_acc_vcb, v_cat_salary, 'Lương tháng ' || EXTRACT(MONTH FROM v_date)::text, 'Công ty ABC', 18000000, 'income', v_date, v_date, 'manual');
        END IF;
        
        -- Bonus (random on 20th)
        IF EXTRACT(DAY FROM v_date) = 20 AND random() > 0.5 THEN
            v_amount := (2 + floor(random() * 6)::int) * 1000000;
            INSERT INTO finsight_budget.transactions 
                (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
            VALUES (v_user_id, v_acc_vcb, v_cat_bonus, 'Thưởng dự án', 'Công ty ABC', v_amount, 'income', v_date, v_date, 'manual');
        END IF;
    END LOOP;
    
    RAISE NOTICE 'Transactions created';
    
    -- ============= BUDGET =============
    DELETE FROM finsight_budget.budgets WHERE user_id = v_user_id;
    
    INSERT INTO finsight_budget.budgets (user_id, name, description, period_type, start_date, end_date, total_amount)
    VALUES (
        v_user_id,
        'Ngân sách tháng ' || EXTRACT(MONTH FROM CURRENT_DATE)::text || '/' || EXTRACT(YEAR FROM CURRENT_DATE)::text,
        'Ngân sách chi tiêu hàng tháng',
        'monthly',
        DATE_TRUNC('month', CURRENT_DATE)::DATE,
        (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month' - INTERVAL '1 day')::DATE,
        15000000
    )
    RETURNING id INTO v_budget_id;
    
    -- Budget items
    INSERT INTO finsight_budget.budget_items (budget_id, category_id, allocated_amount, spent_amount)
    VALUES 
        (v_budget_id, v_cat_food, 4000000, 0),
        (v_budget_id, v_cat_transport, 2000000, 0),
        (v_budget_id, v_cat_shopping, 3000000, 0),
        (v_budget_id, v_cat_entertainment, 2000000, 0),
        (v_budget_id, v_cat_bills, 2500000, 0),
        (v_budget_id, v_cat_health, 1000000, 0);
    
    RAISE NOTICE 'Budget created';
    
    -- ============= GOALS =============
    DELETE FROM finsight_budget.goals WHERE user_id = v_user_id;
    
    INSERT INTO finsight_budget.goals (user_id, name, target_amount, current_amount, target_date, category, achieved)
    VALUES 
        (v_user_id, 'Mua iPhone 16 Pro', 35000000, 12000000, CURRENT_DATE + INTERVAL '90 days', 'Mua sắm', false),
        (v_user_id, 'Du lịch Đà Lạt', 8000000, 5500000, CURRENT_DATE + INTERVAL '45 days', 'Du lịch', false),
        (v_user_id, 'Quỹ khẩn cấp', 50000000, 28000000, CURRENT_DATE + INTERVAL '365 days', 'Tiết kiệm', false),
        (v_user_id, 'Học IELTS', 25000000, 10000000, CURRENT_DATE + INTERVAL '180 days', 'Giáo dục', false),
        (v_user_id, 'Mua laptop mới', 30000000, 30000000, CURRENT_DATE - INTERVAL '10 days', 'Mua sắm', true);
    
    RAISE NOTICE 'Goals created';
    
    -- Update budget spent amounts
    UPDATE finsight_budget.budget_items bi
    SET spent_amount = (
        SELECT COALESCE(SUM(ABS(t.amount)), 0)
        FROM finsight_budget.transactions t
        JOIN finsight_budget.budgets b ON b.id = bi.budget_id
        WHERE t.user_id = b.user_id
        AND t.category_id = bi.category_id
        AND t.posted_at BETWEEN b.start_date AND b.end_date
        AND t.transaction_type = 'expense'
    )
    WHERE bi.budget_id = v_budget_id;
    
    RAISE NOTICE '✅ Seed data complete!';
    
END $$;

-- Summary
SELECT 'Categories' as type, COUNT(*) as count FROM finsight_budget.categories WHERE user_id = (SELECT id FROM finsight_core.users ORDER BY created_at DESC LIMIT 1)
UNION ALL
SELECT 'Accounts', COUNT(*) FROM finsight_budget.accounts WHERE user_id = (SELECT id FROM finsight_core.users ORDER BY created_at DESC LIMIT 1)
UNION ALL
SELECT 'Transactions', COUNT(*) FROM finsight_budget.transactions WHERE user_id = (SELECT id FROM finsight_core.users ORDER BY created_at DESC LIMIT 1)
UNION ALL
SELECT 'Budgets', COUNT(*) FROM finsight_budget.budgets WHERE user_id = (SELECT id FROM finsight_core.users ORDER BY created_at DESC LIMIT 1)
UNION ALL
SELECT 'Goals', COUNT(*) FROM finsight_budget.goals WHERE user_id = (SELECT id FROM finsight_core.users ORDER BY created_at DESC LIMIT 1);
