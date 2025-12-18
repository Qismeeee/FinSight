-- =====================================================
-- FINSIGHT SAMPLE DATA - Bilingual (Vietnamese & English)
-- Dữ liệu mẫu đa dạng, phong phú, chính xác
-- User ID: 'user-demo-001'
-- =====================================================

-- Create schema if not exists
CREATE SCHEMA IF NOT EXISTS finsight_budget;

-- =====================================================
-- 1. CATEGORIES (10 records) - Bilingual
-- =====================================================
INSERT INTO finsight_budget.categories (id, user_id, name, category_type, icon, color, description, is_system, is_active, created_at) VALUES
-- Expense categories
('cat-food-001', 'user-demo-001', 'Ăn uống / Food & Dining', 'expense', '🍜', '#FF6B6B', 'Nhà hàng, quán ăn, cafe / Restaurants, cafes, groceries', true, true, NOW()),
('cat-transport-001', 'user-demo-001', 'Di chuyển / Transportation', 'expense', '🚗', '#4ECDC4', 'Xăng, Grab, taxi, xe buýt / Fuel, ride-sharing, public transit', true, true, NOW()),
('cat-shopping-001', 'user-demo-001', 'Mua sắm / Shopping', 'expense', '🛍️', '#9B59B6', 'Quần áo, điện tử / Clothing, electronics, household items', true, true, NOW()),
('cat-bills-001', 'user-demo-001', 'Hóa đơn / Bills & Utilities', 'expense', '📄', '#3498DB', 'Điện, nước, internet, điện thoại / Electricity, water, internet, phone', true, true, NOW()),
('cat-health-001', 'user-demo-001', 'Sức khỏe / Healthcare', 'expense', '💊', '#E74C3C', 'Khám bệnh, thuốc, gym / Medical, pharmacy, fitness', true, true, NOW()),
('cat-entertainment-001', 'user-demo-001', 'Giải trí / Entertainment', 'expense', '🎬', '#F39C12', 'Phim, game, streaming / Movies, games, subscriptions', true, true, NOW()),
('cat-education-001', 'user-demo-001', 'Học tập / Education', 'expense', '📚', '#1ABC9C', 'Khóa học, sách, chứng chỉ / Courses, books, certifications', true, true, NOW()),
-- Income categories
('cat-salary-001', 'user-demo-001', 'Lương / Salary', 'income', '💰', '#27AE60', 'Thu nhập chính từ công việc / Primary job income', true, true, NOW()),
('cat-bonus-001', 'user-demo-001', 'Thưởng / Bonus', 'income', '🎁', '#2ECC71', 'Thưởng hiệu suất, lễ tết / Performance bonus, holiday bonus', true, true, NOW()),
('cat-investment-001', 'user-demo-001', 'Đầu tư / Investment', 'income', '📈', '#16A085', 'Cổ tức, lãi tiết kiệm / Dividends, interest, capital gains', true, true, NOW())
ON CONFLICT (id) DO UPDATE SET 
  name = EXCLUDED.name,
  description = EXCLUDED.description;

-- =====================================================
-- 2. TRANSACTIONS (15 records) - Realistic Vietnamese + English
-- =====================================================
INSERT INTO finsight_budget.transactions (id, user_id, category_id, description, amount, transaction_type, transaction_date, posted_at, merchant_name, notes, is_verified, currency, created_at) VALUES
-- INCOME
('txn-001', 'user-demo-001', 'cat-salary-001', 'Lương tháng 12/2024 - December Salary', 22000000, 'income', CURRENT_DATE - INTERVAL '25 days', CURRENT_DATE - INTERVAL '25 days', 'FPT Software', 'Net salary after tax / Lương sau thuế', true, 'VND', NOW()),
('txn-002', 'user-demo-001', 'cat-bonus-001', 'Thưởng KPI Q4 - Q4 Performance Bonus', 8000000, 'income', CURRENT_DATE - INTERVAL '20 days', CURRENT_DATE - INTERVAL '20 days', 'FPT Software', 'Exceeded targets 120% / Vượt chỉ tiêu 120%', true, 'VND', NOW()),
('txn-003', 'user-demo-001', 'cat-investment-001', 'Cổ tức VNM - VNM Dividend', 1200000, 'income', CURRENT_DATE - INTERVAL '15 days', CURRENT_DATE - INTERVAL '15 days', 'VCBS Securities', '200 shares x 6,000 VND', true, 'VND', NOW()),

-- EXPENSE - Food & Dining
('txn-004', 'user-demo-001', 'cat-food-001', 'Cơm trưa văn phòng - Office lunch', 55000, 'expense', CURRENT_DATE - INTERVAL '1 day', CURRENT_DATE - INTERVAL '1 day', 'Quán cơm Bà Hai', 'Com tam suon bi cha', true, 'VND', NOW()),
('txn-005', 'user-demo-001', 'cat-food-001', 'Morning coffee - Cafe sáng', 65000, 'expense', CURRENT_DATE - INTERVAL '2 days', CURRENT_DATE - INTERVAL '2 days', 'The Coffee House', 'Bạc xỉu + bánh mì', true, 'VND', NOW()),
('txn-006', 'user-demo-001', 'cat-food-001', 'Dinner with friends - Ăn tối với bạn', 450000, 'expense', CURRENT_DATE - INTERVAL '3 days', CURRENT_DATE - INTERVAL '3 days', 'Lẩu Phan', 'Team dinner 4 người', true, 'VND', NOW()),

-- EXPENSE - Transportation  
('txn-007', 'user-demo-001', 'cat-transport-001', 'GrabCar to work - Grab đi làm', 95000, 'expense', CURRENT_DATE - INTERVAL '1 day', CURRENT_DATE - INTERVAL '1 day', 'Grab', 'Q7 to Q1 rush hour', true, 'VND', NOW()),
('txn-008', 'user-demo-001', 'cat-transport-001', 'Petrol refill - Đổ xăng RON95', 180000, 'expense', CURRENT_DATE - INTERVAL '5 days', CURRENT_DATE - INTERVAL '5 days', 'Petrolimex', '4.5L @ 24,500/L', true, 'VND', NOW()),

-- EXPENSE - Bills
('txn-009', 'user-demo-001', 'cat-bills-001', 'Tiền điện T11 - Nov electricity bill', 920000, 'expense', CURRENT_DATE - INTERVAL '10 days', CURRENT_DATE - INTERVAL '10 days', 'EVN HCMC', '380 kWh usage', true, 'VND', NOW()),
('txn-010', 'user-demo-001', 'cat-bills-001', 'Internet FPT - Monthly internet', 220000, 'expense', CURRENT_DATE - INTERVAL '8 days', CURRENT_DATE - INTERVAL '8 days', 'FPT Telecom', 'Gói 100Mbps', true, 'VND', NOW()),

-- EXPENSE - Shopping
('txn-011', 'user-demo-001', 'cat-shopping-001', 'Mua áo khoác - Winter jacket', 890000, 'expense', CURRENT_DATE - INTERVAL '7 days', CURRENT_DATE - INTERVAL '7 days', 'Uniqlo Vincom', 'Ultra Light Down size M', true, 'VND', NOW()),
('txn-012', 'user-demo-001', 'cat-shopping-001', 'Tai nghe mới - New earbuds', 1500000, 'expense', CURRENT_DATE - INTERVAL '12 days', CURRENT_DATE - INTERVAL '12 days', 'CellphoneS', 'Sony WF-C500', true, 'VND', NOW()),

-- EXPENSE - Entertainment
('txn-013', 'user-demo-001', 'cat-entertainment-001', 'Movie night - Xem phim cuối tuần', 210000, 'expense', CURRENT_DATE - INTERVAL '3 days', CURRENT_DATE - INTERVAL '3 days', 'CGV Crescent Mall', 'Avatar 2 IMAX 3D x 2', true, 'VND', NOW()),
('txn-014', 'user-demo-001', 'cat-entertainment-001', 'Netflix Premium', 260000, 'expense', CURRENT_DATE - INTERVAL '6 days', CURRENT_DATE - INTERVAL '6 days', 'Netflix', 'Monthly subscription', true, 'VND', NOW()),

-- EXPENSE - Healthcare
('txn-015', 'user-demo-001', 'cat-health-001', 'Khám tổng quát - Annual checkup', 1800000, 'expense', CURRENT_DATE - INTERVAL '15 days', CURRENT_DATE - INTERVAL '15 days', 'Bệnh viện FV', 'Full body checkup package', true, 'VND', NOW())
ON CONFLICT (id) DO UPDATE SET 
  description = EXCLUDED.description,
  amount = EXCLUDED.amount,
  notes = EXCLUDED.notes;

-- =====================================================
-- 3. BUDGETS (10 records) - Monthly budgets
-- =====================================================
INSERT INTO finsight_budget.budgets (id, user_id, category_id, name, amount, period_type, start_date, end_date, alert_threshold, status, created_at) VALUES
('bud-001', 'user-demo-001', 'cat-food-001', 'Food & Dining Budget', 5000000, 'monthly', DATE_TRUNC('month', CURRENT_DATE), (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month - 1 day')::date, 0.8, 'active', NOW()),
('bud-002', 'user-demo-001', 'cat-transport-001', 'Transportation Budget', 2000000, 'monthly', DATE_TRUNC('month', CURRENT_DATE), (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month - 1 day')::date, 0.85, 'active', NOW()),
('bud-003', 'user-demo-001', 'cat-shopping-001', 'Shopping Budget', 3000000, 'monthly', DATE_TRUNC('month', CURRENT_DATE), (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month - 1 day')::date, 0.75, 'active', NOW()),
('bud-004', 'user-demo-001', 'cat-bills-001', 'Bills & Utilities Budget', 2500000, 'monthly', DATE_TRUNC('month', CURRENT_DATE), (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month - 1 day')::date, 0.9, 'active', NOW()),
('bud-005', 'user-demo-001', 'cat-health-001', 'Healthcare Budget', 1500000, 'monthly', DATE_TRUNC('month', CURRENT_DATE), (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month - 1 day')::date, 0.8, 'active', NOW()),
('bud-006', 'user-demo-001', 'cat-entertainment-001', 'Entertainment Budget', 1500000, 'monthly', DATE_TRUNC('month', CURRENT_DATE), (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month - 1 day')::date, 0.7, 'active', NOW()),
('bud-007', 'user-demo-001', 'cat-education-001', 'Education Budget', 2000000, 'monthly', DATE_TRUNC('month', CURRENT_DATE), (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month - 1 day')::date, 0.8, 'active', NOW()),
-- Tet 2025 budgets
('bud-008', 'user-demo-001', 'cat-food-001', 'Tết Food Budget', 10000000, 'monthly', '2025-01-01', '2025-01-31', 0.9, 'active', NOW()),
('bud-009', 'user-demo-001', 'cat-shopping-001', 'Tết Shopping / Gifts', 8000000, 'monthly', '2025-01-01', '2025-01-31', 0.85, 'active', NOW()),
('bud-010', 'user-demo-001', 'cat-entertainment-001', 'Tết Entertainment', 5000000, 'monthly', '2025-01-01', '2025-01-31', 0.8, 'active', NOW())
ON CONFLICT (id) DO UPDATE SET 
  name = EXCLUDED.name,
  amount = EXCLUDED.amount;

-- =====================================================
-- 4. GOALS (10 records) - Financial goals bilingual
-- =====================================================
INSERT INTO finsight_budget.goals (id, user_id, name, target_amount, current_amount, monthly_target, target_date, category, achieved, created_at) VALUES
-- Emergency Fund
('goal-001', 'user-demo-001', 'Quỹ khẩn cấp 6 tháng / 6-Month Emergency Fund', 60000000, 42000000, 4000000, '2025-06-30', 'emergency', false, NOW()),
-- Major Purchases
('goal-002', 'user-demo-001', 'Mua MacBook Pro / Buy MacBook Pro M3', 45000000, 28000000, 4500000, '2025-04-01', 'electronics', false, NOW()),
('goal-003', 'user-demo-001', 'Xe máy Honda Vision / Honda Vision 2025', 42000000, 15000000, 5000000, '2025-08-01', 'vehicle', false, NOW()),
-- Travel
('goal-004', 'user-demo-001', 'Du lịch Nhật Bản / Japan Trip 2025', 35000000, 12000000, 5000000, '2025-10-01', 'travel', false, NOW()),
('goal-005', 'user-demo-001', 'Du lịch Đà Nẵng Tết / Tết in Da Nang', 8000000, 6500000, 2000000, '2025-01-20', 'travel', false, NOW()),
-- Investment
('goal-006', 'user-demo-001', 'Vốn đầu tư chứng khoán / Stock Investment Capital', 50000000, 22000000, 6000000, '2025-12-31', 'investment', false, NOW()),
-- Education
('goal-007', 'user-demo-001', 'Khóa học AWS / AWS Certification', 15000000, 8000000, 2500000, '2025-05-01', 'education', false, NOW()),
-- Tết
('goal-008', 'user-demo-001', 'Quỹ Tết Ất Tỵ 2025 / Tet 2025 Fund', 20000000, 16000000, 4000000, '2025-01-25', 'tet', false, NOW()),
-- Completed goals
('goal-009', 'user-demo-001', 'iPhone 15 Pro Max', 34000000, 34000000, 0, '2024-11-15', 'electronics', true, NOW() - INTERVAL '20 days'),
('goal-010', 'user-demo-001', 'IELTS 7.0 Preparation', 12000000, 12000000, 0, '2024-10-01', 'education', true, NOW() - INTERVAL '60 days')
ON CONFLICT (id) DO UPDATE SET 
  name = EXCLUDED.name,
  current_amount = EXCLUDED.current_amount;

-- =====================================================
-- 5. RECURRING TRANSACTIONS (10 records) - Subscriptions & bills
-- =====================================================
INSERT INTO finsight_budget.recurring_transactions (id, user_id, description, amount, transaction_type, category_id, recurrence_type, start_date, end_date, next_occurrence, is_active, created_at) VALUES
-- Monthly bills
('rec-001', 'user-demo-001', 'Tiền nhà tháng / Monthly Rent', 7000000, 'expense', 'cat-bills-001', 'monthly', '2024-01-01', NULL, (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '5 days')::date, true, NOW()),
('rec-002', 'user-demo-001', 'Điện EVN / Electricity Bill', 900000, 'expense', 'cat-bills-001', 'monthly', '2024-01-01', NULL, (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '10 days')::date, true, NOW()),
('rec-003', 'user-demo-001', 'Nước SAWACO / Water Bill', 180000, 'expense', 'cat-bills-001', 'monthly', '2024-01-01', NULL, (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '10 days')::date, true, NOW()),
('rec-004', 'user-demo-001', 'Internet FPT 100Mbps', 220000, 'expense', 'cat-bills-001', 'monthly', '2024-01-01', NULL, (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '15 days')::date, true, NOW()),
-- Subscriptions
('rec-005', 'user-demo-001', 'Spotify Premium Family', 79000, 'expense', 'cat-entertainment-001', 'monthly', '2024-06-01', NULL, (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 day')::date, true, NOW()),
('rec-006', 'user-demo-001', 'Netflix Premium 4K', 260000, 'expense', 'cat-entertainment-001', 'monthly', '2024-03-01', NULL, (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '6 days')::date, true, NOW()),
('rec-007', 'user-demo-001', 'YouTube Premium', 79000, 'expense', 'cat-entertainment-001', 'monthly', '2024-01-01', NULL, (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '12 days')::date, true, NOW()),
-- Income
('rec-008', 'user-demo-001', 'Lương tháng / Monthly Salary', 22000000, 'income', 'cat-salary-001', 'monthly', '2024-01-01', NULL, (DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '25 days')::date, true, NOW()),
-- Weekly
('rec-009', 'user-demo-001', 'Đổ xăng xe máy / Weekly fuel', 180000, 'expense', 'cat-transport-001', 'weekly', '2024-01-01', NULL, (CURRENT_DATE + INTERVAL '3 days')::date, true, NOW()),
-- Yearly
('rec-010', 'user-demo-001', 'Bảo hiểm xe máy / Motorbike Insurance', 450000, 'expense', 'cat-transport-001', 'yearly', '2024-03-15', NULL, '2025-03-15', true, NOW())
ON CONFLICT (id) DO UPDATE SET 
  description = EXCLUDED.description,
  amount = EXCLUDED.amount;

-- =====================================================
-- 6. NOTIFICATIONS (10 records) - System notifications
-- =====================================================
INSERT INTO finsight_budget.notifications (id, user_id, title, message, type, read, created_at) VALUES
('notif-001', 'user-demo-001', 'Welcome to FinSight! 🎉', 'Chào mừng bạn đến với FinSight! Start tracking your finances today. Bắt đầu theo dõi tài chính ngay hôm nay!', 'info', true, NOW() - INTERVAL '30 days'),
('notif-002', 'user-demo-001', 'Budget Alert: Food & Dining ⚠️', 'Ngân sách Ăn uống đã dùng 85% (4,250,000 / 5,000,000 VNĐ). Consider reducing dining out.', 'warning', true, NOW() - INTERVAL '5 days'),
('notif-003', 'user-demo-001', 'Goal Progress: Tết Fund 🧧', 'Quỹ Tết đã đạt 80%! Chỉ còn 4,000,000 VNĐ nữa. You are on track!', 'success', true, NOW() - INTERVAL '3 days'),
('notif-004', 'user-demo-001', 'Recurring: Rent Paid ✅', 'Tiền nhà tháng 12 đã được ghi nhận: 7,000,000 VNĐ. Next due: Jan 5, 2025.', 'info', true, NOW() - INTERVAL '2 days'),
('notif-005', 'user-demo-001', 'Weekly Summary 📊', 'Chi tiêu tuần này: 3,450,000 VNĐ. Down 12% from last week! Keep it up!', 'success', false, NOW() - INTERVAL '1 day'),
('notif-006', 'user-demo-001', 'Bill Reminder: Electricity 💡', 'Tiền điện tháng 12 sắp đến hạn (3 ngày). Estimated: 900,000 VNĐ.', 'warning', false, NOW() - INTERVAL '12 hours'),
('notif-007', 'user-demo-001', 'AI Insight 🤖', 'Spending on Transportation tăng 25% vs last month. Consider carpooling or using Grab less.', 'info', false, NOW() - INTERVAL '6 hours'),
('notif-008', 'user-demo-001', 'Salary Received! 💰', 'Lương tháng 12 đã về: 22,000,000 VNĐ. Auto-allocated to savings goals.', 'success', false, NOW() - INTERVAL '2 hours'),
('notif-009', 'user-demo-001', 'Monthly Report Ready 📈', 'Báo cáo tháng 11 đã sẵn sàng! Click để xem chi tiết savings rate, spending breakdown.', 'info', false, NOW() - INTERVAL '1 hour'),
('notif-010', 'user-demo-001', 'Goal Achieved! 🎊', 'Congratulations! Đã hoàn thành mục tiêu "iPhone 15 Pro Max"! Total saved: 34,000,000 VNĐ.', 'success', true, NOW() - INTERVAL '25 days')
ON CONFLICT (id) DO UPDATE SET 
  title = EXCLUDED.title,
  message = EXCLUDED.message;

-- =====================================================
-- VERIFY DATA COUNTS
-- =====================================================
DO $$
DECLARE
  cat_count INTEGER;
  txn_count INTEGER;
  bud_count INTEGER;
  goal_count INTEGER;
  rec_count INTEGER;
  notif_count INTEGER;
BEGIN
  SELECT COUNT(*) INTO cat_count FROM finsight_budget.categories WHERE user_id = 'user-demo-001';
  SELECT COUNT(*) INTO txn_count FROM finsight_budget.transactions WHERE user_id = 'user-demo-001';
  SELECT COUNT(*) INTO bud_count FROM finsight_budget.budgets WHERE user_id = 'user-demo-001';
  SELECT COUNT(*) INTO goal_count FROM finsight_budget.goals WHERE user_id = 'user-demo-001';
  SELECT COUNT(*) INTO rec_count FROM finsight_budget.recurring_transactions WHERE user_id = 'user-demo-001';
  SELECT COUNT(*) INTO notif_count FROM finsight_budget.notifications WHERE user_id = 'user-demo-001';
  
  RAISE NOTICE '✅ Sample Data Inserted:';
  RAISE NOTICE '   Categories: %', cat_count;
  RAISE NOTICE '   Transactions: %', txn_count;
  RAISE NOTICE '   Budgets: %', bud_count;
  RAISE NOTICE '   Goals: %', goal_count;
  RAISE NOTICE '   Recurring: %', rec_count;
  RAISE NOTICE '   Notifications: %', notif_count;
END $$;

SELECT 'Data seeding completed!' as status;
