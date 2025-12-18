"""
FinSight Sample Data Seeder
Tạo dữ liệu mẫu qua API endpoints
Usage: python scripts/seed_data.py
"""

import requests
from datetime import datetime, timedelta
from typing import Optional
import json

# Configuration
BASE_URL = "http://localhost:8002/api/v1"  # Budget service
AUTH_TOKEN = "demo-token"  # Replace with actual token

HEADERS = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {AUTH_TOKEN}"
}

def get_date_str(days_ago: int = 0) -> str:
    """Get date string in YYYY-MM-DD format"""
    return (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d")

def get_month_start() -> str:
    """Get first day of current month"""
    now = datetime.now()
    return now.replace(day=1).strftime("%Y-%m-%d")

def get_month_end() -> str:
    """Get last day of current month"""
    now = datetime.now()
    if now.month == 12:
        next_month = now.replace(year=now.year + 1, month=1, day=1)
    else:
        next_month = now.replace(month=now.month + 1, day=1)
    return (next_month - timedelta(days=1)).strftime("%Y-%m-%d")

# =====================================================
# SAMPLE DATA
# =====================================================

CATEGORIES = [
    {"name": "Ăn uống", "category_type": "expense", "icon": "🍜", "color": "#FF6B6B", "description": "Chi tiêu ăn uống hàng ngày"},
    {"name": "Di chuyển", "category_type": "expense", "icon": "🚗", "color": "#4ECDC4", "description": "Xăng, Grab, taxi"},
    {"name": "Mua sắm", "category_type": "expense", "icon": "🛍️", "color": "#9B59B6", "description": "Quần áo, đồ dùng"},
    {"name": "Hóa đơn", "category_type": "expense", "icon": "📄", "color": "#3498DB", "description": "Điện, nước, internet"},
    {"name": "Sức khỏe", "category_type": "expense", "icon": "💊", "color": "#E74C3C", "description": "Khám bệnh, thuốc"},
    {"name": "Giải trí", "category_type": "expense", "icon": "🎬", "color": "#F39C12", "description": "Xem phim, cafe"},
    {"name": "Học tập", "category_type": "expense", "icon": "📚", "color": "#1ABC9C", "description": "Khóa học, sách"},
    {"name": "Lương", "category_type": "income", "icon": "💰", "color": "#27AE60", "description": "Thu nhập từ lương"},
    {"name": "Thưởng", "category_type": "income", "icon": "🎁", "color": "#2ECC71", "description": "Tiền thưởng"},
    {"name": "Đầu tư", "category_type": "income", "icon": "📈", "color": "#16A085", "description": "Lợi nhuận đầu tư"},
]

TRANSACTIONS = [
    # Thu nhập
    {"description": "Lương tháng 12/2024", "amount": 18000000, "transaction_type": "income", "category_name": "Lương", "merchant_name": "Công ty ABC", "days_ago": 25},
    {"description": "Thưởng KPI Q4", "amount": 5000000, "transaction_type": "income", "category_name": "Thưởng", "merchant_name": "Công ty ABC", "days_ago": 20},
    # Chi tiêu
    {"description": "Cơm trưa văn phòng", "amount": 45000, "transaction_type": "expense", "category_name": "Ăn uống", "merchant_name": "Quán cơm Bà Hai", "days_ago": 1},
    {"description": "Cafe sáng Highlands", "amount": 55000, "transaction_type": "expense", "category_name": "Ăn uống", "merchant_name": "Highlands Coffee", "days_ago": 2},
    {"description": "Grab đi làm", "amount": 85000, "transaction_type": "expense", "category_name": "Di chuyển", "merchant_name": "Grab", "days_ago": 1},
    {"description": "Đổ xăng xe máy", "amount": 150000, "transaction_type": "expense", "category_name": "Di chuyển", "merchant_name": "Petrolimex", "days_ago": 5},
    {"description": "Tiền điện tháng 11", "amount": 850000, "transaction_type": "expense", "category_name": "Hóa đơn", "merchant_name": "EVN HCMC", "days_ago": 10},
    {"description": "Mua áo mùa đông", "amount": 450000, "transaction_type": "expense", "category_name": "Mua sắm", "merchant_name": "Uniqlo", "days_ago": 7},
    {"description": "Xem phim cuối tuần", "amount": 180000, "transaction_type": "expense", "category_name": "Giải trí", "merchant_name": "CGV Vincom", "days_ago": 3},
    {"description": "Khám tổng quát", "amount": 1200000, "transaction_type": "expense", "category_name": "Sức khỏe", "merchant_name": "Bệnh viện FV", "days_ago": 15},
]

BUDGETS = [
    {"category_name": "Ăn uống", "name": "Ngân sách ăn uống", "amount": 4000000},
    {"category_name": "Di chuyển", "name": "Ngân sách di chuyển", "amount": 1500000},
    {"category_name": "Mua sắm", "name": "Ngân sách mua sắm", "amount": 2000000},
    {"category_name": "Hóa đơn", "name": "Ngân sách hóa đơn", "amount": 1500000},
    {"category_name": "Sức khỏe", "name": "Ngân sách sức khỏe", "amount": 1000000},
    {"category_name": "Giải trí", "name": "Ngân sách giải trí", "amount": 1000000},
    {"category_name": "Học tập", "name": "Ngân sách học tập", "amount": 500000},
]

GOALS = [
    {"name": "Quỹ khẩn cấp", "target_amount": 50000000, "current_amount": 35000000, "monthly_target": 3000000, "target_date": "2025-06-01", "category": "emergency"},
    {"name": "Mua laptop mới", "target_amount": 25000000, "current_amount": 18000000, "monthly_target": 2500000, "target_date": "2025-03-01", "category": "electronics"},
    {"name": "Du lịch Đà Lạt", "target_amount": 8000000, "current_amount": 5500000, "monthly_target": 1500000, "target_date": "2025-02-15", "category": "travel"},
    {"name": "Quỹ Tết 2025", "target_amount": 15000000, "current_amount": 12000000, "monthly_target": 3000000, "target_date": "2025-01-25", "category": "tet"},
    {"name": "Học tiếng Anh IELTS", "target_amount": 12000000, "current_amount": 4000000, "monthly_target": 2000000, "target_date": "2025-06-30", "category": "education"},
    {"name": "Mua xe máy mới", "target_amount": 45000000, "current_amount": 20000000, "monthly_target": 5000000, "target_date": "2025-09-01", "category": "vehicle"},
    {"name": "Đầu tư chứng khoán", "target_amount": 30000000, "current_amount": 10000000, "monthly_target": 4000000, "target_date": "2025-12-31", "category": "investment"},
    {"name": "Tiết kiệm cưới", "target_amount": 100000000, "current_amount": 25000000, "monthly_target": 6000000, "target_date": "2026-12-01", "category": "wedding"},
    {"name": "Mua iPhone 15", "target_amount": 28000000, "current_amount": 28000000, "monthly_target": 0, "target_date": "2024-11-01", "category": "electronics", "achieved": True},
    {"name": "Khóa học Python", "target_amount": 3000000, "current_amount": 3000000, "monthly_target": 0, "target_date": "2024-10-01", "category": "education", "achieved": True},
]

RECURRING = [
    {"description": "Tiền nhà tháng", "amount": 5000000, "transaction_type": "expense", "category_name": "Hóa đơn", "recurrence_type": "monthly"},
    {"description": "Tiền điện", "amount": 800000, "transaction_type": "expense", "category_name": "Hóa đơn", "recurrence_type": "monthly"},
    {"description": "Tiền nước", "amount": 150000, "transaction_type": "expense", "category_name": "Hóa đơn", "recurrence_type": "monthly"},
    {"description": "Internet FPT", "amount": 220000, "transaction_type": "expense", "category_name": "Hóa đơn", "recurrence_type": "monthly"},
    {"description": "Spotify Premium", "amount": 59000, "transaction_type": "expense", "category_name": "Giải trí", "recurrence_type": "monthly"},
    {"description": "Netflix", "amount": 180000, "transaction_type": "expense", "category_name": "Giải trí", "recurrence_type": "monthly"},
    {"description": "Lương hàng tháng", "amount": 18000000, "transaction_type": "income", "category_name": "Lương", "recurrence_type": "monthly"},
    {"description": "Đổ xăng xe máy", "amount": 150000, "transaction_type": "expense", "category_name": "Di chuyển", "recurrence_type": "weekly"},
    {"description": "Bảo hiểm xe máy", "amount": 400000, "transaction_type": "expense", "category_name": "Di chuyển", "recurrence_type": "yearly"},
    {"description": "Gia hạn domain website", "amount": 350000, "transaction_type": "expense", "category_name": "Học tập", "recurrence_type": "yearly"},
]

# =====================================================
# API FUNCTIONS
# =====================================================

def api_post(endpoint: str, data: dict) -> Optional[dict]:
    """POST request to API"""
    try:
        response = requests.post(f"{BASE_URL}/{endpoint}", json=data, headers=HEADERS)
        if response.status_code in [200, 201]:
            return response.json()
        else:
            print(f"  ❌ Error: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        print(f"  ❌ Exception: {e}")
        return None

def api_get(endpoint: str) -> Optional[dict]:
    """GET request to API"""
    try:
        response = requests.get(f"{BASE_URL}/{endpoint}", headers=HEADERS)
        if response.status_code == 200:
            return response.json()
        return None
    except Exception as e:
        print(f"  ❌ Exception: {e}")
        return None

# =====================================================
# SEED FUNCTIONS
# =====================================================

def seed_categories() -> dict:
    """Seed categories and return name->id mapping"""
    print("\n📁 Seeding Categories...")
    category_map = {}
    
    for cat in CATEGORIES:
        result = api_post("categories", cat)
        if result and "id" in result:
            category_map[cat["name"]] = result["id"]
            print(f"  ✅ {cat['icon']} {cat['name']}")
        else:
            # Try to get existing
            existing = api_get("categories")
            if existing:
                for c in existing:
                    if c.get("name") == cat["name"]:
                        category_map[cat["name"]] = c["id"]
                        print(f"  ℹ️  {cat['icon']} {cat['name']} (already exists)")
                        break
    
    return category_map

def seed_transactions(category_map: dict):
    """Seed transactions"""
    print("\n💳 Seeding Transactions...")
    
    for txn in TRANSACTIONS:
        category_id = category_map.get(txn["category_name"])
        if not category_id:
            print(f"  ⚠️  Category not found: {txn['category_name']}")
            continue
        
        data = {
            "description": txn["description"],
            "amount": txn["amount"],
            "transaction_type": txn["transaction_type"],
            "category_id": category_id,
            "merchant_name": txn.get("merchant_name"),
            "transaction_date": get_date_str(txn["days_ago"]),
        }
        
        result = api_post("transactions", data)
        if result:
            print(f"  ✅ {txn['description'][:30]}... - {txn['amount']:,} VNĐ")

def seed_budgets(category_map: dict):
    """Seed budgets"""
    print("\n📊 Seeding Budgets...")
    
    for budget in BUDGETS:
        category_id = category_map.get(budget["category_name"])
        if not category_id:
            print(f"  ⚠️  Category not found: {budget['category_name']}")
            continue
        
        data = {
            "category_id": category_id,
            "category_name": budget["category_name"],
            "name": budget["name"],
            "amount": budget["amount"],
            "period_type": "monthly",
            "start_date": get_month_start(),
            "end_date": get_month_end(),
        }
        
        result = api_post("budgets", data)
        if result:
            print(f"  ✅ {budget['name']} - {budget['amount']:,} VNĐ")

def seed_goals():
    """Seed goals"""
    print("\n🎯 Seeding Goals...")
    
    for goal in GOALS:
        data = {
            "name": goal["name"],
            "target_amount": goal["target_amount"],
            "current_amount": goal["current_amount"],
            "monthly_target": goal.get("monthly_target", 0),
            "target_date": goal.get("target_date"),
            "category": goal.get("category"),
            "achieved": goal.get("achieved", False),
        }
        
        result = api_post("goals", data)
        if result:
            progress = int((goal["current_amount"] / goal["target_amount"]) * 100)
            status = "✅" if goal.get("achieved") else f"🔄 {progress}%"
            print(f"  {status} {goal['name']} - {goal['target_amount']:,} VNĐ")

def seed_recurring(category_map: dict):
    """Seed recurring transactions"""
    print("\n🔄 Seeding Recurring Transactions...")
    
    for rec in RECURRING:
        category_id = category_map.get(rec["category_name"])
        if not category_id:
            print(f"  ⚠️  Category not found: {rec['category_name']}")
            continue
        
        data = {
            "description": rec["description"],
            "amount": rec["amount"],
            "transaction_type": rec["transaction_type"],
            "category_id": category_id,
            "recurrence_type": rec["recurrence_type"],
            "start_date": "2024-01-01",
        }
        
        result = api_post("recurring", data)
        if result:
            print(f"  ✅ {rec['description']} - {rec['recurrence_type']}")

# =====================================================
# MAIN
# =====================================================

def main():
    print("=" * 50)
    print("🌱 FinSight Sample Data Seeder")
    print("=" * 50)
    print(f"API: {BASE_URL}")
    
    # Check API health
    try:
        response = requests.get(f"http://localhost:8002/health")
        if response.status_code != 200:
            print("❌ Budget service is not running!")
            print("   Start it with: cd services/budget && python main.py")
            return
    except:
        print("❌ Cannot connect to Budget service!")
        print("   Start it with: cd services/budget && python main.py")
        return
    
    print("✅ API connected")
    
    # Seed data
    category_map = seed_categories()
    seed_transactions(category_map)
    seed_budgets(category_map)
    seed_goals()
    seed_recurring(category_map)
    
    print("\n" + "=" * 50)
    print("✅ Sample data seeded successfully!")
    print("=" * 50)
    print("\n📝 Summary:")
    print(f"   Categories: {len(CATEGORIES)}")
    print(f"   Transactions: {len(TRANSACTIONS)}")
    print(f"   Budgets: {len(BUDGETS)}")
    print(f"   Goals: {len(GOALS)}")
    print(f"   Recurring: {len(RECURRING)}")

if __name__ == "__main__":
    main()
