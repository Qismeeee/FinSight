-- =====================================================
-- DEVELOPMENT SEED DATA
-- Run only in development environment
-- =====================================================
-- Creates test users, accounts, transactions, budgets, and goals
-- for frontend testing and development purposes.
-- =====================================================

-- =====================================================
-- TEST USERS (password: Finsight@123)
-- bcrypt hash generated for 'Finsight@123'
-- =====================================================
INSERT INTO auth.users (
    id, email, password_hash, first_name, last_name, phone, 
    role, is_active, is_verified, email_verified, onboarding_completed,
    monthly_income, language_preference, timezone, subscription_tier
) VALUES 
    (
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        'demo@finsight.vn',
        '$2b$12$B7rNIcNAtvPYAmWROZXfm.OJLUvIBi0Mwb5dN73fHChAjm0l9ARrm',
        'Nguyễn',
        'Văn An',
        '0901234567',
        'user',
        true, true, true, true,
        25000000.00,
        'vi',
        'Asia/Ho_Chi_Minh',
        'premium'
    ),
    (
        'b2c3d4e5-f6a7-8901-bcde-f12345678901',
        'admin@finsight.vn',
        '$2b$12$B7rNIcNAtvPYAmWROZXfm.OJLUvIBi0Mwb5dN73fHChAjm0l9ARrm',
        'Trần',
        'Thị Bình',
        '0912345678',
        'admin',
        true, true, true, true,
        50000000.00,
        'vi',
        'Asia/Ho_Chi_Minh',
        'enterprise'
    ),
    (
        'c3d4e5f6-a7b8-9012-cdef-123456789012',
        'test@finsight.vn',
        '$2b$12$B7rNIcNAtvPYAmWROZXfm.OJLUvIBi0Mwb5dN73fHChAjm0l9ARrm',
        'Lê',
        'Văn Cường',
        '0923456789',
        'user',
        true, true, true, false,
        15000000.00,
        'vi',
        'Asia/Ho_Chi_Minh',
        'free'
    )
ON CONFLICT (email) DO NOTHING;

-- =====================================================
-- TEST ACCOUNTS
-- =====================================================
INSERT INTO budget.accounts (
    id, user_id, account_name, account_type, institution_name, 
    account_number_last4, current_balance, available_balance, currency, is_active
) VALUES
    -- Demo user accounts
    (
        '11111111-1111-1111-1111-111111111111',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        'Tài khoản chính Vietcombank',
        'checking',
        'Vietcombank',
        '1234',
        15500000.00,
        15500000.00,
        'VND',
        true
    ),
    (
        '22222222-2222-2222-2222-222222222222',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        'Tiết kiệm BIDV',
        'savings',
        'BIDV',
        '5678',
        50000000.00,
        50000000.00,
        'VND',
        true
    ),
    (
        '33333333-3333-3333-3333-333333333333',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        'Thẻ tín dụng VPBank',
        'credit_card',
        'VPBank',
        '9012',
        -5200000.00,
        24800000.00,
        'VND',
        true
    ),
    -- Test user account
    (
        '44444444-4444-4444-4444-444444444444',
        'c3d4e5f6-a7b8-9012-cdef-123456789012',
        'Tài khoản Techcombank',
        'checking',
        'Techcombank',
        '3456',
        8750000.00,
        8750000.00,
        'VND',
        true
    )
ON CONFLICT DO NOTHING;

-- =====================================================
-- GET CATEGORY IDS for transactions
-- =====================================================
-- First, let's insert transactions using subqueries for category IDs

-- =====================================================
-- TEST TRANSACTIONS (Last 3 months of data)
-- =====================================================
INSERT INTO budget.transactions (
    id, user_id, account_id, category_id, description, amount, 
    transaction_type, posted_at, merchant_name, location, tags, category_source
) VALUES
    -- Demo user - December 2024 expenses
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
        'Cơm trưa văn phòng',
        85000.00,
        'expense',
        CURRENT_DATE - INTERVAL '1 day',
        'Quán cơm Bà Hai',
        'Quận 1, TP.HCM',
        ARRAY['lunch', 'work'],
        'manual'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
        'Grab đi làm',
        45000.00,
        'expense',
        CURRENT_DATE - INTERVAL '1 day',
        'Grab',
        'TP.HCM',
        ARRAY['transport', 'work'],
        'ml'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Mua sắm' AND is_system = true LIMIT 1),
        'Mua áo mới Uniqlo',
        899000.00,
        'expense',
        CURRENT_DATE - INTERVAL '2 days',
        'Uniqlo Vietnam',
        'Vincom Center, Q1',
        ARRAY['clothes', 'shopping'],
        'merchant'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
        'Tiền điện tháng 12',
        1250000.00,
        'expense',
        CURRENT_DATE - INTERVAL '3 days',
        'EVN',
        'Quận 7, TP.HCM',
        ARRAY['utilities', 'electricity'],
        'manual'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
        'Tiền nước tháng 12',
        185000.00,
        'expense',
        CURRENT_DATE - INTERVAL '3 days',
        'Sawaco',
        'Quận 7, TP.HCM',
        ARRAY['utilities', 'water'],
        'manual'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
        'Coffee Highland',
        55000.00,
        'expense',
        CURRENT_DATE - INTERVAL '4 days',
        'Highlands Coffee',
        'Landmark 81, Q.Bình Thạnh',
        ARRAY['coffee', 'work'],
        'merchant'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
        'Xem phim CGV',
        180000.00,
        'expense',
        CURRENT_DATE - INTERVAL '5 days',
        'CGV Cinemas',
        'Crescent Mall, Q7',
        ARRAY['entertainment', 'movie'],
        'merchant'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Y tế' AND is_system = true LIMIT 1),
        'Khám sức khỏe định kỳ',
        1500000.00,
        'expense',
        CURRENT_DATE - INTERVAL '7 days',
        'Bệnh viện FV',
        'Quận 7, TP.HCM',
        ARRAY['health', 'checkup'],
        'manual'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Giáo dục' AND is_system = true LIMIT 1),
        'Khóa học tiếng Anh IELTS',
        3500000.00,
        'expense',
        CURRENT_DATE - INTERVAL '10 days',
        'British Council',
        'Quận 1, TP.HCM',
        ARRAY['education', 'english'],
        'manual'
    ),
    -- Demo user - Income transactions
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Lương' AND is_system = true LIMIT 1),
        'Lương tháng 12/2024',
        25000000.00,
        'income',
        CURRENT_DATE - INTERVAL '5 days',
        'Công ty ABC',
        NULL,
        ARRAY['salary', 'main'],
        'manual'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Thu nhập phụ' AND is_system = true LIMIT 1),
        'Freelance dự án web',
        5000000.00,
        'income',
        CURRENT_DATE - INTERVAL '8 days',
        'Khách hàng X',
        NULL,
        ARRAY['freelance', 'web'],
        'manual'
    ),
    -- More historical transactions for chart data
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
        'Ăn tối với bạn bè',
        450000.00,
        'expense',
        CURRENT_DATE - INTERVAL '12 days',
        'Nhà hàng Hải sản',
        'Quận 7, TP.HCM',
        ARRAY['dinner', 'friends'],
        'manual'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Du lịch' AND is_system = true LIMIT 1),
        'Vé máy bay Đà Nẵng',
        2800000.00,
        'expense',
        CURRENT_DATE - INTERVAL '15 days',
        'Vietnam Airlines',
        NULL,
        ARRAY['travel', 'flight'],
        'merchant'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '22222222-2222-2222-2222-222222222222',
        (SELECT id FROM budget.categories WHERE name = 'Đầu tư' AND is_system = true LIMIT 1),
        'Lãi tiết kiệm tháng 11',
        416666.00,
        'income',
        CURRENT_DATE - INTERVAL '20 days',
        'BIDV',
        NULL,
        ARRAY['interest', 'savings'],
        'rule'
    ),
    -- November transactions
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Lương' AND is_system = true LIMIT 1),
        'Lương tháng 11/2024',
        25000000.00,
        'income',
        CURRENT_DATE - INTERVAL '35 days',
        'Công ty ABC',
        NULL,
        ARRAY['salary', 'main'],
        'manual'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
        'Tiền điện tháng 11',
        980000.00,
        'expense',
        CURRENT_DATE - INTERVAL '33 days',
        'EVN',
        'Quận 7, TP.HCM',
        ARRAY['utilities', 'electricity'],
        'manual'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
        'Mua thực phẩm tuần',
        850000.00,
        'expense',
        CURRENT_DATE - INTERVAL '28 days',
        'Co.opmart',
        'Quận 7, TP.HCM',
        ARRAY['groceries', 'food'],
        'merchant'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '33333333-3333-3333-3333-333333333333',
        (SELECT id FROM budget.categories WHERE name = 'Mua sắm' AND is_system = true LIMIT 1),
        'Mua laptop Dell',
        22000000.00,
        'expense',
        CURRENT_DATE - INTERVAL '45 days',
        'FPT Shop',
        'Quận 1, TP.HCM',
        ARRAY['electronics', 'work'],
        'manual'
    ),
    -- October transactions
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Lương' AND is_system = true LIMIT 1),
        'Lương tháng 10/2024',
        25000000.00,
        'income',
        CURRENT_DATE - INTERVAL '65 days',
        'Công ty ABC',
        NULL,
        ARRAY['salary', 'main'],
        'manual'
    ),
    (
        gen_random_uuid(),
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
        'Đăng ký Netflix',
        260000.00,
        'expense',
        CURRENT_DATE - INTERVAL '60 days',
        'Netflix',
        NULL,
        ARRAY['entertainment', 'subscription'],
        'merchant'
    )
ON CONFLICT DO NOTHING;

-- =====================================================
-- TEST BUDGETS
-- =====================================================
INSERT INTO budget.budgets (
    id, user_id, category_id, name, description, 
    period_type, start_date, end_date, amount, alert_threshold, status
) VALUES
    (
        'aaaa1111-1111-1111-1111-111111111111',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        (SELECT id FROM budget.categories WHERE name = 'Ăn uống' AND is_system = true LIMIT 1),
        'Ngân sách ăn uống tháng 12',
        'Chi tiêu cho ăn uống hàng ngày',
        'monthly',
        DATE_TRUNC('month', CURRENT_DATE),
        DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month' - INTERVAL '1 day',
        5000000.00,
        0.80,
        'active'
    ),
    (
        'aaaa2222-2222-2222-2222-222222222222',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        (SELECT id FROM budget.categories WHERE name = 'Đi lại' AND is_system = true LIMIT 1),
        'Ngân sách đi lại tháng 12',
        'Chi phí xăng xe, Grab, taxi',
        'monthly',
        DATE_TRUNC('month', CURRENT_DATE),
        DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month' - INTERVAL '1 day',
        2000000.00,
        0.75,
        'active'
    ),
    (
        'aaaa3333-3333-3333-3333-333333333333',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
        'Ngân sách giải trí tháng 12',
        'Phim, nhạc, games, sở thích',
        'monthly',
        DATE_TRUNC('month', CURRENT_DATE),
        DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month' - INTERVAL '1 day',
        1500000.00,
        0.80,
        'active'
    ),
    (
        'aaaa4444-4444-4444-4444-444444444444',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        (SELECT id FROM budget.categories WHERE name = 'Mua sắm' AND is_system = true LIMIT 1),
        'Ngân sách mua sắm tháng 12',
        'Quần áo, đồ dùng cá nhân',
        'monthly',
        DATE_TRUNC('month', CURRENT_DATE),
        DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 month' - INTERVAL '1 day',
        3000000.00,
        0.85,
        'active'
    )
ON CONFLICT DO NOTHING;

-- =====================================================
-- TEST GOALS
-- =====================================================
INSERT INTO budget.goals (
    id, user_id, name, target_amount, current_amount, 
    monthly_target, target_date, category, achieved
) VALUES
    (
        'bbbb1111-1111-1111-1111-111111111111',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        'Quỹ Tết Ất Tỵ 2025',
        30000000.00,
        18500000.00,
        5000000.00,
        '2025-01-25',
        'savings',
        false
    ),
    (
        'bbbb2222-2222-2222-2222-222222222222',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        'Mua xe máy mới',
        50000000.00,
        22000000.00,
        4000000.00,
        '2025-06-01',
        'transportation',
        false
    ),
    (
        'bbbb3333-3333-3333-3333-333333333333',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        'Quỹ du lịch Nhật Bản',
        80000000.00,
        15000000.00,
        5000000.00,
        '2025-10-01',
        'travel',
        false
    ),
    (
        'bbbb4444-4444-4444-4444-444444444444',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        'Quỹ khẩn cấp 6 tháng',
        150000000.00,
        50000000.00,
        8000000.00,
        '2026-06-01',
        'emergency',
        false
    )
ON CONFLICT DO NOTHING;

-- =====================================================
-- TEST RECURRING TRANSACTIONS
-- =====================================================
INSERT INTO budget.recurring_transactions (
    id, user_id, account_id, category_id, amount, description, 
    merchant_name, recurrence_type, transaction_type, 
    start_date, next_occurrence, is_active
) VALUES
    (
        'cccc1111-1111-1111-1111-111111111111',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Hóa đơn & Tiện ích' AND is_system = true LIMIT 1),
        200000.00,
        'Internet VNPT',
        'VNPT',
        'monthly',
        'expense',
        '2024-01-15',
        DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '15 days',
        true
    ),
    (
        'cccc2222-2222-2222-2222-222222222222',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Giải trí' AND is_system = true LIMIT 1),
        99000.00,
        'Spotify Premium',
        'Spotify',
        'monthly',
        'expense',
        '2024-03-01',
        DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '1 day',
        true
    ),
    (
        'cccc3333-3333-3333-3333-333333333333',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        '11111111-1111-1111-1111-111111111111',
        (SELECT id FROM budget.categories WHERE name = 'Y tế' AND is_system = true LIMIT 1),
        500000.00,
        'Bảo hiểm sức khỏe Bảo Việt',
        'Bảo Việt',
        'monthly',
        'expense',
        '2024-01-05',
        DATE_TRUNC('month', CURRENT_DATE) + INTERVAL '5 days',
        true
    )
ON CONFLICT DO NOTHING;

-- =====================================================
-- TEST NOTIFICATIONS
-- =====================================================
INSERT INTO budget.notifications (
    id, user_id, title, message, notification_type, 
    is_read, related_entity_type, related_entity_id
) VALUES
    (
        'dddd1111-1111-1111-1111-111111111111',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        'Cảnh báo ngân sách',
        'Bạn đã sử dụng 80% ngân sách Ăn uống trong tháng này.',
        'warning',
        false,
        'budget',
        'aaaa1111-1111-1111-1111-111111111111'
    ),
    (
        'dddd2222-2222-2222-2222-222222222222',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        'Mục tiêu sắp hoàn thành',
        'Quỹ Tết Ất Tỵ 2025 đã đạt 62%! Chỉ còn 11.5 triệu nữa.',
        'success',
        false,
        'goal',
        'bbbb1111-1111-1111-1111-111111111111'
    ),
    (
        'dddd3333-3333-3333-3333-333333333333',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        'Giao dịch định kỳ sắp đến hạn',
        'Internet VNPT (200,000₫) sẽ được thanh toán vào ngày 15.',
        'info',
        true,
        'recurring',
        'cccc1111-1111-1111-1111-111111111111'
    ),
    (
        'dddd4444-4444-4444-4444-444444444444',
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
        'Phân tích tài chính',
        'Chi tiêu tháng này giảm 15% so với tháng trước. Tiếp tục phát huy!',
        'info',
        true,
        NULL,
        NULL
    )
ON CONFLICT DO NOTHING;

-- =====================================================
-- FIN-ED RAG SAMPLE DOCUMENTS (for chatbot testing)
-- =====================================================
INSERT INTO fin_ed.documents (
    id, external_id, title, source_type, language, 
    status, total_chunks, metadata
) VALUES
    (
        1,
        'faq_tiet_kiem',
        'Hướng dẫn tiết kiệm cho người mới bắt đầu',
        'faq',
        'vi',
        'completed',
        5,
        '{"category": "savings", "difficulty": "beginner"}'
    ),
    (
        2,
        'faq_dau_tu',
        'Cẩm nang đầu tư chứng khoán Việt Nam',
        'faq',
        'vi',
        'completed',
        5,
        '{"category": "investment", "difficulty": "intermediate"}'
    ),
    (
        3,
        'faq_ngan_sach',
        'Phương pháp lập ngân sách cá nhân hiệu quả',
        'faq',
        'vi',
        'completed',
        5,
        '{"category": "budgeting", "difficulty": "beginner"}'
    )
ON CONFLICT (external_id) DO NOTHING;

-- Sample chunks with placeholder embeddings (768 dimensions)
INSERT INTO fin_ed.chunks (
    document_id, chunk_index, text, text_hash, 
    embedding, metadata
) VALUES
    -- Tiết kiệm document chunks
    (
        1, 0,
        'Quy tắc 50/30/20 là phương pháp quản lý tài chính đơn giản: 50% thu nhập cho nhu cầu thiết yếu (tiền nhà, điện nước, thực phẩm), 30% cho mong muốn (giải trí, mua sắm), và 20% cho tiết kiệm và đầu tư.',
        md5('chunk_1_0'),
        (SELECT array_agg(0.1)::vector(768) FROM generate_series(1, 768)),
        '{"page": 1, "section": "introduction"}'
    ),
    (
        1, 1,
        'Quỹ khẩn cấp là khoản tiết kiệm để đối phó với các tình huống bất ngờ như mất việc, ốm đau. Bạn nên có quỹ khẩn cấp bằng 3-6 tháng chi tiêu. Đặt quỹ này trong tài khoản tiết kiệm có tính thanh khoản cao.',
        md5('chunk_1_1'),
        (SELECT array_agg(0.1)::vector(768) FROM generate_series(1, 768)),
        '{"page": 1, "section": "emergency_fund"}'
    ),
    (
        1, 2,
        'Lãi kép là sức mạnh của thời gian. Nếu bạn tiết kiệm 5 triệu đồng mỗi tháng với lãi suất 7%/năm, sau 20 năm bạn sẽ có hơn 2.6 tỷ đồng. Bắt đầu sớm là chìa khóa để tận dụng lãi kép.',
        md5('chunk_1_2'),
        (SELECT array_agg(0.1)::vector(768) FROM generate_series(1, 768)),
        '{"page": 2, "section": "compound_interest"}'
    ),
    -- Đầu tư document chunks
    (
        2, 0,
        'VN-Index là chỉ số đại diện cho thị trường chứng khoán Việt Nam, bao gồm các cổ phiếu niêm yết trên sàn HOSE. Khi đầu tư chứng khoán, bạn cần mở tài khoản tại công ty chứng khoán như SSI, VNDirect, hoặc TCBS.',
        md5('chunk_2_0'),
        (SELECT array_agg(0.15)::vector(768) FROM generate_series(1, 768)),
        '{"page": 1, "section": "stock_basics"}'
    ),
    (
        2, 1,
        'Phân tích cơ bản (Fundamental Analysis) là phương pháp đánh giá giá trị thực của cổ phiếu dựa trên báo cáo tài chính, doanh thu, lợi nhuận, và triển vọng ngành. Các chỉ số quan trọng bao gồm P/E, P/B, ROE, và tỷ lệ nợ.',
        md5('chunk_2_1'),
        (SELECT array_agg(0.15)::vector(768) FROM generate_series(1, 768)),
        '{"page": 2, "section": "fundamental_analysis"}'
    ),
    (
        2, 2,
        'Đa dạng hóa danh mục đầu tư giúp giảm rủi ro. Không nên đầu tư hơn 10% tổng tài sản vào một cổ phiếu. Kết hợp cổ phiếu, trái phiếu, vàng, và bất động sản để có danh mục cân bằng.',
        md5('chunk_2_2'),
        (SELECT array_agg(0.15)::vector(768) FROM generate_series(1, 768)),
        '{"page": 3, "section": "diversification"}'
    ),
    -- Ngân sách document chunks
    (
        3, 0,
        'Lập ngân sách bắt đầu bằng việc theo dõi chi tiêu trong 1 tháng. Ghi lại mọi khoản chi từ cốc cà phê đến tiền thuê nhà. Sử dụng ứng dụng như FinSight để tự động phân loại và theo dõi chi tiêu của bạn.',
        md5('chunk_3_0'),
        (SELECT array_agg(0.12)::vector(768) FROM generate_series(1, 768)),
        '{"page": 1, "section": "budget_basics"}'
    ),
    (
        3, 1,
        'Danh mục chi tiêu phổ biến tại Việt Nam: Nhà ở (tiền thuê, trả góp): 25-30%. Ăn uống: 20-25%. Đi lại: 10-15%. Tiện ích (điện, nước, internet): 5-10%. Giải trí: 5-10%. Tiết kiệm: 15-20%.',
        md5('chunk_3_1'),
        (SELECT array_agg(0.12)::vector(768) FROM generate_series(1, 768)),
        '{"page": 1, "section": "expense_categories"}'
    ),
    (
        3, 2,
        'Phương pháp bỏ bì (envelope method) giúp kiểm soát chi tiêu: Mỗi đầu tháng, chia tiền mặt vào các phong bì theo danh mục. Khi hết tiền trong phong bì, bạn phải dừng chi tiêu cho danh mục đó.',
        md5('chunk_3_2'),
        (SELECT array_agg(0.12)::vector(768) FROM generate_series(1, 768)),
        '{"page": 2, "section": "envelope_method"}'
    )
ON CONFLICT DO NOTHING;

-- Reset sequence for documents
SELECT setval('fin_ed.documents_id_seq', (SELECT COALESCE(MAX(id), 0) + 1 FROM fin_ed.documents), false);

-- =====================================================
-- COMPLETION LOG
-- =====================================================
DO $$
BEGIN
    RAISE NOTICE 'Development seed data inserted:';
    RAISE NOTICE '  - 3 test users (demo@finsight.vn, admin@finsight.vn, test@finsight.vn)';
    RAISE NOTICE '  - 4 bank accounts';
    RAISE NOTICE '  - 20+ transactions over 3 months';
    RAISE NOTICE '  - 4 active budgets';
    RAISE NOTICE '  - 4 savings goals';
    RAISE NOTICE '  - 3 recurring transactions';
    RAISE NOTICE '  - 4 notifications';
    RAISE NOTICE '  - 3 RAG documents with 9 chunks for chatbot testing';
    RAISE NOTICE 'All test accounts password: Finsight@123';
END $$;
