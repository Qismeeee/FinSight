-- ================================================================
-- FINSIGHT DEMO DATA SEEDING SCRIPT
-- ================================================================
-- This script seeds realistic demo data for the currently logged-in user
-- Run after user has registered and you have their user_id
-- 
-- USAGE: Replace 'YOUR_USER_ID_HERE' with actual user UUID from finsight_core.users
-- ================================================================

-- Step 1: First, find your user ID by running:
-- SELECT id, email, first_name FROM finsight_core.users ORDER BY created_at DESC LIMIT 5;

-- Step 2: Set the user ID variable (replace with actual UUID)
-- For PostgreSQL, we'll use a DO block

DO $$
DECLARE
    v_user_id UUID;
    v_acc_vcb UUID;
    v_acc_tcb UUID;
    v_acc_mb UUID;
    v_cat_food UUID;
    v_cat_transport UUID;
    v_cat_shopping UUID;
    v_cat_entertainment UUID;
    v_cat_bills UUID;
    v_cat_healthcare UUID;
    v_cat_education UUID;
    v_cat_salary UUID;
    v_cat_freelance UUID;
    v_budget_dec UUID;
    v_budget_jan UUID;
    v_goal_tet UUID;
    v_goal_laptop UUID;
    v_goal_travel UUID;
BEGIN
    -- Get the most recently created user (or specify your user email)
    SELECT id INTO v_user_id 
    FROM finsight_core.users 
    WHERE email NOT IN ('testuser@example.com', 'investor@example.com', 'student@example.com')
    ORDER BY created_at DESC 
    LIMIT 1;
    
    -- If no user found, exit
    IF v_user_id IS NULL THEN
        RAISE NOTICE 'No user found. Please register a user first.';
        RETURN;
    END IF;
    
    RAISE NOTICE 'Seeding data for user: %', v_user_id;
    
    -- ================================================================
    -- CLEANUP: Remove existing demo data for this user
    -- ================================================================
    DELETE FROM finsight_budget.budget_items WHERE budget_id IN (SELECT id FROM finsight_budget.budgets WHERE user_id = v_user_id);
    DELETE FROM finsight_budget.budgets WHERE user_id = v_user_id;
    DELETE FROM finsight_budget.transactions WHERE user_id = v_user_id;
    DELETE FROM finsight_budget.accounts WHERE user_id = v_user_id;
    DELETE FROM finsight_budget.categories WHERE user_id = v_user_id AND is_system = false;
    
    -- ================================================================
    -- GET SYSTEM CATEGORY IDs
    -- ================================================================
    SELECT id INTO v_cat_food FROM finsight_budget.categories WHERE name = 'Food & Dining' AND is_system = true;
    SELECT id INTO v_cat_transport FROM finsight_budget.categories WHERE name = 'Transportation' AND is_system = true;
    SELECT id INTO v_cat_shopping FROM finsight_budget.categories WHERE name = 'Shopping' AND is_system = true;
    SELECT id INTO v_cat_entertainment FROM finsight_budget.categories WHERE name = 'Entertainment' AND is_system = true;
    SELECT id INTO v_cat_bills FROM finsight_budget.categories WHERE name = 'Bills & Utilities' AND is_system = true;
    SELECT id INTO v_cat_healthcare FROM finsight_budget.categories WHERE name = 'Healthcare' AND is_system = true;
    SELECT id INTO v_cat_education FROM finsight_budget.categories WHERE name = 'Education' AND is_system = true;
    SELECT id INTO v_cat_salary FROM finsight_budget.categories WHERE name = 'Salary' AND is_system = true;
    SELECT id INTO v_cat_freelance FROM finsight_budget.categories WHERE name = 'Freelance' AND is_system = true;
    
    -- If system categories don't exist, create them
    IF v_cat_food IS NULL THEN
        INSERT INTO finsight_budget.categories (name, category_type, icon, color, is_system, is_active)
        VALUES 
            ('Food & Dining', 'expense', 'restaurant', '#FF6B6B', true, true),
            ('Transportation', 'expense', 'car', '#4ECDC4', true, true),
            ('Shopping', 'expense', 'shopping_cart', '#FFE66D', true, true),
            ('Entertainment', 'expense', 'movie', '#9B59B6', true, true),
            ('Bills & Utilities', 'expense', 'receipt', '#3498DB', true, true),
            ('Healthcare', 'expense', 'medical', '#E74C3C', true, true),
            ('Education', 'expense', 'school', '#1ABC9C', true, true),
            ('Travel', 'expense', 'flight', '#F39C12', true, true),
            ('Salary', 'income', 'payments', '#2ECC71', true, true),
            ('Investments', 'income', 'trending_up', '#9B59B6', true, true),
            ('Freelance', 'income', 'work', '#3498DB', true, true);
        
        -- Re-fetch after insert
        SELECT id INTO v_cat_food FROM finsight_budget.categories WHERE name = 'Food & Dining' AND is_system = true;
        SELECT id INTO v_cat_transport FROM finsight_budget.categories WHERE name = 'Transportation' AND is_system = true;
        SELECT id INTO v_cat_shopping FROM finsight_budget.categories WHERE name = 'Shopping' AND is_system = true;
        SELECT id INTO v_cat_entertainment FROM finsight_budget.categories WHERE name = 'Entertainment' AND is_system = true;
        SELECT id INTO v_cat_bills FROM finsight_budget.categories WHERE name = 'Bills & Utilities' AND is_system = true;
        SELECT id INTO v_cat_healthcare FROM finsight_budget.categories WHERE name = 'Healthcare' AND is_system = true;
        SELECT id INTO v_cat_education FROM finsight_budget.categories WHERE name = 'Education' AND is_system = true;
        SELECT id INTO v_cat_salary FROM finsight_budget.categories WHERE name = 'Salary' AND is_system = true;
        SELECT id INTO v_cat_freelance FROM finsight_budget.categories WHERE name = 'Freelance' AND is_system = true;
    END IF;
    
    -- ================================================================
    -- ACCOUNTS (Vietnamese Banks)
    -- ================================================================
    INSERT INTO finsight_budget.accounts (id, user_id, account_name, account_type, institution_name, current_balance, available_balance, currency)
    VALUES 
        (gen_random_uuid(), v_user_id, 'Tài khoản chính - Vietcombank', 'checking', 'Vietcombank', 45500000, 45500000, 'VND')
    RETURNING id INTO v_acc_vcb;
    
    INSERT INTO finsight_budget.accounts (id, user_id, account_name, account_type, institution_name, current_balance, available_balance, currency)
    VALUES 
        (gen_random_uuid(), v_user_id, 'Tiết kiệm - Techcombank', 'savings', 'Techcombank', 120000000, 120000000, 'VND')
    RETURNING id INTO v_acc_tcb;
    
    INSERT INTO finsight_budget.accounts (id, user_id, account_name, account_type, institution_name, current_balance, available_balance, currency)
    VALUES 
        (gen_random_uuid(), v_user_id, 'MB Bank - Chi tiêu hàng ngày', 'checking', 'MB Bank', 8500000, 8500000, 'VND')
    RETURNING id INTO v_acc_mb;
    
    RAISE NOTICE 'Created 3 bank accounts';
    
    -- ================================================================
    -- TRANSACTIONS (Realistic Vietnamese spending patterns)
    -- ================================================================
    
    -- === INCOME TRANSACTIONS (Past 3 months) ===
    -- Note: Income transactions use NEGATIVE amounts in this system
    
    -- December 2024 Salary
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES (v_user_id, v_acc_vcb, v_cat_salary, 'Lương tháng 12/2024', 'Công ty ABC Technology', -25000000, 'income', '2024-12-05', '2024-12-05', 'manual');
    
    -- November 2024 Salary
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES (v_user_id, v_acc_vcb, v_cat_salary, 'Lương tháng 11/2024', 'Công ty ABC Technology', -25000000, 'income', '2024-11-05', '2024-11-05', 'manual');
    
    -- October 2024 Salary
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES (v_user_id, v_acc_vcb, v_cat_salary, 'Lương tháng 10/2024', 'Công ty ABC Technology', -25000000, 'income', '2024-10-05', '2024-10-05', 'manual');
    
    -- Freelance income
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES (v_user_id, v_acc_tcb, v_cat_freelance, 'Dự án thiết kế UI/UX', 'Khách hàng freelance', -8000000, 'income', '2024-11-20', '2024-11-20', 'manual');
    
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES (v_user_id, v_acc_tcb, v_cat_freelance, 'Tư vấn IT cho doanh nghiệp', 'StartupXYZ', -5000000, 'income', '2024-12-01', '2024-12-01', 'manual');
    
    -- === EXPENSE TRANSACTIONS (Past 2 months - realistic daily spending) ===
    -- Note: Expense transactions use POSITIVE amounts
    
    -- Food & Dining - December 2024
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES 
        (v_user_id, v_acc_mb, v_cat_food, 'Cơm trưa văn phòng', 'Cơm Tấm Sài Gòn', 55000, 'expense', CURRENT_DATE - INTERVAL '1 day', CURRENT_DATE - INTERVAL '1 day', 'manual'),
        (v_user_id, v_acc_mb, v_cat_food, 'Cà phê sáng', 'Highlands Coffee', 75000, 'expense', CURRENT_DATE - INTERVAL '1 day', CURRENT_DATE - INTERVAL '1 day', 'manual'),
        (v_user_id, v_acc_mb, v_cat_food, 'Bún bò Huế', 'Bún Bò Huế O Xuân', 65000, 'expense', CURRENT_DATE - INTERVAL '2 days', CURRENT_DATE - INTERVAL '2 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_food, 'Grab Food - Pizza', 'Pizza 4Ps', 385000, 'expense', CURRENT_DATE - INTERVAL '3 days', CURRENT_DATE - INTERVAL '3 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_food, 'Phở sáng', 'Phở Thìn', 75000, 'expense', CURRENT_DATE - INTERVAL '4 days', CURRENT_DATE - INTERVAL '4 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_food, 'Bánh mì sáng', 'Bánh Mì Huynh Hoa', 55000, 'expense', CURRENT_DATE - INTERVAL '5 days', CURRENT_DATE - INTERVAL '5 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_food, 'Cơm tấm trưa', 'Cơm Tấm Phúc Lộc', 60000, 'expense', CURRENT_DATE - INTERVAL '6 days', CURRENT_DATE - INTERVAL '6 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_food, 'Trà sữa chiều', 'Phúc Long', 65000, 'expense', CURRENT_DATE - INTERVAL '7 days', CURRENT_DATE - INTERVAL '7 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_food, 'Ăn tối cuối tuần', 'Nhà hàng Cục Gạch', 750000, 'expense', CURRENT_DATE - INTERVAL '8 days', CURRENT_DATE - INTERVAL '8 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_food, 'Siêu thị thực phẩm', 'VinMart', 1250000, 'expense', CURRENT_DATE - INTERVAL '10 days', CURRENT_DATE - INTERVAL '10 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_food, 'Cà phê làm việc', 'The Coffee House', 95000, 'expense', CURRENT_DATE - INTERVAL '12 days', CURRENT_DATE - INTERVAL '12 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_food, 'Ăn sáng công ty', 'Cantina Office', 45000, 'expense', CURRENT_DATE - INTERVAL '14 days', CURRENT_DATE - INTERVAL '14 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_food, 'Bữa tối gia đình', 'Nhà hàng Mặn Mà', 1500000, 'expense', CURRENT_DATE - INTERVAL '15 days', CURRENT_DATE - INTERVAL '15 days', 'manual');
    
    -- Transportation
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES 
        (v_user_id, v_acc_mb, v_cat_transport, 'Grab đi làm', 'Grab', 85000, 'expense', CURRENT_DATE - INTERVAL '1 day', CURRENT_DATE - INTERVAL '1 day', 'manual'),
        (v_user_id, v_acc_mb, v_cat_transport, 'Đổ xăng xe máy', 'Petrolimex', 150000, 'expense', CURRENT_DATE - INTERVAL '3 days', CURRENT_DATE - INTERVAL '3 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_transport, 'Grab về nhà', 'Grab', 95000, 'expense', CURRENT_DATE - INTERVAL '5 days', CURRENT_DATE - INTERVAL '5 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_transport, 'Be - đi meeting', 'Be', 75000, 'expense', CURRENT_DATE - INTERVAL '7 days', CURRENT_DATE - INTERVAL '7 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_transport, 'Gửi xe tháng', 'Chung cư Sunrise', 500000, 'expense', CURRENT_DATE - INTERVAL '25 days', CURRENT_DATE - INTERVAL '25 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_transport, 'Bảo dưỡng xe máy', 'Honda Head', 850000, 'expense', CURRENT_DATE - INTERVAL '20 days', CURRENT_DATE - INTERVAL '20 days', 'manual');
    
    -- Shopping
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES 
        (v_user_id, v_acc_vcb, v_cat_shopping, 'Quần áo mùa đông', 'Uniqlo Vincom', 1850000, 'expense', CURRENT_DATE - INTERVAL '8 days', CURRENT_DATE - INTERVAL '8 days', 'manual'),
        (v_user_id, v_acc_vcb, v_cat_shopping, 'Phụ kiện điện thoại', 'CellphoneS', 450000, 'expense', CURRENT_DATE - INTERVAL '12 days', CURRENT_DATE - INTERVAL '12 days', 'manual'),
        (v_user_id, v_acc_vcb, v_cat_shopping, 'Đồ dùng nhà bếp', 'IKEA', 2350000, 'expense', CURRENT_DATE - INTERVAL '18 days', CURRENT_DATE - INTERVAL '18 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_shopping, 'Sách - Tiki', 'Tiki', 285000, 'expense', CURRENT_DATE - INTERVAL '22 days', CURRENT_DATE - INTERVAL '22 days', 'manual');
    
    -- Entertainment
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES 
        (v_user_id, v_acc_mb, v_cat_entertainment, 'Xem phim CGV', 'CGV Vincom', 220000, 'expense', CURRENT_DATE - INTERVAL '6 days', CURRENT_DATE - INTERVAL '6 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_entertainment, 'Netflix tháng 12', 'Netflix', 260000, 'expense', CURRENT_DATE - INTERVAL '28 days', CURRENT_DATE - INTERVAL '28 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_entertainment, 'Spotify Premium', 'Spotify', 59000, 'expense', CURRENT_DATE - INTERVAL '28 days', CURRENT_DATE - INTERVAL '28 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_entertainment, 'Game Steam', 'Steam', 450000, 'expense', CURRENT_DATE - INTERVAL '15 days', CURRENT_DATE - INTERVAL '15 days', 'manual');
    
    -- Bills & Utilities
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES 
        (v_user_id, v_acc_vcb, v_cat_bills, 'Tiền điện tháng 11', 'EVN HCMC', 850000, 'expense', CURRENT_DATE - INTERVAL '5 days', CURRENT_DATE - INTERVAL '5 days', 'manual'),
        (v_user_id, v_acc_vcb, v_cat_bills, 'Tiền nước tháng 11', 'Sawaco', 180000, 'expense', CURRENT_DATE - INTERVAL '5 days', CURRENT_DATE - INTERVAL '5 days', 'manual'),
        (v_user_id, v_acc_vcb, v_cat_bills, 'Internet FPT tháng 12', 'FPT Telecom', 220000, 'expense', CURRENT_DATE - INTERVAL '2 days', CURRENT_DATE - INTERVAL '2 days', 'manual'),
        (v_user_id, v_acc_vcb, v_cat_bills, 'Điện thoại Viettel', 'Viettel', 150000, 'expense', CURRENT_DATE - INTERVAL '10 days', CURRENT_DATE - INTERVAL '10 days', 'manual'),
        (v_user_id, v_acc_vcb, v_cat_bills, 'Tiền thuê nhà tháng 12', 'Chủ nhà', 8500000, 'expense', CURRENT_DATE - INTERVAL '1 day', CURRENT_DATE - INTERVAL '1 day', 'manual');
    
    -- Healthcare
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES 
        (v_user_id, v_acc_vcb, v_cat_healthcare, 'Khám tổng quát', 'Bệnh viện Đại học Y Dược', 1500000, 'expense', CURRENT_DATE - INTERVAL '20 days', CURRENT_DATE - INTERVAL '20 days', 'manual'),
        (v_user_id, v_acc_mb, v_cat_healthcare, 'Thuốc vitamin', 'Pharmacity', 350000, 'expense', CURRENT_DATE - INTERVAL '15 days', CURRENT_DATE - INTERVAL '15 days', 'manual');
    
    -- Education
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES 
        (v_user_id, v_acc_vcb, v_cat_education, 'Khóa học Udemy - AWS', 'Udemy', 299000, 'expense', CURRENT_DATE - INTERVAL '18 days', CURRENT_DATE - INTERVAL '18 days', 'manual'),
        (v_user_id, v_acc_vcb, v_cat_education, 'Sách chuyên ngành', 'Fahasa', 450000, 'expense', CURRENT_DATE - INTERVAL '22 days', CURRENT_DATE - INTERVAL '22 days', 'manual');
    
    -- November transactions (for trend data)
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES 
        (v_user_id, v_acc_mb, v_cat_food, 'Ăn uống tháng 11', 'Các quán ăn', 4500000, 'expense', '2024-11-15', '2024-11-15', 'manual'),
        (v_user_id, v_acc_mb, v_cat_transport, 'Di chuyển tháng 11', 'Grab/Be', 1200000, 'expense', '2024-11-15', '2024-11-15', 'manual'),
        (v_user_id, v_acc_vcb, v_cat_shopping, 'Mua sắm tháng 11', 'Các cửa hàng', 3500000, 'expense', '2024-11-20', '2024-11-20', 'manual'),
        (v_user_id, v_acc_vcb, v_cat_bills, 'Hóa đơn tháng 11', 'EVN/FPT', 9500000, 'expense', '2024-11-05', '2024-11-05', 'manual');
    
    -- October transactions (for trend data)
    INSERT INTO finsight_budget.transactions (user_id, account_id, category_id, description, merchant_name, amount, transaction_type, posted_at, transaction_date, category_source)
    VALUES 
        (v_user_id, v_acc_mb, v_cat_food, 'Ăn uống tháng 10', 'Các quán ăn', 4200000, 'expense', '2024-10-15', '2024-10-15', 'manual'),
        (v_user_id, v_acc_mb, v_cat_transport, 'Di chuyển tháng 10', 'Grab/Be', 1100000, 'expense', '2024-10-15', '2024-10-15', 'manual'),
        (v_user_id, v_acc_vcb, v_cat_shopping, 'Mua sắm tháng 10', 'Các cửa hàng', 2800000, 'expense', '2024-10-20', '2024-10-20', 'manual'),
        (v_user_id, v_acc_vcb, v_cat_bills, 'Hóa đơn tháng 10', 'EVN/FPT', 9200000, 'expense', '2024-10-05', '2024-10-05', 'manual');
    
    RAISE NOTICE 'Created transactions for 3 months';
    
    -- ================================================================
    -- BUDGETS (Current and next month)
    -- ================================================================
    INSERT INTO finsight_budget.budgets (id, user_id, name, description, period_type, start_date, end_date, total_amount, is_active)
    VALUES (gen_random_uuid(), v_user_id, 'Ngân sách tháng 12/2024', 'Ngân sách chi tiêu tháng 12', 'monthly', '2024-12-01', '2024-12-31', 18000000, true)
    RETURNING id INTO v_budget_dec;
    
    INSERT INTO finsight_budget.budgets (id, user_id, name, description, period_type, start_date, end_date, total_amount, is_active)
    VALUES (gen_random_uuid(), v_user_id, 'Ngân sách Tết 2025', 'Chi tiêu cho dịp Tết Nguyên Đán', 'custom', '2025-01-15', '2025-02-15', 15000000, true)
    RETURNING id INTO v_budget_jan;
    
    -- Budget items for December
    INSERT INTO finsight_budget.budget_items (budget_id, category_id, allocated_amount, spent_amount)
    VALUES 
        (v_budget_dec, v_cat_food, 5000000, 4875000),
        (v_budget_dec, v_cat_transport, 2000000, 1755000),
        (v_budget_dec, v_cat_shopping, 3000000, 4935000),
        (v_budget_dec, v_cat_entertainment, 1500000, 989000),
        (v_budget_dec, v_cat_bills, 10000000, 9900000),
        (v_budget_dec, v_cat_healthcare, 2000000, 1850000);
    
    -- Budget items for Tet
    INSERT INTO finsight_budget.budget_items (budget_id, category_id, allocated_amount, spent_amount)
    VALUES 
        (v_budget_jan, v_cat_food, 5000000, 0),
        (v_budget_jan, v_cat_shopping, 8000000, 0),
        (v_budget_jan, v_cat_entertainment, 2000000, 0);
    
    RAISE NOTICE 'Created budgets with budget items';
    
    -- ================================================================
    -- GOALS (Savings targets)
    -- ================================================================
    -- Clean up existing goals
    DELETE FROM finsight_budget.goals WHERE user_id = v_user_id;
    
    -- Create savings goals
    INSERT INTO finsight_budget.goals (id, user_id, name, target_amount, current_amount, monthly_target, target_date, category, achieved)
    VALUES 
        (gen_random_uuid(), v_user_id, 'Mua MacBook Pro M3', 45000000, 28000000, 4500000, '2025-04-01', 'electronics', false),
        (gen_random_uuid(), v_user_id, 'Du lịch Đà Nẵng hè 2025', 15000000, 8500000, 2000000, '2025-06-15', 'travel', false),
        (gen_random_uuid(), v_user_id, 'Quỹ khẩn cấp 6 tháng', 90000000, 45000000, 5000000, '2025-12-31', 'emergency', false),
        (gen_random_uuid(), v_user_id, 'Học phí khóa AWS', 8000000, 8000000, 0, '2024-11-30', 'education', true),
        (gen_random_uuid(), v_user_id, 'Tiết kiệm Tết 2025', 20000000, 12000000, 4000000, '2025-01-25', 'holiday', false);
    
    RAISE NOTICE 'Created 5 savings goals';
    
    RAISE NOTICE '✅ Demo data seeding completed successfully for user %', v_user_id;
    RAISE NOTICE '   - 3 bank accounts created';
    RAISE NOTICE '   - 40+ transactions created (3 months of data)';
    RAISE NOTICE '   - 2 budgets with budget items created';
    RAISE NOTICE '   - 5 savings goals created';
    RAISE NOTICE '   - Please refresh the frontend to see the data';
    
END $$;

-- ================================================================
-- VERIFY DATA
-- ================================================================
SELECT 'Users' as table_name, COUNT(*) as count FROM finsight_core.users
UNION ALL
SELECT 'Accounts', COUNT(*) FROM finsight_budget.accounts
UNION ALL
SELECT 'Categories', COUNT(*) FROM finsight_budget.categories
UNION ALL
SELECT 'Transactions', COUNT(*) FROM finsight_budget.transactions
UNION ALL
SELECT 'Budgets', COUNT(*) FROM finsight_budget.budgets
UNION ALL
SELECT 'Budget Items', COUNT(*) FROM finsight_budget.budget_items
UNION ALL
SELECT 'Goals', COUNT(*) FROM finsight_budget.goals;
