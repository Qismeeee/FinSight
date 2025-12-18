"""
Advanced budget analytics endpoints
- Historical comparison (same period last month/year)
- Category average (anonymized)
- 6/12 month trends
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from typing import Optional, List, Dict, Any
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
from decimal import Decimal
import uuid

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...models.budget import Budget
from ...models.transaction import Transaction
from ...models.category import Category
from pydantic import BaseModel

router = APIRouter()


class HistoricalComparison(BaseModel):
    budget_id: uuid.UUID
    current_period: Dict[str, Any]
    previous_period: Optional[Dict[str, Any]] = None
    change_percent: Optional[float] = None
    change_amount: Optional[Decimal] = None
    comparison_type: str  # "month", "year", "custom"


class CategoryAverage(BaseModel):
    category_id: uuid.UUID
    category_name: str
    user_spending: Decimal
    average_spending: Decimal
    percentile: float  # 0-100, where user stands
    sample_size: int


class TrendData(BaseModel):
    period: str  # "YYYY-MM"
    spent: Decimal
    budget: Decimal
    percentage_used: float


@router.get("/{budget_id}/historical-comparison", response_model=HistoricalComparison)
async def get_budget_historical_comparison(
    budget_id: uuid.UUID,
    comparison_type: str = Query("month", regex="^(month|year|custom)$"),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Compare current budget performance with same period last month/year.
    
    comparison_type:
    - "month": Compare with same period last month
    - "year": Compare with same period last year
    - "custom": Compare with previous period (if exists)
    """
    # Get current budget
    budget = db.query(Budget).filter(
        Budget.id == budget_id,
        Budget.user_id == user_id
    ).first()
    
    if not budget:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Budget not found"
        )
    
    # Calculate current period spending
    date_expr = func.coalesce(
        Transaction.transaction_date,
        func.date(Transaction.posted_at),
        func.date(Transaction.created_at),
    )
    
    current_spent = db.query(func.coalesce(func.sum(Transaction.amount), Decimal("0"))).filter(
        Transaction.category_id == budget.category_id,
        Transaction.user_id == user_id,
        Transaction.transaction_type == "expense",
        date_expr >= budget.start_date,
        date_expr <= budget.end_date
    ).scalar() or Decimal("0")
    
    current_period = {
        "start_date": str(budget.start_date),
        "end_date": str(budget.end_date),
        "spent": float(current_spent),
        "budget": float(budget.amount),
        "percentage_used": float((current_spent / budget.amount * 100) if budget.amount > 0 else 0)
    }
    
    # Calculate previous period
    period_days = (budget.end_date - budget.start_date).days + 1
    
    if comparison_type == "month":
        # Same period last month
        prev_start = budget.start_date - relativedelta(months=1)
        prev_end = prev_start + timedelta(days=period_days - 1)
    elif comparison_type == "year":
        # Same period last year
        prev_start = budget.start_date - relativedelta(years=1)
        prev_end = prev_start + timedelta(days=period_days - 1)
    else:  # custom - find previous budget period
        prev_budget = db.query(Budget).filter(
            Budget.user_id == user_id,
            Budget.category_id == budget.category_id,
            Budget.id != budget_id,
            Budget.end_date < budget.start_date
        ).order_by(Budget.end_date.desc()).first()
        
        if not prev_budget:
            return HistoricalComparison(
                budget_id=budget_id,
                current_period=current_period,
                comparison_type=comparison_type
            )
        
        prev_start = prev_budget.start_date
        prev_end = prev_budget.end_date
    
    # Calculate previous period spending
    prev_spent = db.query(func.coalesce(func.sum(Transaction.amount), Decimal("0"))).filter(
        Transaction.category_id == budget.category_id,
        Transaction.user_id == user_id,
        Transaction.transaction_type == "expense",
        date_expr >= prev_start,
        date_expr <= prev_end
    ).scalar() or Decimal("0")
    
    previous_period = {
        "start_date": str(prev_start),
        "end_date": str(prev_end),
        "spent": float(prev_spent),
        "budget": float(budget.amount),  # Use same budget amount for comparison
        "percentage_used": float((prev_spent / budget.amount * 100) if budget.amount > 0 else 0)
    }
    
    # Calculate change
    change_amount = current_spent - prev_spent
    change_percent = float((change_amount / prev_spent * 100) if prev_spent > 0 else 0)
    
    return HistoricalComparison(
        budget_id=budget_id,
        current_period=current_period,
        previous_period=previous_period,
        change_percent=change_percent,
        change_amount=change_amount,
        comparison_type=comparison_type
    )


@router.get("/category-average/{category_id}", response_model=CategoryAverage)
async def get_category_average(
    category_id: uuid.UUID,
    period_months: int = Query(6, ge=1, le=12),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Compare user's spending in a category with anonymized average across all users.
    Returns percentile (0-100) showing where user stands.
    """
    # Validate category access
    category = db.query(Category).filter(
        Category.id == category_id,
        or_(
            Category.user_id == user_id,
            Category.is_system_category == True
        )
    ).first()
    
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found"
        )
    
    # Calculate date range
    end_date = date.today()
    start_date = end_date - relativedelta(months=period_months)
    
    date_expr = func.coalesce(
        Transaction.transaction_date,
        func.date(Transaction.posted_at),
        func.date(Transaction.created_at),
    )
    
    # User's spending
    user_spending = db.query(func.coalesce(func.sum(Transaction.amount), Decimal("0"))).filter(
        Transaction.category_id == category_id,
        Transaction.user_id == user_id,
        Transaction.transaction_type == "expense",
        date_expr >= start_date,
        date_expr <= end_date
    ).scalar() or Decimal("0")
    
    # Anonymized average: Calculate per-user spending, then average
    # This ensures privacy (we don't expose individual user data)
    user_totals = db.query(
        Transaction.user_id,
        func.sum(Transaction.amount).label('total')
    ).filter(
        Transaction.category_id == category_id,
        Transaction.transaction_type == "expense",
        date_expr >= start_date,
        date_expr <= end_date
    ).group_by(Transaction.user_id).subquery()
    
    avg_result = db.query(func.avg(user_totals.c.total)).scalar()
    average_spending = Decimal(str(avg_result)) if avg_result else Decimal("0")
    
    # Calculate percentile: count users with spending <= user's spending
    if average_spending > 0:
        users_below = db.query(func.count(user_totals.c.user_id)).filter(
            user_totals.c.total <= user_spending
        ).scalar() or 0
        total_users = db.query(func.count(user_totals.c.user_id)).scalar() or 1
        percentile = float((users_below / total_users * 100) if total_users > 0 else 50)
    else:
        percentile = 50.0  # Default if no data
    
    sample_size = db.query(func.count(user_totals.c.user_id)).scalar() or 0
    
    return CategoryAverage(
        category_id=category_id,
        category_name=category.name,
        user_spending=user_spending,
        average_spending=average_spending,
        percentile=percentile,
        sample_size=sample_size
    )


@router.get("/{budget_id}/trends", response_model=List[TrendData])
async def get_budget_trends(
    budget_id: uuid.UUID,
    months: int = Query(6, ge=1, le=12),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Get budget spending trends over last N months.
    Returns monthly data points showing spent vs budget.
    """
    budget = db.query(Budget).filter(
        Budget.id == budget_id,
        Budget.user_id == user_id
    ).first()
    
    if not budget:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Budget not found"
        )
    
    trends = []
    end_date = date.today()
    
    date_expr = func.coalesce(
        Transaction.transaction_date,
        func.date(Transaction.posted_at),
        func.date(Transaction.created_at),
    )
    
    for i in range(months):
        # Calculate month range
        month_start = (end_date - relativedelta(months=i)).replace(day=1)
        if i == 0:
            month_end = end_date
        else:
            month_end = (month_start + relativedelta(months=1) - timedelta(days=1))
        
        # Get spending for this month
        spent = db.query(func.coalesce(func.sum(Transaction.amount), Decimal("0"))).filter(
            Transaction.category_id == budget.category_id,
            Transaction.user_id == user_id,
            Transaction.transaction_type == "expense",
            date_expr >= month_start,
            date_expr <= month_end
        ).scalar() or Decimal("0")
        
        # Use budget amount (assuming monthly budget)
        budget_amount = budget.amount
        percentage_used = float((spent / budget_amount * 100) if budget_amount > 0 else 0)
        
        trends.append(TrendData(
            period=f"{month_start.year}-{month_start.month:02d}",
            spent=spent,
            budget=budget_amount,
            percentage_used=percentage_used
        ))
    
    # Reverse to show oldest first
    trends.reverse()
    return trends

