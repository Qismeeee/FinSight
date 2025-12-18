from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import date, datetime
from decimal import Decimal


class GoalBase(BaseModel):
    name: str
    target_amount: Decimal
    monthly_target: Optional[Decimal] = None
    target_date: Optional[date] = None
    category: Optional[str] = None
    priority: Optional[str] = "medium"  # high, medium, low
    icon: Optional[str] = None  # Icon identifier
    color: Optional[str] = None  # Hex color code


class GoalCreate(GoalBase):
    current_amount: Optional[Decimal] = Decimal("0")


class GoalUpdate(BaseModel):
    name: Optional[str] = None
    target_amount: Optional[Decimal] = None
    current_amount: Optional[Decimal] = None
    monthly_target: Optional[Decimal] = None
    target_date: Optional[date] = None
    category: Optional[str] = None
    achieved: Optional[bool] = None
    priority: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None


class Goal(GoalBase):
    id: UUID
    user_id: UUID
    current_amount: Decimal
    achieved: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        json_encoders = {
            UUID: str,
            Decimal: lambda v: float(v) if v else 0
        }
