from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal
from enum import Enum
import uuid


class PeriodType(str, Enum):
    weekly = "weekly"
    monthly = "monthly"
    yearly = "yearly"


class BudgetBase(BaseModel):
    name: str = Field(default="Budget", max_length=200)
    category_id: uuid.UUID
    amount: Decimal = Field(..., gt=0)
    period_type: PeriodType
    start_date: date
    end_date: date  # Database has this as required
    alert_threshold: Decimal = Field(default=0.8, ge=0, le=1.0)
    is_hard_limit: bool = Field(
        default=False, description="If True, prevents overspending. If False, allows but alerts.")
    status: str = Field(default="active", max_length=20)
    description: Optional[str] = None


class BudgetCreate(BudgetBase):
    pass


class BudgetUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=200)
    amount: Optional[Decimal] = Field(None, gt=0)
    end_date: Optional[date] = None
    status: Optional[str] = Field(None, max_length=20)
    description: Optional[str] = None
    alert_threshold: Optional[Decimal] = Field(None, ge=0, le=1.0)
    is_hard_limit: Optional[bool] = Field(
        None, description="If True, prevents overspending. If False, allows but alerts.")


class Budget(BudgetBase):
    id: uuid.UUID
    category_name: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BudgetWithAnalytics(Budget):
    is_active: bool
    spent: Decimal
    remaining: Decimal
    percentage_used: Decimal
    days_remaining: int
    is_over_budget: bool
    projected_overage: Optional[Decimal] = None


class TopMerchant(BaseModel):
    merchant_name: str
    amount: Decimal
    transaction_count: int


class DailySpending(BaseModel):
    date: date
    amount: Decimal


class SpendingAnalysis(BaseModel):
    budget_id: uuid.UUID
    period: str
    total_spent: Decimal
    average_transaction: Decimal
    transaction_count: int
    top_merchants: List[TopMerchant]
    daily_spending: List[DailySpending]
