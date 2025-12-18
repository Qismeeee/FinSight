"""
Internal API Endpoints for Cross-Service Communication
=======================================================
These endpoints are for internal service-to-service communication only.
They are NOT exposed to the public API and should only be called by:
- Report Service (for analytics/NL2SQL data)
- Fin-Ed Service (for budget context in AI responses)
- Orchestrator (for aggregation)

Authentication: These endpoints use internal API key authentication,
not user JWT tokens, since the calling service already authenticated the user.
"""
from fastapi import APIRouter, Depends, HTTPException, Header, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import Optional, List
from datetime import datetime, timedelta
from decimal import Decimal
import os

from ...core.database import get_database
from ...models.transaction import Transaction
from ...models.budget import Budget
from ...models.category import Category
from ...models.goal import Goal

router = APIRouter()

# Internal API key for service-to-service auth
INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY", "internal-dev-key-change-in-prod")


def verify_internal_api_key(x_internal_api_key: str = Header(None, alias="X-Internal-API-Key")):
    """Verify internal API key for service-to-service calls."""
    if not x_internal_api_key or x_internal_api_key != INTERNAL_API_KEY:
        raise HTTPException(status_code=403, detail="Invalid internal API key")
    return True


@router.get("/users/{user_id}/aggregates")
async def get_user_aggregates(
    user_id: str,
    time_range: str = Query("month", regex="^(day|week|month|year)$"),
    db: Session = Depends(get_database),
    _: bool = Depends(verify_internal_api_key)
):
    """
    Get aggregated financial data for a user.
    Used by: Fin-Ed service for AI context, Report service for analytics.
    
    Returns:
        - monthly_income: Total income this period
        - monthly_expense: Total expenses this period
        - avg_daily_expense: Average daily spending
        - top_categories: Top 5 spending categories with amounts
        - budget_status: Active budget utilization
        - savings_rate: Percentage of income saved
    """
    # Calculate date range
    now = datetime.utcnow()
    if time_range == "day":
        start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif time_range == "week":
        start_date = now - timedelta(days=7)
    elif time_range == "year":
        start_date = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    else:  # month (default)
        start_date = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    # Get income total
    income_result = db.query(func.sum(Transaction.amount)).filter(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "income",
        Transaction.posted_at >= start_date
    ).scalar() or Decimal("0")
    
    # Get expense total
    expense_result = db.query(func.sum(Transaction.amount)).filter(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "expense",
        Transaction.posted_at >= start_date
    ).scalar() or Decimal("0")
    
    # Calculate days in period for daily average
    days_in_period = max(1, (now - start_date).days)
    avg_daily_expense = float(expense_result) / days_in_period
    
    # Get top spending categories
    top_categories_query = db.query(
        Category.name,
        Category.icon,
        Category.color,
        func.sum(Transaction.amount).label("total")
    ).join(
        Transaction, Transaction.category_id == Category.id
    ).filter(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "expense",
        Transaction.posted_at >= start_date
    ).group_by(
        Category.id, Category.name, Category.icon, Category.color
    ).order_by(
        desc("total")
    ).limit(5).all()
    
    top_categories = [
        {
            "name": cat.name,
            "icon": cat.icon,
            "color": cat.color,
            "amount": float(cat.total),
            "percentage": float(cat.total / expense_result * 100) if expense_result > 0 else 0
        }
        for cat in top_categories_query
    ]
    
    # Get budget status
    active_budgets = db.query(Budget).filter(
        Budget.user_id == user_id,
        Budget.status == "active",
        Budget.start_date <= now.date(),
        Budget.end_date >= now.date()
    ).all()
    
    budget_status = []
    for budget in active_budgets:
        spent = db.query(func.sum(Transaction.amount)).filter(
            Transaction.user_id == user_id,
            Transaction.category_id == budget.category_id,
            Transaction.transaction_type == "expense",
            Transaction.posted_at >= budget.start_date,
            Transaction.posted_at <= budget.end_date
        ).scalar() or Decimal("0")
        
        budget_status.append({
            "name": budget.name,
            "budgeted": float(budget.amount),
            "spent": float(spent),
            "remaining": float(budget.amount - spent),
            "utilization_percent": float(spent / budget.amount * 100) if budget.amount > 0 else 0
        })
    
    # Calculate savings rate
    savings_rate = 0.0
    if income_result > 0:
        savings_rate = float((income_result - expense_result) / income_result * 100)
    
    return {
        "user_id": user_id,
        "time_range": time_range,
        "period_start": start_date.isoformat(),
        "period_end": now.isoformat(),
        "monthly_income": float(income_result),
        "monthly_expense": float(expense_result),
        "net_savings": float(income_result - expense_result),
        "avg_daily_expense": round(avg_daily_expense, 2),
        "savings_rate": round(savings_rate, 1),
        "top_categories": top_categories,
        "budget_status": budget_status,
        "transaction_count": db.query(func.count(Transaction.id)).filter(
            Transaction.user_id == user_id,
            Transaction.posted_at >= start_date
        ).scalar() or 0
    }


@router.get("/users/{user_id}/transactions")
async def get_user_transactions(
    user_id: str,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    time_range: str = Query("month", regex="^(day|week|month|year|all)$"),
    transaction_type: Optional[str] = Query(None, regex="^(income|expense|transfer)$"),
    category_id: Optional[str] = None,
    db: Session = Depends(get_database),
    _: bool = Depends(verify_internal_api_key)
):
    """
    Get transactions for a user with filtering.
    Used by: Report service for NL2SQL, Fin-Ed for context.
    
    Returns list of transactions with category information.
    """
    # Build base query
    query = db.query(Transaction).filter(Transaction.user_id == user_id)
    
    # Apply time range filter
    now = datetime.utcnow()
    if time_range != "all":
        if time_range == "day":
            start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif time_range == "week":
            start_date = now - timedelta(days=7)
        elif time_range == "year":
            start_date = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        else:  # month
            start_date = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        query = query.filter(Transaction.posted_at >= start_date)
    
    # Apply type filter
    if transaction_type:
        query = query.filter(Transaction.transaction_type == transaction_type)
    
    # Apply category filter
    if category_id:
        query = query.filter(Transaction.category_id == category_id)
    
    # Get total count
    total_count = query.count()
    
    # Get transactions with pagination
    transactions = query.order_by(
        desc(Transaction.posted_at)
    ).offset(offset).limit(limit).all()
    
    # Load category names
    category_map = {}
    category_ids = [t.category_id for t in transactions if t.category_id]
    if category_ids:
        categories = db.query(Category).filter(Category.id.in_(category_ids)).all()
        category_map = {str(c.id): {"name": c.name, "icon": c.icon, "color": c.color} for c in categories}
    
    return {
        "user_id": user_id,
        "total_count": total_count,
        "limit": limit,
        "offset": offset,
        "transactions": [
            {
                "id": str(t.id),
                "description": t.description,
                "merchant_name": t.merchant_name,
                "amount": float(t.amount),
                "transaction_type": t.transaction_type,
                "posted_at": t.posted_at.isoformat() if t.posted_at else None,
                "category_id": str(t.category_id) if t.category_id else None,
                "category": category_map.get(str(t.category_id)) if t.category_id else None,
                "tags": t.tags or [],
                "notes": t.notes,
                "is_recurring": t.is_recurring
            }
            for t in transactions
        ]
    }


@router.get("/users/{user_id}/goals")
async def get_user_goals(
    user_id: str,
    include_achieved: bool = Query(False),
    db: Session = Depends(get_database),
    _: bool = Depends(verify_internal_api_key)
):
    """
    Get financial goals for a user.
    Used by: Report service for goal progress reports.
    """
    query = db.query(Goal).filter(Goal.user_id == user_id)
    
    if not include_achieved:
        query = query.filter(Goal.achieved == False)
    
    goals = query.order_by(Goal.target_date).all()
    
    return {
        "user_id": user_id,
        "goals": [
            {
                "id": str(g.id),
                "name": g.name,
                "target_amount": float(g.target_amount),
                "current_amount": float(g.current_amount),
                "progress_percent": float(g.current_amount / g.target_amount * 100) if g.target_amount > 0 else 0,
                "monthly_target": float(g.monthly_target) if g.monthly_target else None,
                "target_date": g.target_date.isoformat() if g.target_date else None,
                "category": g.category,
                "achieved": g.achieved,
                "created_at": g.created_at.isoformat() if g.created_at else None
            }
            for g in goals
        ]
    }


@router.get("/users/{user_id}/budgets")
async def get_user_budgets(
    user_id: str,
    status: Optional[str] = Query(None, regex="^(active|paused|completed|archived)$"),
    db: Session = Depends(get_database),
    _: bool = Depends(verify_internal_api_key)
):
    """
    Get budgets for a user with spending progress.
    Used by: Report service for budget vs actual reports.
    """
    query = db.query(Budget).filter(Budget.user_id == user_id)
    
    if status:
        query = query.filter(Budget.status == status)
    
    budgets = query.all()
    
    result = []
    for budget in budgets:
        # Calculate spent amount
        spent = db.query(func.sum(Transaction.amount)).filter(
            Transaction.user_id == user_id,
            Transaction.category_id == budget.category_id,
            Transaction.transaction_type == "expense",
            Transaction.posted_at >= budget.start_date,
            Transaction.posted_at <= budget.end_date
        ).scalar() or Decimal("0")
        
        # Get category name
        category = db.query(Category).filter(Category.id == budget.category_id).first()
        
        result.append({
            "id": str(budget.id),
            "name": budget.name,
            "category_id": str(budget.category_id),
            "category_name": category.name if category else None,
            "amount": float(budget.amount),
            "spent": float(spent),
            "remaining": float(budget.amount - spent),
            "utilization_percent": float(spent / budget.amount * 100) if budget.amount > 0 else 0,
            "period_type": budget.period_type,
            "start_date": budget.start_date.isoformat() if budget.start_date else None,
            "end_date": budget.end_date.isoformat() if budget.end_date else None,
            "status": budget.status,
            "alert_threshold": float(budget.alert_threshold) if budget.alert_threshold else 0.8
        })
    
    return {
        "user_id": user_id,
        "budgets": result
    }


@router.get("/categories")
async def get_all_categories(
    include_user_categories: bool = Query(False),
    user_id: Optional[str] = None,
    db: Session = Depends(get_database),
    _: bool = Depends(verify_internal_api_key)
):
    """
    Get all system categories (and optionally user categories).
    Used by: Report service for NL2SQL schema, Fin-Ed for categorization context.
    """
    query = db.query(Category)
    
    if include_user_categories and user_id:
        query = query.filter(
            (Category.is_system == True) | (Category.user_id == user_id)
        )
    else:
        query = query.filter(Category.is_system == True)
    
    categories = query.filter(Category.is_active == True).all()
    
    return {
        "categories": [
            {
                "id": str(c.id),
                "name": c.name,
                "category_type": c.category_type,
                "icon": c.icon,
                "color": c.color,
                "is_system": c.is_system,
                "parent_category_id": str(c.parent_category_id) if c.parent_category_id else None
            }
            for c in categories
        ]
    }


@router.get("/analytics/spending-by-category")
async def get_spending_by_category(
    user_id: str,
    start_date: str = Query(..., description="ISO format date YYYY-MM-DD"),
    end_date: str = Query(..., description="ISO format date YYYY-MM-DD"),
    db: Session = Depends(get_database),
    _: bool = Depends(verify_internal_api_key)
):
    """
    Get spending aggregated by category for a date range.
    Used by: Report service for spending analysis reports.
    """
    try:
        start = datetime.fromisoformat(start_date)
        end = datetime.fromisoformat(end_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")
    
    results = db.query(
        Category.id,
        Category.name,
        Category.icon,
        Category.color,
        func.sum(Transaction.amount).label("total"),
        func.count(Transaction.id).label("count")
    ).join(
        Transaction, Transaction.category_id == Category.id
    ).filter(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "expense",
        Transaction.posted_at >= start,
        Transaction.posted_at <= end
    ).group_by(
        Category.id, Category.name, Category.icon, Category.color
    ).order_by(
        desc("total")
    ).all()
    
    total_spending = sum(r.total for r in results) if results else Decimal("0")
    
    return {
        "user_id": user_id,
        "start_date": start_date,
        "end_date": end_date,
        "total_spending": float(total_spending),
        "categories": [
            {
                "category_id": str(r.id),
                "category_name": r.name,
                "icon": r.icon,
                "color": r.color,
                "amount": float(r.total),
                "transaction_count": r.count,
                "percentage": float(r.total / total_spending * 100) if total_spending > 0 else 0
            }
            for r in results
        ]
    }
