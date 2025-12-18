-- =====================================================
-- EXTENDED SEED DATA - 100+ Transactions for Demo User
-- =====================================================
-- Creates comprehensive test data spanning 6 months
-- for realistic dashboard, charts, and analytics testing
-- =====================================================

-- =====================================================
-- MONTHLY INCOME TRANSACTIONS (6 months)
-- =====================================================
INSERT INTO budget.transactions (
    id, user_id, account_id, category_id, description, amount, 
    transaction_type, posted_at, merchant_name, location, tags, category_source
) VALUES 
    -- December 2024
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Lương' AND is_system = true LIMIT 1),
     'Lương tháng 12/2024', 25000000.00, 'income', '2024-12-05'::date, 'Công ty ABC Tech', NULL, ARRAY['salary', 'main'], 'manual'),
    -- November 2024
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Lương' AND is_system = true LIMIT 1),
     'Lương tháng 11/2024', 25000000.00, 'income', '2024-11-05'::date, 'Công ty ABC Tech', NULL, ARRAY['salary', 'main'], 'manual'),
    -- October 2024
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Lương' AND is_system = true LIMIT 1),
     'Lương tháng 10/2024', 25000000.00, 'income', '2024-10-05'::date, 'Công ty ABC Tech', NULL, ARRAY['salary', 'main'], 'manual'),
    -- September 2024
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Lương' AND is_system = true LIMIT 1),
     'Lương tháng 9/2024', 25000000.00, 'income', '2024-09-05'::date, 'Công ty ABC Tech', NULL, ARRAY['salary', 'main'], 'manual'),
    -- August 2024
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Lương' AND is_system = true LIMIT 1),
     'Lương tháng 8/2024', 24000000.00, 'income', '2024-08-05'::date, 'Công ty ABC Tech', NULL, ARRAY['salary', 'main'], 'manual'),
    -- July 2024
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Lương' AND is_system = true LIMIT 1),
     'Lương tháng 7/2024', 24000000.00, 'income', '2024-07-05'::date, 'Công ty ABC Tech', NULL, ARRAY['salary', 'main'], 'manual'),
    -- Freelance income
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Thu nhập phụ' AND is_system = true LIMIT 1),
     'Freelance project - Website company X', 8000000.00, 'income', '2024-12-01'::date, 'Khách hàng X', NULL, ARRAY['freelance', 'web'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Thu nhập phụ' AND is_system = true LIMIT 1),
     'Freelance - Mobile app UI', 5000000.00, 'income', '2024-10-20'::date, 'Startup Y', NULL, ARRAY['freelance', 'design'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Thu nhập phụ' AND is_system = true LIMIT 1),
     'Freelance - Landing page', 3500000.00, 'income', '2024-08-15'::date, 'SME Z', NULL, ARRAY['freelance', 'web'], 'manual')
ON CONFLICT DO NOTHING;

-- =====================================================
-- MONTHLY RENT (6 months)
-- =====================================================
INSERT INTO budget.transactions (
    id, user_id, account_id, category_id, description, amount, 
    transaction_type, posted_at, merchant_name, location, tags, category_source
) VALUES 
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Nhà ở' AND is_system = true LIMIT 1),
     'Tiền thuê nhà tháng 12', 8000000.00, 'expense', '2024-12-01'::date, 'Chủ nhà', 'Quận 7, TP.HCM', ARRAY['rent', 'housing'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Nhà ở' AND is_system = true LIMIT 1),
     'Tiền thuê nhà tháng 11', 8000000.00, 'expense', '2024-11-01'::date, 'Chủ nhà', 'Quận 7, TP.HCM', ARRAY['rent', 'housing'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Nhà ở' AND is_system = true LIMIT 1),
     'Tiền thuê nhà tháng 10', 8000000.00, 'expense', '2024-10-01'::date, 'Chủ nhà', 'Quận 7, TP.HCM', ARRAY['rent', 'housing'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Nhà ở' AND is_system = true LIMIT 1),
     'Tiền thuê nhà tháng 9', 8000000.00, 'expense', '2024-09-01'::date, 'Chủ nhà', 'Quận 7, TP.HCM', ARRAY['rent', 'housing'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Nhà ở' AND is_system = true LIMIT 1),
     'Tiền thuê nhà tháng 8', 7500000.00, 'expense', '2024-08-01'::date, 'Chủ nhà', 'Quận 7, TP.HCM', ARRAY['rent', 'housing'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Nhà ở' AND is_system = true LIMIT 1),
     'Tiền thuê nhà tháng 7', 7500000.00, 'expense', '2024-07-01'::date, 'Chủ nhà', 'Quận 7, TP.HCM', ARRAY['rent', 'housing'], 'manual')
ON CONFLICT DO NOTHING;

-- =====================================================
-- UTILITIES (Electricity, Water, Internet) - 6 months
-- =====================================================
INSERT INTO budget.transactions (
    id, user_id, account_id, category_id, description, amount, 
    transaction_type, posted_at, merchant_name, location, tags, category_source
) VALUES 
    -- December
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Tiền điện tháng 12', 1150000.00, 'expense', '2024-12-08'::date, 'EVN HCMC', 'Quận 7', ARRAY['utilities', 'electricity'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Tiền nước tháng 12', 185000.00, 'expense', '2024-12-10'::date, 'Sawaco', 'Quận 7', ARRAY['utilities', 'water'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Internet FPT tháng 12', 300000.00, 'expense', '2024-12-05'::date, 'FPT Telecom', 'Quận 7', ARRAY['utilities', 'internet'], 'rule'),
    -- November
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Tiền điện tháng 11', 980000.00, 'expense', '2024-11-08'::date, 'EVN HCMC', 'Quận 7', ARRAY['utilities', 'electricity'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Tiền nước tháng 11', 165000.00, 'expense', '2024-11-10'::date, 'Sawaco', 'Quận 7', ARRAY['utilities', 'water'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Internet FPT tháng 11', 300000.00, 'expense', '2024-11-05'::date, 'FPT Telecom', 'Quận 7', ARRAY['utilities', 'internet'], 'rule'),
    -- October
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Tiền điện tháng 10', 1080000.00, 'expense', '2024-10-08'::date, 'EVN HCMC', 'Quận 7', ARRAY['utilities', 'electricity'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Tiền nước tháng 10', 195000.00, 'expense', '2024-10-10'::date, 'Sawaco', 'Quận 7', ARRAY['utilities', 'water'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Internet FPT tháng 10', 300000.00, 'expense', '2024-10-05'::date, 'FPT Telecom', 'Quận 7', ARRAY['utilities', 'internet'], 'rule'),
    -- September
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Tiền điện tháng 9', 1250000.00, 'expense', '2024-09-08'::date, 'EVN HCMC', 'Quận 7', ARRAY['utilities', 'electricity'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Tiền nước tháng 9', 210000.00, 'expense', '2024-09-10'::date, 'Sawaco', 'Quận 7', ARRAY['utilities', 'water'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Internet FPT tháng 9', 300000.00, 'expense', '2024-09-05'::date, 'FPT Telecom', 'Quận 7', ARRAY['utilities', 'internet'], 'rule'),
    -- August
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Tiền điện tháng 8', 1320000.00, 'expense', '2024-08-08'::date, 'EVN HCMC', 'Quận 7', ARRAY['utilities', 'electricity'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Tiền nước tháng 8', 225000.00, 'expense', '2024-08-10'::date, 'Sawaco', 'Quận 7', ARRAY['utilities', 'water'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Internet FPT tháng 8', 300000.00, 'expense', '2024-08-05'::date, 'FPT Telecom', 'Quận 7', ARRAY['utilities', 'internet'], 'rule'),
    -- July
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Tiền điện tháng 7', 1180000.00, 'expense', '2024-07-08'::date, 'EVN HCMC', 'Quận 7', ARRAY['utilities', 'electricity'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Tiền nước tháng 7', 175000.00, 'expense', '2024-07-10'::date, 'Sawaco', 'Quận 7', ARRAY['utilities', 'water'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Internet FPT tháng 7', 300000.00, 'expense', '2024-07-05'::date, 'FPT Telecom', 'Quận 7', ARRAY['utilities', 'internet'], 'rule')
ON CONFLICT DO NOTHING;

-- =====================================================
-- FOOD & GROCERIES - Multiple per month
-- =====================================================
INSERT INTO budget.transactions (
    id, user_id, account_id, category_id, description, amount, 
    transaction_type, posted_at, merchant_name, location, tags, category_source
) VALUES 
    -- December 2024
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 1', 850000.00, 'expense', '2024-12-02'::date, 'Co.opmart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Ăn trưa công ty', 65000.00, 'expense', '2024-12-03'::date, 'Quán cơm', 'Quận 1', ARRAY['lunch', 'work'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Coffee Highlands', 55000.00, 'expense', '2024-12-04'::date, 'Highlands Coffee', 'Bitexco', ARRAY['coffee', 'work'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Ăn tối với bạn', 380000.00, 'expense', '2024-12-06'::date, 'Nhà hàng BBQ', 'Quận 7', ARRAY['dinner', 'friends'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 2', 920000.00, 'expense', '2024-12-09'::date, 'Big C', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Coffee Starbucks', 85000.00, 'expense', '2024-12-11'::date, 'Starbucks', 'Landmark 81', ARRAY['coffee'], 'merchant'),
    -- November 2024
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 1', 780000.00, 'expense', '2024-11-03'::date, 'Co.opmart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Ăn trưa văn phòng', 55000.00, 'expense', '2024-11-05'::date, 'Quán phở', 'Quận 1', ARRAY['lunch', 'work'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 2', 890000.00, 'expense', '2024-11-10'::date, 'Lotte Mart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Coffee The Coffee House', 49000.00, 'expense', '2024-11-12'::date, 'The Coffee House', 'Quận 1', ARRAY['coffee'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Ăn sinh nhật bạn', 450000.00, 'expense', '2024-11-15'::date, 'Pizza 4Ps', 'Thảo Điền', ARRAY['dinner', 'birthday'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 3', 750000.00, 'expense', '2024-11-17'::date, 'Co.opmart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 4', 680000.00, 'expense', '2024-11-24'::date, 'Vinmart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    -- October 2024
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 1', 820000.00, 'expense', '2024-10-05'::date, 'Big C', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Ăn tối gia đình', 650000.00, 'expense', '2024-10-08'::date, 'Nhà hàng Việt', 'Quận 7', ARRAY['dinner', 'family'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 2', 910000.00, 'expense', '2024-10-12'::date, 'Co.opmart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Coffee Phúc Long', 45000.00, 'expense', '2024-10-14'::date, 'Phúc Long', 'Quận 1', ARRAY['coffee'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 3', 760000.00, 'expense', '2024-10-19'::date, 'Lotte Mart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 4', 840000.00, 'expense', '2024-10-26'::date, 'Vinmart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    -- September 2024
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 1', 790000.00, 'expense', '2024-09-02'::date, 'Co.opmart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Ăn Trung thu công ty', 250000.00, 'expense', '2024-09-15'::date, 'Công ty ABC', 'Quận 1', ARRAY['party', 'work'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 3', 880000.00, 'expense', '2024-09-21'::date, 'Big C', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    -- August 2024
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 1', 720000.00, 'expense', '2024-08-03'::date, 'Co.opmart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 2', 850000.00, 'expense', '2024-08-10'::date, 'Lotte Mart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 3', 790000.00, 'expense', '2024-08-17'::date, 'Vinmart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 4', 680000.00, 'expense', '2024-08-24'::date, 'Co.opmart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    -- July 2024
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 1', 810000.00, 'expense', '2024-07-06'::date, 'Big C', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 2', 760000.00, 'expense', '2024-07-13'::date, 'Co.opmart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 3', 890000.00, 'expense', '2024-07-20'::date, 'Lotte Mart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
     'Groceries tuần 4', 720000.00, 'expense', '2024-07-27'::date, 'Vinmart', 'Quận 7', ARRAY['groceries', 'food'], 'merchant')
ON CONFLICT DO NOTHING;

-- =====================================================
-- TRANSPORTATION
-- =====================================================
INSERT INTO budget.transactions (
    id, user_id, account_id, category_id, description, amount, 
    transaction_type, posted_at, merchant_name, location, tags, category_source
) VALUES 
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
     'Đổ xăng xe máy', 150000.00, 'expense', '2024-12-02'::date, 'Petrolimex', 'Quận 7', ARRAY['gas', 'transport'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
     'Grab đi làm', 85000.00, 'expense', '2024-12-05'::date, 'Grab', 'Quận 1', ARRAY['taxi', 'work'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
     'Gửi xe tháng', 200000.00, 'expense', '2024-12-01'::date, 'Bãi xe', 'Quận 7', ARRAY['parking', 'monthly'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
     'Đổ xăng xe máy', 180000.00, 'expense', '2024-11-05'::date, 'Shell', 'Quận 7', ARRAY['gas', 'transport'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
     'Gửi xe tháng 11', 200000.00, 'expense', '2024-11-01'::date, 'Bãi xe', 'Quận 7', ARRAY['parking', 'monthly'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
     'Đổ xăng', 160000.00, 'expense', '2024-11-20'::date, 'Petrolimex', 'Quận 1', ARRAY['gas', 'transport'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
     'Gửi xe tháng 10', 200000.00, 'expense', '2024-10-01'::date, 'Bãi xe', 'Quận 7', ARRAY['parking', 'monthly'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
     'Đổ xăng', 170000.00, 'expense', '2024-10-15'::date, 'Petrolimex', 'Quận 7', ARRAY['gas', 'transport'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
     'Gửi xe tháng 9', 200000.00, 'expense', '2024-09-01'::date, 'Bãi xe', 'Quận 7', ARRAY['parking', 'monthly'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
     'Gửi xe tháng 8', 200000.00, 'expense', '2024-08-01'::date, 'Bãi xe', 'Quận 7', ARRAY['parking', 'monthly'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
     'Gửi xe tháng 7', 200000.00, 'expense', '2024-07-01'::date, 'Bãi xe', 'Quận 7', ARRAY['parking', 'monthly'], 'manual')
ON CONFLICT DO NOTHING;

-- =====================================================
-- ENTERTAINMENT
-- =====================================================
INSERT INTO budget.transactions (
    id, user_id, account_id, category_id, description, amount, 
    transaction_type, posted_at, merchant_name, location, tags, category_source
) VALUES 
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Xem phim CGV', 180000.00, 'expense', '2024-12-07'::date, 'CGV Cinemas', 'SC VivoCity', ARRAY['movie', 'weekend'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Spotify Premium', 59000.00, 'expense', '2024-12-01'::date, 'Spotify', NULL, ARRAY['music', 'subscription'], 'rule'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Netflix', 180000.00, 'expense', '2024-12-05'::date, 'Netflix', NULL, ARRAY['streaming', 'subscription'], 'rule'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Karaoke với đồng nghiệp', 350000.00, 'expense', '2024-11-22'::date, 'Karaoke Star', 'Quận 1', ARRAY['karaoke', 'friends'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Spotify Premium', 59000.00, 'expense', '2024-11-01'::date, 'Spotify', NULL, ARRAY['music', 'subscription'], 'rule'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Netflix', 180000.00, 'expense', '2024-11-05'::date, 'Netflix', NULL, ARRAY['streaming', 'subscription'], 'rule'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Bowling với bạn', 280000.00, 'expense', '2024-10-20'::date, 'Bowling SC VivoCity', 'Quận 7', ARRAY['bowling', 'friends'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Spotify Premium', 59000.00, 'expense', '2024-10-01'::date, 'Spotify', NULL, ARRAY['music', 'subscription'], 'rule'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Netflix', 180000.00, 'expense', '2024-10-05'::date, 'Netflix', NULL, ARRAY['streaming', 'subscription'], 'rule'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Spotify Premium', 59000.00, 'expense', '2024-09-01'::date, 'Spotify', NULL, ARRAY['music', 'subscription'], 'rule'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Netflix', 180000.00, 'expense', '2024-09-05'::date, 'Netflix', NULL, ARRAY['streaming', 'subscription'], 'rule'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Spotify Premium', 59000.00, 'expense', '2024-08-01'::date, 'Spotify', NULL, ARRAY['music', 'subscription'], 'rule'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Netflix', 180000.00, 'expense', '2024-08-05'::date, 'Netflix', NULL, ARRAY['streaming', 'subscription'], 'rule'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Spotify Premium', 59000.00, 'expense', '2024-07-01'::date, 'Spotify', NULL, ARRAY['music', 'subscription'], 'rule'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Netflix', 180000.00, 'expense', '2024-07-05'::date, 'Netflix', NULL, ARRAY['streaming', 'subscription'], 'rule')
ON CONFLICT DO NOTHING;

-- =====================================================
-- SHOPPING
-- =====================================================
INSERT INTO budget.transactions (
    id, user_id, account_id, category_id, description, amount, 
    transaction_type, posted_at, merchant_name, location, tags, category_source
) VALUES 
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Mua sắm' AND is_system = true LIMIT 1),
     'Quần áo mùa đông', 1250000.00, 'expense', '2024-12-08'::date, 'Uniqlo', 'Aeon Mall', ARRAY['clothes', 'winter'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Mua sắm' AND is_system = true LIMIT 1),
     'Tai nghe Bluetooth', 890000.00, 'expense', '2024-11-25'::date, 'FPT Shop', 'Quận 7', ARRAY['electronics', 'accessory'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Mua sắm' AND is_system = true LIMIT 1),
     'Giày thể thao', 1650000.00, 'expense', '2024-10-15'::date, 'Nike', 'Crescent Mall', ARRAY['shoes', 'sport'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Mua sắm' AND is_system = true LIMIT 1),
     'Bàn phím cơ', 2100000.00, 'expense', '2024-09-20'::date, 'Phong Vũ', 'Quận 10', ARRAY['electronics', 'work'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Mua sắm' AND is_system = true LIMIT 1),
     'Áo sơ mi công sở', 650000.00, 'expense', '2024-08-18'::date, 'Zara', 'Vincom', ARRAY['clothes', 'work'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Mua sắm' AND is_system = true LIMIT 1),
     'Sách lập trình', 450000.00, 'expense', '2024-07-22'::date, 'Fahasa', 'Quận 1', ARRAY['book', 'education'], 'merchant')
ON CONFLICT DO NOTHING;

-- =====================================================
-- HEALTHCARE
-- =====================================================
INSERT INTO budget.transactions (
    id, user_id, account_id, category_id, description, amount, 
    transaction_type, posted_at, merchant_name, location, tags, category_source
) VALUES 
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Y tế' AND is_system = true LIMIT 1),
     'Khám sức khỏe định kỳ', 1800000.00, 'expense', '2024-12-10'::date, 'Bệnh viện FV', 'Quận 7', ARRAY['health', 'checkup'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Y tế' AND is_system = true LIMIT 1),
     'Thuốc cảm cúm', 250000.00, 'expense', '2024-11-08'::date, 'Pharmacity', 'Quận 7', ARRAY['medicine', 'flu'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Y tế' AND is_system = true LIMIT 1),
     'Khám răng', 500000.00, 'expense', '2024-09-25'::date, 'Nha khoa Kim', 'Quận 1', ARRAY['dental', 'checkup'], 'manual'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Y tế' AND is_system = true LIMIT 1),
     'Vitamin tổng hợp', 380000.00, 'expense', '2024-08-05'::date, 'Guardian', 'Crescent Mall', ARRAY['supplement', 'health'], 'merchant')
ON CONFLICT DO NOTHING;

-- =====================================================
-- EDUCATION
-- =====================================================
INSERT INTO budget.transactions (
    id, user_id, account_id, category_id, description, amount, 
    transaction_type, posted_at, merchant_name, location, tags, category_source
) VALUES 
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giáo dục' AND is_system = true LIMIT 1),
     'Khóa học AWS', 2500000.00, 'expense', '2024-11-01'::date, 'Udemy', NULL, ARRAY['course', 'tech'], 'merchant'),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', '11111111-1111-1111-1111-111111111111',
     (SELECT id FROM budget.categories WHERE name = 'Giáo dục' AND is_system = true LIMIT 1),
     'Sách TypeScript', 580000.00, 'expense', '2024-09-10'::date, 'Fahasa', 'Quận 1', ARRAY['book', 'programming'], 'merchant')
ON CONFLICT DO NOTHING;

-- =====================================================
-- ADDITIONAL BUDGETS
-- =====================================================
INSERT INTO budget.budgets (
    id, user_id, category_id, name, period_type, start_date, end_date, amount
) VALUES
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
     (SELECT id FROM budget.categories WHERE name = 'Nhà ở' AND is_system = true LIMIT 1),
     'Nhà ở tháng 12', 'monthly', '2024-12-01'::date, '2024-12-31'::date, 8500000.00),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
     (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
     'Đi lại tháng 12', 'monthly', '2024-12-01'::date, '2024-12-31'::date, 800000.00),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
     (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
     'Giải trí tháng 12', 'monthly', '2024-12-01'::date, '2024-12-31'::date, 600000.00),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
     (SELECT id FROM budget.categories WHERE name = 'Mua sắm' AND is_system = true LIMIT 1),
     'Mua sắm tháng 12', 'monthly', '2024-12-01'::date, '2024-12-31'::date, 2000000.00),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
     (SELECT id FROM budget.categories WHERE name = 'Y tế' AND is_system = true LIMIT 1),
     'Y tế tháng 12', 'monthly', '2024-12-01'::date, '2024-12-31'::date, 1000000.00),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
     (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
     'Hóa đơn tháng 12', 'monthly', '2024-12-01'::date, '2024-12-31'::date, 2000000.00)
ON CONFLICT DO NOTHING;

-- =====================================================
-- ADDITIONAL GOALS
-- =====================================================
INSERT INTO budget.goals (
    id, user_id, name, target_amount, current_amount, target_date, category, achieved
) VALUES
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
     'Quỹ khẩn cấp 6 tháng', 90000000.00, 35000000.00, '2025-06-30'::date, 'emergency', false),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
     'Du lịch Nhật Bản', 50000000.00, 12000000.00, '2025-04-01'::date, 'travel', false),
    (gen_random_uuid(), 'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
     'Học chứng chỉ AWS', 5000000.00, 5000000.00, '2024-12-31'::date, 'education', true)
ON CONFLICT DO NOTHING;

-- =====================================================
-- COMPLETION LOG
-- =====================================================
DO $$
DECLARE
    tx_count INTEGER;
    budget_count INTEGER;
    goal_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO tx_count FROM budget.transactions WHERE user_id = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890';
    SELECT COUNT(*) INTO budget_count FROM budget.budgets WHERE user_id = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890';
    SELECT COUNT(*) INTO goal_count FROM budget.goals WHERE user_id = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890';
    
    RAISE NOTICE '================================================';
    RAISE NOTICE 'Extended seed data completed for demo@finsight.vn:';
    RAISE NOTICE '  - Total transactions: %', tx_count;
    RAISE NOTICE '  - Total budgets: %', budget_count;
    RAISE NOTICE '  - Total goals: %', goal_count;
    RAISE NOTICE '================================================';
END $$;
