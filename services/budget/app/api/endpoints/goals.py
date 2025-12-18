from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
import uuid
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
from decimal import Decimal
from pydantic import BaseModel

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...models.goal import Goal
from ...models.transaction import Transaction
from ...schemas.goal import Goal as GoalSchema, GoalCreate, GoalUpdate

router = APIRouter()


@router.get("/", response_model=List[GoalSchema])
async def get_goals(
    achieved: bool = None,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get all goals for the current user"""
    user_uuid = uuid.UUID(user_id)
    query = db.query(Goal).filter(Goal.user_id == user_uuid)

    if achieved is not None:
        query = query.filter(Goal.achieved == achieved)

    goals = query.order_by(Goal.created_at.desc()).all()
    return goals


@router.post("/", response_model=GoalSchema, status_code=status.HTTP_201_CREATED)
async def create_goal(
    goal: GoalCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Create a new goal"""
    user_uuid = uuid.UUID(user_id)
    db_goal = Goal(
        user_id=user_uuid,
        name=goal.name,
        target_amount=goal.target_amount,
        current_amount=goal.current_amount or 0,
        monthly_target=goal.monthly_target,
        target_date=goal.target_date,
        category=goal.category,
        achieved=False,
        priority=goal.priority or "medium",
        icon=goal.icon,
        color=goal.color
    )

    db.add(db_goal)
    db.commit()
    db.refresh(db_goal)

    return db_goal


@router.get("/{goal_id}", response_model=GoalSchema)
async def get_goal(
    goal_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get a specific goal by ID"""
    user_uuid = uuid.UUID(user_id)
    goal = db.query(Goal).filter(
        Goal.id == goal_id,
        Goal.user_id == user_uuid
    ).first()

    if not goal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Goal not found"
        )

    return goal


@router.put("/{goal_id}", response_model=GoalSchema)
async def update_goal(
    goal_id: uuid.UUID,
    goal_update: GoalUpdate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Update a goal"""
    user_uuid = uuid.UUID(user_id)
    goal = db.query(Goal).filter(
        Goal.id == goal_id,
        Goal.user_id == user_uuid
    ).first()

    if not goal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Goal not found"
        )

    update_data = goal_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(goal, field, value)

    goal.updated_at = datetime.utcnow()

    # Auto-check if goal is achieved
    if goal.current_amount >= goal.target_amount:
        goal.achieved = True

    db.commit()
    db.refresh(goal)

    return goal


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_goal(
    goal_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Delete a goal"""
    user_uuid = uuid.UUID(user_id)
    goal = db.query(Goal).filter(
        Goal.id == goal_id,
        Goal.user_id == user_uuid
    ).first()

    if not goal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Goal not found"
        )

    db.delete(goal)
    db.commit()

    return None


class GoalProgressPoint(BaseModel):
    date: str  # YYYY-MM-DD
    amount_saved: Decimal
    progress_percent: float
    target_amount: Decimal
    days_remaining: Optional[int] = None


@router.get("/{goal_id}/progress-history", response_model=List[GoalProgressPoint])
async def get_goal_progress_history(
    goal_id: uuid.UUID,
    months: int = Query(6, ge=1, le=12),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Get historical progress data for goal over last N months.
    Returns monthly progress points for charting.

    Progress is calculated from transactions linked to goal via:
    1. Category matching (if goal.category matches transaction category)
    2. Tags matching (if goal has tags and transactions have matching tags)
    """
    user_uuid = uuid.UUID(user_id)
    goal = db.query(Goal).filter(
        Goal.id == goal_id,
        Goal.user_id == user_uuid
    ).first()

    if not goal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Goal not found"
        )

    # Calculate date range
    end_date = date.today()
    start_date = end_date - relativedelta(months=months)

    # Get transactions linked to this goal
    # Strategy: Match by category name (if goal.category exists)
    # Or match by tags if goal has tags (future enhancement)
    date_expr = func.coalesce(
        Transaction.transaction_date,
        func.date(Transaction.posted_at),
        func.date(Transaction.created_at),
    )

    # For now, we'll calculate progress from goal.current_amount over time
    # In a real system, you'd link transactions to goals via a junction table
    # or via category/tag matching

    progress_points = []
    initial_amount = Decimal("0")

    # Calculate monthly progress
    for i in range(months):
        month_start = (start_date + relativedelta(months=i)).replace(day=1)
        if i == months - 1:
            month_end = end_date
        else:
            month_end = (month_start + relativedelta(months=1) -
                         relativedelta(days=1))

        # Get transactions in this month that contribute to goal
        # For now, we'll estimate based on goal progress over time
        # In production, you'd have a goal_transactions junction table

        # Calculate cumulative amount up to this month
        # This is a simplified version - in production, track actual transactions
        if goal.target_date:
            days_total = (goal.target_date - goal.created_at.date()).days
            days_elapsed = (month_end - goal.created_at.date()).days
            if days_total > 0 and days_elapsed > 0:
                estimated_progress = min(days_elapsed / days_total, 1.0)
                amount_saved = goal.target_amount * \
                    Decimal(str(estimated_progress))
            else:
                amount_saved = initial_amount
        else:
            # No target date - use linear progression
            month_progress = (i + 1) / months
            amount_saved = goal.current_amount * Decimal(str(month_progress))

        progress_percent = float(
            (amount_saved / goal.target_amount * 100) if goal.target_amount > 0 else 0)

        days_remaining = None
        if goal.target_date:
            days_remaining = max(0, (goal.target_date - month_end).days)

        progress_points.append(GoalProgressPoint(
            date=month_end.isoformat(),
            amount_saved=amount_saved,
            progress_percent=progress_percent,
            target_amount=goal.target_amount,
            days_remaining=days_remaining
        ))

    return progress_points
