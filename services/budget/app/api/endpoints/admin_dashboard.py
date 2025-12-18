"""
Admin Dashboard API Endpoints
=============================
Real APIs for admin panel with database queries.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import Optional
import time

from ...core.database import get_database

router = APIRouter(prefix="", tags=["admin"])


@router.get("/admin/user-stats")
def get_user_stats(db: Session = Depends(get_database)):
    """Get real user statistics from auth.users table."""
    total_users = db.execute(
        text("SELECT COUNT(*) FROM auth.users WHERE is_active = true")
    ).scalar() or 0
    
    new_this_week = db.execute(text("""
        SELECT COUNT(*) FROM auth.users
        WHERE created_at >= (CURRENT_DATE - interval '7 days') AND is_active = true
    """)).scalar() or 0
    
    active_today = db.execute(text("""
        SELECT COUNT(DISTINCT user_id) FROM budget.transactions
        WHERE posted_at::date = CURRENT_DATE
    """)).scalar() or 0
    
    avg_transactions = db.execute(text("""
        SELECT COALESCE(AVG(tx_count), 0) FROM (
            SELECT user_id, COUNT(*) AS tx_count FROM budget.transactions GROUP BY user_id
        ) t
    """)).scalar() or 0
    
    return {
        "totalUsers": int(total_users),
        "activeToday": int(active_today),
        "newThisWeek": int(new_this_week),
        "avgTransactionsPerUser": round(float(avg_transactions), 1)
    }


@router.get("/admin/recent-users")
def get_recent_users(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_database)
):
    """Get list of recently registered users."""
    rows = db.execute(text("""
        SELECT id, email, first_name, last_name, created_at, is_active, role
        FROM auth.users
        ORDER BY created_at DESC
        LIMIT :limit
    """), {"limit": limit}).fetchall()
    
    return [
        {
            "id": str(r[0]),
            "email": r[1],
            "name": f"{r[2] or ''} {r[3] or ''}".strip() or r[1].split('@')[0],
            "createdAt": r[4].isoformat() if r[4] else None,
            "status": "active" if r[5] else "inactive",
            "role": r[6] or "user"
        }
        for r in rows
    ]


@router.get("/admin/service-health")
def get_service_health(db: Session = Depends(get_database)):
    """Get health status of services."""
    services = []
    
    # Check PostgreSQL
    try:
        start = time.time()
        db.execute(text("SELECT 1"))
        response_time = int((time.time() - start) * 1000)
        services.append({
            "name": "PostgreSQL",
            "status": "healthy",
            "responseTime": response_time,
            "lastCheck": "Just now"
        })
    except Exception:
        services.append({
            "name": "PostgreSQL",
            "status": "unhealthy",
            "responseTime": 0,
            "lastCheck": "Just now"
        })
    
    # Add Budget API as healthy (since we're running)
    services.append({
        "name": "Budget API",
        "status": "healthy",
        "responseTime": 5,
        "lastCheck": "Just now"
    })
    
    return services


@router.get("/admin/system-analytics")
def get_system_analytics(db: Session = Depends(get_database)):
    """Get system metrics."""
    row = db.execute(text("""
        SELECT
            pg_size_pretty(pg_database_size(current_database())) AS db_size,
            pg_size_pretty(pg_total_relation_size('budget.transactions')) AS tx_table_size,
            (SELECT COUNT(*) FROM budget.transactions) AS total_transactions,
            (SELECT COUNT(*) FROM budget.budgets) AS total_budgets,
            (SELECT COUNT(*) FROM budget.goals) AS total_goals
    """)).fetchone()
    
    return {
        "databaseSize": row[0] if row else "N/A",
        "transactionsTableSize": row[1] if row else "N/A",
        "totalTransactions": row[2] if row else 0,
        "totalBudgets": row[3] if row else 0,
        "totalGoals": row[4] if row else 0
    }


@router.get("/admin/transactions")
def get_all_transactions(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    user_id: Optional[str] = Query(None),
    category_id: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_database)
):
    """Super-admin endpoint to view ALL transactions across all users."""
    # Build dynamic query
    where_clauses = []
    params = {"skip": skip, "limit": limit}
    
    if user_id:
        where_clauses.append("t.user_id = :user_id")
        params["user_id"] = user_id
    if category_id:
        where_clauses.append("t.category_id = :category_id")
        params["category_id"] = category_id
    if start_date:
        where_clauses.append("t.posted_at >= :start_date")
        params["start_date"] = start_date
    if end_date:
        where_clauses.append("t.posted_at <= :end_date")
        params["end_date"] = end_date
    if search:
        where_clauses.append("(t.description ILIKE :search OR t.merchant_name ILIKE :search)")
        params["search"] = f"%{search}%"
    
    where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"
    
    # Get total count
    count_sql = f"SELECT COUNT(*) FROM budget.transactions t WHERE {where_sql}"
    total = db.execute(text(count_sql), params).scalar() or 0
    
    # Get transactions with user email
    query_sql = f"""
        SELECT t.id, t.user_id, u.email as user_email, t.amount, t.transaction_type,
               t.description, t.posted_at, c.name as category_name, t.merchant_name
        FROM budget.transactions t
        LEFT JOIN auth.users u ON t.user_id::text = u.id::text
        LEFT JOIN budget.categories c ON t.category_id = c.id
        WHERE {where_sql}
        ORDER BY t.posted_at DESC
        OFFSET :skip LIMIT :limit
    """
    rows = db.execute(text(query_sql), params).fetchall()
    
    transactions = [
        {
            "id": str(r[0]),
            "userId": str(r[1]),
            "userEmail": r[2] or "Unknown",
            "amount": float(r[3]),
            "transactionType": r[4],
            "description": r[5],
            "postedAt": r[6].isoformat() if r[6] else None,
            "categoryName": r[7] or "Uncategorized",
            "merchantName": r[8]
        }
        for r in rows
    ]
    
    return {
        "transactions": transactions,
        "total": total,
        "skip": skip,
        "limit": limit
    }
