"""
Development-only endpoint for seeding demo data.
This endpoint is protected and should only be enabled in development.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text
from datetime import date, timedelta
from decimal import Decimal
import uuid
import os

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...models.category import Category
from ...models.transaction import Transaction
from ...models.budget import Budget
from ...models.goal import Goal

router = APIRouter()


def is_dev_mode() -> bool:
    """Check if running in development mode."""
    env = os.getenv("ENVIRONMENT", "development")
    return env.lower() in ("development", "dev", "local")


@router.post("/seed-demo-data")
async def seed_demo_data(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Seed demo data for the authenticated user.
    
    This endpoint is only available in development mode.
    It creates realistic Vietnamese financial data including:
    - 3 months of income and expense transactions
    - 2 budgets with budget items
    - 5 savings goals
    """
    if not is_dev_mode():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint is only available in development mode"
        )
    
    try:
        today = date.today()
        
        # Get system categories (is_system_category in model maps to is_system column)
        categories = db.query(Category).filter(Category.is_system_category == True).all()
        cat_map = {c.name: c.id for c in categories}
        
        # Ensure we have categories
        if not cat_map:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="No system categories found. Please initialize the database first."
            )
        
        cat_food = cat_map.get('Food & Dining')
        cat_transport = cat_map.get('Transportation')
        cat_shopping = cat_map.get('Shopping')
        cat_entertainment = cat_map.get('Entertainment')
        cat_bills = cat_map.get('Bills & Utilities')
        cat_healthcare = cat_map.get('Healthcare')
        cat_education = cat_map.get('Education')
        cat_salary = cat_map.get('Salary')
        cat_freelance = cat_map.get('Freelance')
        
        # Clean existing data for this user
        db.query(Transaction).filter(Transaction.user_id == user_id).delete()
        db.query(Budget).filter(Budget.user_id == user_id).delete()
        db.query(Goal).filter(Goal.user_id == user_id).delete()
        db.commit()
        
        transactions_created = 0
        
        # Create income transactions (3 months)
        income_transactions = [
            # December 2024
            {"desc": "Lương tháng 12/2024", "merchant": "Công ty ABC Technology", "amount": 25000000, "cat": cat_salary, "days_ago": 1},
            # November 2024
            {"desc": "Lương tháng 11/2024", "merchant": "Công ty ABC Technology", "amount": 25000000, "cat": cat_salary, "days_ago": 31},
            # October 2024
            {"desc": "Lương tháng 10/2024", "merchant": "Công ty ABC Technology", "amount": 25000000, "cat": cat_salary, "days_ago": 61},
            # Freelance
            {"desc": "Dự án thiết kế UI/UX", "merchant": "Khách hàng freelance", "amount": 8000000, "cat": cat_freelance, "days_ago": 16},
            {"desc": "Tư vấn IT cho doanh nghiệp", "merchant": "StartupXYZ", "amount": 5000000, "cat": cat_freelance, "days_ago": 5},
        ]
        
        for tx in income_transactions:
            db.add(Transaction(
                user_id=user_id,
                category_id=tx["cat"],
                description=tx["desc"],
                merchant_name=tx["merchant"],
                amount=Decimal(str(tx["amount"])),
                transaction_type="income",
                posted_at=today - timedelta(days=tx["days_ago"]),
                transaction_date=today - timedelta(days=tx["days_ago"]),
                category_source="manual"
            ))
            transactions_created += 1
        
        # Create expense transactions
        expense_transactions = [
            # Food & Dining
            {"desc": "Cơm trưa văn phòng", "merchant": "Cơm Tấm Sài Gòn", "amount": 55000, "cat": cat_food, "days_ago": 1},
            {"desc": "Cà phê sáng", "merchant": "Highlands Coffee", "amount": 75000, "cat": cat_food, "days_ago": 1},
            {"desc": "Bún bò Huế", "merchant": "Bún Bò Huế O Xuân", "amount": 65000, "cat": cat_food, "days_ago": 2},
            {"desc": "Grab Food - Pizza", "merchant": "Pizza 4Ps", "amount": 385000, "cat": cat_food, "days_ago": 3},
            {"desc": "Phở sáng", "merchant": "Phở Thìn", "amount": 75000, "cat": cat_food, "days_ago": 4},
            {"desc": "Bánh mì sáng", "merchant": "Bánh Mì Huynh Hoa", "amount": 55000, "cat": cat_food, "days_ago": 5},
            {"desc": "Trà sữa chiều", "merchant": "Phúc Long", "amount": 65000, "cat": cat_food, "days_ago": 7},
            {"desc": "Ăn tối cuối tuần", "merchant": "Nhà hàng Cục Gạch", "amount": 750000, "cat": cat_food, "days_ago": 8},
            {"desc": "Siêu thị thực phẩm", "merchant": "VinMart", "amount": 1250000, "cat": cat_food, "days_ago": 10},
            {"desc": "Bữa tối gia đình", "merchant": "Nhà hàng Mặn Mà", "amount": 1500000, "cat": cat_food, "days_ago": 15},
            
            # Transportation
            {"desc": "Grab đi làm", "merchant": "Grab", "amount": 85000, "cat": cat_transport, "days_ago": 1},
            {"desc": "Đổ xăng xe máy", "merchant": "Petrolimex", "amount": 150000, "cat": cat_transport, "days_ago": 3},
            {"desc": "Grab về nhà", "merchant": "Grab", "amount": 95000, "cat": cat_transport, "days_ago": 5},
            {"desc": "Be - đi meeting", "merchant": "Be", "amount": 75000, "cat": cat_transport, "days_ago": 7},
            {"desc": "Gửi xe tháng", "merchant": "Chung cư Sunrise", "amount": 500000, "cat": cat_transport, "days_ago": 25},
            
            # Shopping
            {"desc": "Quần áo mùa đông", "merchant": "Uniqlo Vincom", "amount": 1850000, "cat": cat_shopping, "days_ago": 8},
            {"desc": "Phụ kiện điện thoại", "merchant": "CellphoneS", "amount": 450000, "cat": cat_shopping, "days_ago": 12},
            {"desc": "Đồ dùng nhà bếp", "merchant": "IKEA", "amount": 2350000, "cat": cat_shopping, "days_ago": 18},
            {"desc": "Sách - Tiki", "merchant": "Tiki", "amount": 285000, "cat": cat_shopping, "days_ago": 22},
            
            # Entertainment
            {"desc": "Xem phim CGV", "merchant": "CGV Vincom", "amount": 220000, "cat": cat_entertainment, "days_ago": 6},
            {"desc": "Netflix tháng 12", "merchant": "Netflix", "amount": 260000, "cat": cat_entertainment, "days_ago": 28},
            {"desc": "Spotify Premium", "merchant": "Spotify", "amount": 59000, "cat": cat_entertainment, "days_ago": 28},
            {"desc": "Game Steam", "merchant": "Steam", "amount": 450000, "cat": cat_entertainment, "days_ago": 15},
            
            # Bills & Utilities
            {"desc": "Tiền điện tháng 11", "merchant": "EVN HCMC", "amount": 850000, "cat": cat_bills, "days_ago": 5},
            {"desc": "Tiền nước tháng 11", "merchant": "Sawaco", "amount": 180000, "cat": cat_bills, "days_ago": 5},
            {"desc": "Internet FPT tháng 12", "merchant": "FPT Telecom", "amount": 220000, "cat": cat_bills, "days_ago": 2},
            {"desc": "Điện thoại Viettel", "merchant": "Viettel", "amount": 150000, "cat": cat_bills, "days_ago": 10},
            {"desc": "Tiền thuê nhà tháng 12", "merchant": "Chủ nhà", "amount": 8500000, "cat": cat_bills, "days_ago": 1},
            
            # Healthcare
            {"desc": "Khám tổng quát", "merchant": "Bệnh viện Đại học Y Dược", "amount": 1500000, "cat": cat_healthcare, "days_ago": 20},
            {"desc": "Thuốc vitamin", "merchant": "Pharmacity", "amount": 350000, "cat": cat_healthcare, "days_ago": 15},
            
            # Education
            {"desc": "Khóa học Udemy - AWS", "merchant": "Udemy", "amount": 299000, "cat": cat_education, "days_ago": 18},
            {"desc": "Sách chuyên ngành", "merchant": "Fahasa", "amount": 450000, "cat": cat_education, "days_ago": 22},
            
            # Previous months (for trends)
            {"desc": "Ăn uống tháng 11", "merchant": "Các quán ăn", "amount": 4500000, "cat": cat_food, "days_ago": 45},
            {"desc": "Di chuyển tháng 11", "merchant": "Grab/Be", "amount": 1200000, "cat": cat_transport, "days_ago": 45},
            {"desc": "Mua sắm tháng 11", "merchant": "Các cửa hàng", "amount": 3500000, "cat": cat_shopping, "days_ago": 40},
            {"desc": "Hóa đơn tháng 11", "merchant": "EVN/FPT", "amount": 9500000, "cat": cat_bills, "days_ago": 35},
            {"desc": "Ăn uống tháng 10", "merchant": "Các quán ăn", "amount": 4200000, "cat": cat_food, "days_ago": 75},
            {"desc": "Di chuyển tháng 10", "merchant": "Grab/Be", "amount": 1100000, "cat": cat_transport, "days_ago": 75},
        ]
        
        for tx in expense_transactions:
            if tx["cat"]:
                db.add(Transaction(
                    user_id=user_id,
                    category_id=tx["cat"],
                    description=tx["desc"],
                    merchant_name=tx["merchant"],
                    amount=Decimal(str(tx["amount"])),
                    transaction_type="expense",
                    posted_at=today - timedelta(days=tx["days_ago"]),
                    transaction_date=today - timedelta(days=tx["days_ago"]),
                    category_source="manual"
                ))
                transactions_created += 1
        
        db.commit()
        
        # Create budgets (requires category_id)
        current_month_start = today.replace(day=1)
        current_month_end = (current_month_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        
        budgets_created = 0
        if cat_food:
            budget_food = Budget(
                user_id=user_id,
                category_id=cat_food,
                name="Ngân sách ăn uống tháng 12",
                description="Ngân sách chi tiêu ăn uống",
                period_type="monthly",
                start_date=current_month_start,
                end_date=current_month_end,
                amount=Decimal("5000000"),
                status="active"
            )
            db.add(budget_food)
            budgets_created += 1
        
        if cat_transport:
            budget_transport = Budget(
                user_id=user_id,
                category_id=cat_transport,
                name="Ngân sách di chuyển tháng 12",
                description="Ngân sách chi tiêu di chuyển",
                period_type="monthly",
                start_date=current_month_start,
                end_date=current_month_end,
                amount=Decimal("2000000"),
                status="active"
            )
            db.add(budget_transport)
            budgets_created += 1
        
        if cat_shopping:
            budget_shopping = Budget(
                user_id=user_id,
                category_id=cat_shopping,
                name="Ngân sách mua sắm tháng 12",
                description="Ngân sách chi tiêu mua sắm",
                period_type="monthly",
                start_date=current_month_start,
                end_date=current_month_end,
                amount=Decimal("3000000"),
                status="active"
            )
            db.add(budget_shopping)
            budgets_created += 1
        
        db.commit()
        
        # Create goals
        goals = [
            Goal(user_id=user_id, name="Mua MacBook Pro M3", target_amount=45000000, current_amount=28000000, monthly_target=4500000, target_date=date(2025, 4, 1), category="electronics", achieved=False),
            Goal(user_id=user_id, name="Du lịch Đà Nẵng hè 2025", target_amount=15000000, current_amount=8500000, monthly_target=2000000, target_date=date(2025, 6, 15), category="travel", achieved=False),
            Goal(user_id=user_id, name="Quỹ khẩn cấp 6 tháng", target_amount=90000000, current_amount=45000000, monthly_target=5000000, target_date=date(2025, 12, 31), category="emergency", achieved=False),
            Goal(user_id=user_id, name="Học phí khóa AWS", target_amount=8000000, current_amount=8000000, monthly_target=0, target_date=date(2024, 11, 30), category="education", achieved=True),
            Goal(user_id=user_id, name="Tiết kiệm Tết 2025", target_amount=20000000, current_amount=12000000, monthly_target=4000000, target_date=date(2025, 1, 25), category="holiday", achieved=False),
        ]
        
        for goal in goals:
            db.add(goal)
        
        db.commit()
        
        return {
            "status": "success",
            "message": "Demo data seeded successfully",
            "user_id": user_id,
            "data_created": {
                "transactions": transactions_created,
                "budgets": budgets_created,
                "goals": len(goals)
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to seed demo data: {str(e)}"
        )


@router.post("/seed-bulk-demo-data")
async def seed_bulk_demo_data(
    db: Session = Depends(get_database)
):
    """
    Seed demo data for multiple predefined test users.
    
    This is an admin-only endpoint for populating test data.
    Creates data for 5 test users with varied financial profiles.
    """
    if not is_dev_mode():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint is only available in development mode"
        )
    
    test_users = [
        {"id": "00000000-0000-0000-0000-000000000001", "profile": "high_income"},
        {"id": "00000000-0000-0000-0000-000000000002", "profile": "moderate_income"},
        {"id": "00000000-0000-0000-0000-000000000003", "profile": "student"},
        {"id": "00000000-0000-0000-0000-000000000004", "profile": "family"},
        {"id": "00000000-0000-0000-0000-000000000005", "profile": "saver"},
    ]
    
    results = []
    today = date.today()
    
    categories = db.query(Category).filter(Category.is_system_category == True).all()
    cat_map = {c.name: c.id for c in categories}
    
    if not cat_map:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No system categories found."
        )
    
    for test_user in test_users:
        user_id = test_user["id"]
        profile = test_user["profile"]
        
        try:
            db.query(Transaction).filter(Transaction.user_id == user_id).delete()
            db.query(Budget).filter(Budget.user_id == user_id).delete()
            db.query(Goal).filter(Goal.user_id == user_id).delete()
            db.commit()
            
            income_multiplier = {
                "high_income": 2.0,
                "moderate_income": 1.0,
                "student": 0.4,
                "family": 1.5,
                "saver": 1.0,
            }.get(profile, 1.0)
            
            expense_multiplier = {
                "high_income": 1.5,
                "moderate_income": 0.8,
                "student": 0.3,
                "family": 1.2,
                "saver": 0.5,
            }.get(profile, 1.0)
            
            base_salary = 25000000
            salary = int(base_salary * income_multiplier)
            
            db.add(Transaction(
                user_id=user_id,
                category_id=cat_map.get('Salary'),
                description=f"Lương tháng {today.month}",
                merchant_name="Công ty",
                amount=Decimal(str(salary)),
                transaction_type="income",
                posted_at=today - timedelta(days=1),
                transaction_date=today - timedelta(days=1),
                category_source="manual"
            ))
            
            expenses = [
                {"desc": "Ăn uống", "cat": "Food & Dining", "base": 3500000},
                {"desc": "Di chuyển", "cat": "Transportation", "base": 800000},
                {"desc": "Mua sắm", "cat": "Shopping", "base": 2000000},
                {"desc": "Hóa đơn", "cat": "Bills & Utilities", "base": 9000000},
                {"desc": "Giải trí", "cat": "Entertainment", "base": 500000},
            ]
            
            tx_count = 1
            for exp in expenses:
                amount = int(exp["base"] * expense_multiplier)
                if cat_map.get(exp["cat"]):
                    db.add(Transaction(
                        user_id=user_id,
                        category_id=cat_map.get(exp["cat"]),
                        description=exp["desc"],
                        merchant_name="Các cửa hàng",
                        amount=Decimal(str(amount)),
                        transaction_type="expense",
                        posted_at=today - timedelta(days=5),
                        transaction_date=today - timedelta(days=5),
                        category_source="manual"
                    ))
                    tx_count += 1
            
            db.add(Goal(
                user_id=user_id,
                name="Tiết kiệm năm 2025",
                target_amount=int(salary * 6),
                current_amount=int(salary * 2),
                monthly_target=int(salary * 0.2),
                target_date=date(2025, 12, 31),
                category="savings",
                achieved=False
            ))
            
            db.commit()
            
            results.append({
                "user_id": user_id,
                "profile": profile,
                "status": "success",
                "transactions": tx_count,
                "goals": 1
            })
            
        except Exception as e:
            db.rollback()
            results.append({
                "user_id": user_id,
                "profile": profile,
                "status": "failed",
                "error": str(e)
            })
    
    return {
        "status": "success",
        "message": "Bulk demo data seeded",
        "results": results
    }


@router.delete("/clear-demo-data")
async def clear_demo_data(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Clear all demo data for the authenticated user.
    
    This endpoint is only available in development mode.
    """
    if not is_dev_mode():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint is only available in development mode"
        )
    
    try:
        tx_count = db.query(Transaction).filter(Transaction.user_id == user_id).delete()
        budget_count = db.query(Budget).filter(Budget.user_id == user_id).delete()
        goal_count = db.query(Goal).filter(Goal.user_id == user_id).delete()
        db.commit()
        
        return {
            "status": "success",
            "message": "Demo data cleared successfully",
            "user_id": user_id,
            "data_deleted": {
                "transactions": tx_count,
                "budgets": budget_count,
                "goals": goal_count
            }
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to clear demo data: {str(e)}"
        )
