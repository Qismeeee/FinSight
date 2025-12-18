"""
Seed sample data for testing FinSight application.
Run: python scripts/seed_sample_data.py
"""
import asyncio
import asyncpg
from datetime import datetime, timedelta, date
from decimal import Decimal
import random
import uuid
import os
from dotenv import load_dotenv

load_dotenv()

# Default to localhost for local development
DATABASE_URL = "postgresql://finsight:finsight123@localhost:5555/finsight"

# Vietnamese categories
EXPENSE_CATEGORIES = [
    ("Ăn uống", "expense", "🍜", "#FF6B6B"),
    ("Di chuyển", "expense", "🚗", "#4ECDC4"),
    ("Mua sắm", "expense", "🛒", "#45B7D1"),
    ("Giải trí", "expense", "🎮", "#96CEB4"),
    ("Sức khỏe", "expense", "💊", "#FFEAA7"),
    ("Giáo dục", "expense", "📚", "#DDA0DD"),
    ("Hóa đơn & Tiện ích", "expense", "💡", "#FF8C42"),
    ("Nhà ở", "expense", "🏠", "#98D8C8"),
    ("Quà tặng", "expense", "🎁", "#F7DC6F"),
    ("Du lịch", "expense", "✈️", "#82E0AA"),
    ("Thể thao", "expense", "⚽", "#85C1E9"),
    ("Làm đẹp", "expense", "💄", "#F8BBD9"),
    ("Thú cưng", "expense", "🐶", "#D5A6BD"),
    ("Khác", "expense", "📦", "#BDC3C7"),
]

INCOME_CATEGORIES = [
    ("Lương", "income", "💰", "#27AE60"),
    ("Thưởng", "income", "🎉", "#2ECC71"),
    ("Đầu tư", "income", "📈", "#1ABC9C"),
    ("Kinh doanh", "income", "🏪", "#16A085"),
    ("Quà", "income", "🎁", "#3498DB"),
    ("Thu nhập khác", "income", "💵", "#9B59B6"),
]

# Vietnamese merchants
MERCHANTS = {
    "Ăn uống": [
        "Bún bò Huế Nguyễn Văn", "Phở 24", "Cơm tấm Sài Gòn", "Lotteria", "KFC",
        "Pizza Hut", "Jollibee", "Highlands Coffee", "The Coffee House", "Starbucks",
        "Bách Hóa Xanh", "VinMart", "Circle K", "GrabFood", "ShopeeFood",
        "Cơm văn phòng 35k", "Bún chả Hà Nội", "McDonald's", "Burger King", "GoViet Food"
    ],
    "Di chuyển": [
        "Grab", "Be", "Xăng Petrolimex", "Xăng Shell", "Bãi giữ xe",
        "Gửi xe máy", "Taxi Mai Linh", "Vé xe buýt", "Vé Metro", "Bảo dưỡng xe",
        "Rửa xe", "Thay nhớt", "Vé máy bay VietJet", "Vé máy bay VN Airlines", "Vé tàu"
    ],
    "Mua sắm": [
        "Shopee", "Lazada", "Tiki", "Sendo", "Thế Giới Di Động",
        "Điện Máy Xanh", "FPT Shop", "CellphoneS", "Uniqlo", "Zara",
        "H&M", "Adidas", "Nike", "Vincom Center", "Aeon Mall"
    ],
    "Giải trí": [
        "CGV Cinema", "Lotte Cinema", "Galaxy Cinema", "Netflix", "Spotify",
        "PlayStation Store", "Steam", "YouTube Premium", "FPT Play", "VieON",
        "Karaoke iCool", "Bowling Superbowl", "Billiard", "Game Center", "Escape Room"
    ],
    "Sức khỏe": [
        "Nhà thuốc Long Châu", "Nhà thuốc An Khang", "Pharmacity", "Medicare",
        "Bệnh viện 115", "Nha khoa Kim", "Gym California", "Fitness Center", "Yoga Studio"
    ],
    "Giáo dục": [
        "Học phí đại học", "Học tiếng Anh IELTS", "Khóa học Udemy", "Coursera",
        "Sách Fahasa", "Sách Nhã Nam", "Tiki Books", "Học phí thêm", "Gia sư"
    ],
    "Hóa đơn & Tiện ích": [
        "Tiền điện EVN", "Tiền nước", "Internet VNPT", "Internet Viettel", "Internet FPT",
        "Điện thoại di động", "Truyền hình cáp", "Phí quản lý chung cư", "Gas Petrolimex"
    ],
}


async def seed_data():
    print("🌱 Bắt đầu seed dữ liệu mẫu...")
    
    # Parse database URL
    db_url = DATABASE_URL.replace("postgresql+psycopg://", "postgresql://")
    db_url = db_url.replace("postgresql+asyncpg://", "postgresql://")
    
    conn = await asyncpg.connect(db_url)
    
    try:
        # Get test user ID
        user_row = await conn.fetchrow(
            "SELECT id FROM finsight_core.users ORDER BY created_at DESC LIMIT 1"
        )
        
        if not user_row:
            print("❌ Không tìm thấy user. Hãy đăng ký tài khoản trước.")
            return
        
        user_id = user_row['id']
        print(f"✅ Tìm thấy user: {user_id}")
        
        # 1. Insert categories
        print("📁 Thêm danh mục...")
        category_ids = {}
        
        for name, cat_type, icon, color in EXPENSE_CATEGORIES + INCOME_CATEGORIES:
            existing = await conn.fetchrow(
                "SELECT id FROM finsight_budget.categories WHERE name = $1 AND (user_id = $2 OR user_id IS NULL)",
                name, user_id
            )
            if existing:
                category_ids[name] = existing['id']
            else:
                cat_id = await conn.fetchval(
                    """INSERT INTO finsight_budget.categories 
                       (user_id, name, category_type, icon, color, is_system) 
                       VALUES ($1, $2, $3, $4, $5, false) 
                       RETURNING id""",
                    user_id, name, cat_type, icon, color
                )
                category_ids[name] = cat_id
        
        print(f"   ✓ Đã thêm {len(category_ids)} danh mục")
        
        # 2. Insert accounts
        print("🏦 Thêm tài khoản...")
        accounts = [
            ("Ví tiền mặt", "checking", None, Decimal("2500000")),
            ("Vietcombank", "checking", "VCB", Decimal("15000000")),
            ("Techcombank", "savings", "TCB", Decimal("50000000")),
            ("MoMo", "checking", "MOMO", Decimal("1200000")),
            ("Thẻ tín dụng VCB", "credit_card", "VCB", Decimal("-3500000")),
        ]
        
        account_ids = []
        for acc_name, acc_type, inst, balance in accounts:
            existing = await conn.fetchrow(
                "SELECT id FROM finsight_budget.accounts WHERE user_id = $1 AND account_name = $2",
                user_id, acc_name
            )
            if existing:
                account_ids.append(existing['id'])
            else:
                acc_id = await conn.fetchval(
                    """INSERT INTO finsight_budget.accounts 
                       (user_id, account_name, account_type, institution_name, current_balance, currency)
                       VALUES ($1, $2, $3, $4, $5, 'VND')
                       RETURNING id""",
                    user_id, acc_name, acc_type, inst, balance
                )
                account_ids.append(acc_id)
        
        print(f"   ✓ Đã thêm {len(account_ids)} tài khoản")
        
        # 3. Insert transactions (last 3 months)
        print("💳 Thêm giao dịch...")
        today = date.today()
        transactions_added = 0
        
        # Clear old sample transactions
        await conn.execute(
            "DELETE FROM finsight_budget.transactions WHERE user_id = $1 AND description LIKE '%[Sample]%'",
            user_id
        )
        
        for days_ago in range(90):
            tx_date = today - timedelta(days=days_ago)
            
            # Daily expenses (2-5 per day)
            num_expenses = random.randint(2, 5)
            for _ in range(num_expenses):
                cat_name = random.choice([c[0] for c in EXPENSE_CATEGORIES])
                merchants = MERCHANTS.get(cat_name, ["Chi tiêu khác"])
                merchant = random.choice(merchants)
                
                # Amount based on category
                if cat_name == "Ăn uống":
                    amount = Decimal(random.randint(25, 150) * 1000)
                elif cat_name == "Di chuyển":
                    amount = Decimal(random.randint(15, 200) * 1000)
                elif cat_name == "Mua sắm":
                    amount = Decimal(random.randint(50, 2000) * 1000)
                elif cat_name == "Giải trí":
                    amount = Decimal(random.randint(50, 500) * 1000)
                elif cat_name == "Hóa đơn & Tiện ích":
                    amount = Decimal(random.randint(100, 1500) * 1000)
                else:
                    amount = Decimal(random.randint(30, 500) * 1000)
                
                await conn.execute(
                    """INSERT INTO finsight_budget.transactions
                       (user_id, account_id, category_id, description, merchant_name, amount,
                        transaction_type, posted_at, transaction_date, category_source)
                       VALUES ($1, $2, $3, $4, $5, $6, 'expense', $7, $7, 'manual')""",
                    user_id,
                    random.choice(account_ids),
                    category_ids.get(cat_name),
                    f"{merchant} [Sample]",
                    merchant,
                    amount,
                    tx_date
                )
                transactions_added += 1
            
            # Monthly income (on 5th and 20th)
            if tx_date.day == 5:
                await conn.execute(
                    """INSERT INTO finsight_budget.transactions
                       (user_id, account_id, category_id, description, amount,
                        transaction_type, posted_at, transaction_date, category_source)
                       VALUES ($1, $2, $3, $4, $5, 'income', $6, $6, 'manual')""",
                    user_id,
                    account_ids[1],  # Vietcombank
                    category_ids.get("Lương"),
                    "Lương tháng [Sample]",
                    Decimal("18000000"),
                    tx_date
                )
                transactions_added += 1
            
            if tx_date.day == 20 and random.random() > 0.5:
                await conn.execute(
                    """INSERT INTO finsight_budget.transactions
                       (user_id, account_id, category_id, description, amount,
                        transaction_type, posted_at, transaction_date, category_source)
                       VALUES ($1, $2, $3, $4, $5, 'income', $6, $6, 'manual')""",
                    user_id,
                    account_ids[1],
                    category_ids.get("Thưởng"),
                    "Thưởng dự án [Sample]",
                    Decimal(random.randint(2, 8) * 1000000),
                    tx_date
                )
                transactions_added += 1
        
        print(f"   ✓ Đã thêm {transactions_added} giao dịch")
        
        # 4. Insert budgets
        print("📊 Thêm ngân sách...")
        first_day = today.replace(day=1)
        last_day = (first_day + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        
        # Check if budget exists
        existing_budget = await conn.fetchrow(
            "SELECT id FROM finsight_budget.budgets WHERE user_id = $1 AND start_date = $2",
            user_id, first_day
        )
        
        if not existing_budget:
            budget_id = await conn.fetchval(
                """INSERT INTO finsight_budget.budgets
                   (user_id, name, description, period_type, start_date, end_date, total_amount)
                   VALUES ($1, $2, $3, 'monthly', $4, $5, $6)
                   RETURNING id""",
                user_id,
                f"Ngân sách tháng {today.month}/{today.year}",
                "Ngân sách chi tiêu hàng tháng",
                first_day,
                last_day,
                Decimal("15000000")
            )
            
            # Budget items
            budget_items = [
                ("Ăn uống", Decimal("4000000")),
                ("Di chuyển", Decimal("2000000")),
                ("Mua sắm", Decimal("3000000")),
                ("Giải trí", Decimal("2000000")),
                ("Hóa đơn & Tiện ích", Decimal("2500000")),
                ("Sức khỏe", Decimal("1000000")),
            ]
            
            for cat_name, amount in budget_items:
                cat_id = category_ids.get(cat_name)
                if cat_id:
                    await conn.execute(
                        """INSERT INTO finsight_budget.budget_items
                           (budget_id, category_id, allocated_amount)
                           VALUES ($1, $2, $3)
                           ON CONFLICT (budget_id, category_id) DO NOTHING""",
                        budget_id, cat_id, amount
                    )
            
            print("   ✓ Đã tạo ngân sách tháng này")
        else:
            print("   ℹ Ngân sách tháng này đã tồn tại")
        
        # 5. Insert goals
        print("🎯 Thêm mục tiêu...")
        goals = [
            ("Mua iPhone 16 Pro", Decimal("35000000"), Decimal("12000000"), "Mua sắm", 90),
            ("Du lịch Đà Lạt", Decimal("8000000"), Decimal("5500000"), "Du lịch", 45),
            ("Quỹ khẩn cấp", Decimal("50000000"), Decimal("28000000"), "Tiết kiệm", 365),
            ("Học IELTS", Decimal("25000000"), Decimal("10000000"), "Giáo dục", 180),
            ("Mua laptop mới", Decimal("30000000"), Decimal("30000000"), "Mua sắm", 0),  # Achieved
        ]
        
        for name, target, current, category, days_left in goals:
            existing = await conn.fetchrow(
                "SELECT id FROM finsight_budget.goals WHERE user_id = $1 AND name = $2",
                user_id, name
            )
            if not existing:
                target_date = today + timedelta(days=days_left) if days_left > 0 else today - timedelta(days=10)
                achieved = current >= target
                await conn.execute(
                    """INSERT INTO finsight_budget.goals
                       (user_id, name, target_amount, current_amount, target_date, category, achieved)
                       VALUES ($1, $2, $3, $4, $5, $6, $7)""",
                    user_id, name, target, current, target_date, category, achieved
                )
        
        print(f"   ✓ Đã thêm {len(goals)} mục tiêu")
        
        # 6. Update budget spent amounts
        print("🔄 Cập nhật số tiền đã chi...")
        await conn.execute("SELECT finsight_budget.update_budget_spent_amounts()")
        
        print("\n✅ Seed dữ liệu hoàn tất!")
        print(f"   📁 {len(category_ids)} danh mục")
        print(f"   🏦 {len(account_ids)} tài khoản")
        print(f"   💳 {transactions_added} giao dịch")
        print(f"   🎯 {len(goals)} mục tiêu")
        
    except Exception as e:
        print(f"❌ Lỗi: {e}")
        raise
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(seed_data())
