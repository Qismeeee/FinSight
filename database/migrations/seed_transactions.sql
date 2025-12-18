INSERT INTO budget.transactions (user_id, amount, transaction_type, description, transaction_date, category_id, merchant_name, created_at, updated_at, posted_at) VALUES
('167f1f4d-9b04-4fac-ae85-e3ac279b9870', 5000000, 'income', 'Lương tháng 12', CURRENT_DATE - INTERVAL '1 day', NULL, 'Công ty ABC', NOW(), NOW(), NOW()),
('167f1f4d-9b04-4fac-ae85-e3ac279b9870', 500000, 'expense', 'Cơm trưa', CURRENT_DATE, NULL, 'Cơm Tấm Kiến', NOW(), NOW(), NOW()),
('167f1f4d-9b04-4fac-ae85-e3ac279b9870', 1200000, 'expense', 'Xăng xe', CURRENT_DATE - INTERVAL '2 days', NULL, 'Cây xăng', NOW(), NOW(), NOW()),
('167f1f4d-9b04-4fac-ae85-e3ac279b9870', 800000, 'expense', 'Điện nước', CURRENT_DATE - INTERVAL '5 days', NULL, 'EVN', NOW(), NOW(), NOW()),
('167f1f4d-9b04-4fac-ae85-e3ac279b9870', 2000000, 'expense', 'Mua quần áo', CURRENT_DATE - INTERVAL '7 days', NULL, 'Zara', NOW(), NOW(), NOW()),
('167f1f4d-9b04-4fac-ae85-e3ac279b9870', 300000, 'income', 'Freelance', CURRENT_DATE - INTERVAL '3 days', NULL, 'Khách hàng', NOW(), NOW(), NOW()),
('167f1f4d-9b04-4fac-ae85-e3ac279b9870', 350000, 'expense', 'Cà phê', CURRENT_DATE - INTERVAL '1 day', NULL, 'Cà phê Mộc', NOW(), NOW(), NOW()),
('167f1f4d-9b04-4fac-ae85-e3ac279b9870', 2500000, 'expense', 'Thuê nhà', CURRENT_DATE - INTERVAL '10 days', NULL, 'Chủ nhà', NOW(), NOW(), NOW()),
('167f1f4d-9b04-4fac-ae85-e3ac279b9870', 450000, 'expense', 'Internet', CURRENT_DATE - INTERVAL '15 days', NULL, 'Viettel', NOW(), NOW(), NOW()),
('167f1f4d-9b04-4fac-ae85-e3ac279b9870', 1500000, 'expense', 'Ăn tối', CURRENT_DATE - INTERVAL '4 days', NULL, 'Nhà hàng', NOW(), NOW(), NOW());

SELECT COUNT(*) FROM budget.transactions WHERE user_id='167f1f4d-9b04-4fac-ae85-e3ac279b9870';
