"""
Goal milestones endpoints - Track target milestone dates and amounts
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date, datetime
from decimal import Decimal
import uuid
from pydantic import BaseModel

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...models.goal import Goal

router = APIRouter()


class GoalMilestone(BaseModel):
    id: uuid.UUID
    goal_id: uuid.UUID
    milestone_date: date
    target_amount: Decimal
    description: Optional[str] = None
    achieved: bool
    achieved_at: Optional[datetime] = None


class MilestoneCreate(BaseModel):
    milestone_date: date
    target_amount: Decimal
    description: Optional[str] = None


class MilestoneUpdate(BaseModel):
    milestone_date: Optional[date] = None
    target_amount: Optional[Decimal] = None
    description: Optional[str] = None
    achieved: Optional[bool] = None


def calculate_milestones(goal: Goal) -> List[GoalMilestone]:
    """
    Calculate milestone dates and amounts for a goal.
    Creates evenly spaced milestones from now to target_date.
    """
    if not goal.target_date or goal.target_amount <= 0:
        return []
    
    today = date.today()
    if goal.target_date <= today:
        return []
    
    # Calculate number of months until target
    from dateutil.relativedelta import relativedelta
    months_until = (goal.target_date.year - today.year) * 12 + (goal.target_date.month - today.month)
    
    if months_until <= 0:
        return []
    
    # Create 4-6 milestones (one every 2-3 months)
    num_milestones = min(max(4, months_until // 2), 6)
    milestone_interval = months_until / num_milestones
    
    milestones = []
    current_amount = float(goal.current_amount)
    target_amount = float(goal.target_amount)
    amount_per_milestone = (target_amount - current_amount) / num_milestones
    
    for i in range(1, num_milestones + 1):
        milestone_date = today + relativedelta(months=int(i * milestone_interval))
        if milestone_date > goal.target_date:
            milestone_date = goal.target_date
        
        milestone_amount = current_amount + (amount_per_milestone * i)
        
        milestones.append(GoalMilestone(
            id=uuid.uuid4(),  # Placeholder - not saved to DB
            goal_id=goal.id,
            milestone_date=milestone_date,
            target_amount=Decimal(str(milestone_amount)),
            description=f"Milestone {i}/{num_milestones}",
            achieved=milestone_amount <= current_amount,
            achieved_at=datetime.now() if milestone_amount <= current_amount else None
        ))
    
    return milestones


@router.get("/{goal_id}/milestones", response_model=List[GoalMilestone])
async def get_goal_milestones(
    goal_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Get calculated milestones for a goal.
    Returns evenly spaced milestone dates and target amounts.
    """
    goal = db.query(Goal).filter(
        Goal.id == goal_id,
        Goal.user_id == user_id
    ).first()
    
    if not goal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Goal not found"
        )
    
    milestones = calculate_milestones(goal)
    return milestones

