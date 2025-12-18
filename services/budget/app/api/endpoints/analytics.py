from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import and_, func, desc
from typing import List
from datetime import datetime, date, timedelta
import uuid

from ...core.database import get_database
from ...models.budget import Budget
from ...models.transaction import Transaction
from ...schemas.budget import SpendingAnalysis, TopMerchant, DailySpending

router = APIRouter()


@router.get("/{budget_id}/spending", response_model=SpendingAnalysis)
async def get_spending_analysis(
    budget_id: uuid.UUID,
    period: str = "current",  # current, previous, year_to_date
    db: Session = Depends(get_database)
):
    """Get spending analysis for budget"""
    budget = db.query(Budget).filter(Budget.id == budget_id).first()
    
    if not budget:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Budget not found"
        )
    
    # Determine period dates
    today = date.today()
    
    if period == "current":
        if budget.period_type.value == "monthly":
            period_start = today.replace(day=1)
            if today.month == 12:
                period_end = today.replace(year=today.year + 1, month=1, day=1)
            else:
                period_end = today.replace(month=today.month + 1, day=1)
        elif budget.period_type.value == "weekly":
            days_since_monday = today.weekday()
            period_start = today - timedelta(days=days_since_monday)
            period_end = period_start + timedelta(days=7)
        else:  # yearly
            period_start = today.replace(month=1, day=1)
            period_end = today.replace(year=today.year + 1, month=1, day=1)
    
    elif period == "previous":
        if budget.period_type.value == "monthly":
            if today.month == 1:
                period_start = today.replace(year=today.year - 1, month=12, day=1)
                period_end = today.replace(day=1)
            else:
                period_start = today.replace(month=today.month - 1, day=1)
                period_end = today.replace(day=1)
        elif budget.period_type.value == "weekly":
            days_since_monday = today.weekday()
            current_week_start = today - timedelta(days=days_since_monday)
            period_start = current_week_start - timedelta(days=7)
            period_end = current_week_start
        else:  # yearly
            period_start = today.replace(year=today.year - 1, month=1, day=1)
            period_end = today.replace(month=1, day=1)
    
    elif period == "year_to_date":
        period_start = today.replace(month=1, day=1)
        period_end = today + timedelta(days=1)
    
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid period. Must be 'current', 'previous', or 'year_to_date'"
        )
    
    # Get transactions in period
    transactions = db.query(Transaction).filter(
        and_(
            Transaction.category_id == budget.category_id,
            Transaction.transaction_date >= period_start,
            Transaction.transaction_date < period_end
        )
    ).all()
    
    # Calculate basic metrics
    total_spent = sum(float(t.amount) for t in transactions)
    transaction_count = len(transactions)
    average_transaction = total_spent / transaction_count if transaction_count > 0 else 0
    
    # Calculate top merchants
    merchant_spending = {}
    merchant_counts = {}
    
    for transaction in transactions:
        merchant = transaction.merchant_name or "Unknown"
        amount = float(transaction.amount)
        
        if merchant in merchant_spending:
            merchant_spending[merchant] += amount
            merchant_counts[merchant] += 1
        else:
            merchant_spending[merchant] = amount
            merchant_counts[merchant] = 1
    
    top_merchants = [
        TopMerchant(
            merchant_name=merchant,
            amount=amount,
            transaction_count=merchant_counts[merchant]
        )
        for merchant, amount in sorted(
            merchant_spending.items(), 
            key=lambda x: x[1], 
            reverse=True
        )[:5]  # Top 5 merchants
    ]
    
    # Calculate daily spending
    daily_spending_dict = {}
    current_date = period_start
    
    # Initialize all days with 0
    while current_date < period_end:
        daily_spending_dict[current_date] = 0
        current_date += timedelta(days=1)
    
    # Add actual spending
    for transaction in transactions:
        transaction_date = transaction.transaction_date
        if transaction_date in daily_spending_dict:
            daily_spending_dict[transaction_date] += float(transaction.amount)
    
    daily_spending = [
        DailySpending(date=date_key, amount=amount)
        for date_key, amount in sorted(daily_spending_dict.items())
    ]
    
    return SpendingAnalysis(
        budget_id=budget_id,
        period=period,
        total_spent=total_spent,
        average_transaction=round(average_transaction, 2),
        transaction_count=transaction_count,
        top_merchants=top_merchants,
        daily_spending=daily_spending
    )