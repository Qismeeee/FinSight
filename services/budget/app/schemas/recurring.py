from pydantic import BaseModel, Field, validator
from datetime import date
from typing import Optional, List
from enum import Enum


class RecurrenceType(str, Enum):
    daily = "daily"
    weekly = "weekly"
    monthly = "monthly"
    yearly = "yearly"


class RecurringTransactionCreate(BaseModel):
    description: str = Field(..., min_length=1, max_length=255, description="Transaction description")
    amount: float = Field(..., gt=0, description="Transaction amount (positive value)")
    transaction_type: str = Field(..., pattern="^(income|expense)$", description="Transaction type: income or expense")
    category_id: Optional[str] = Field(None, description="Category ID")
    recurrence_type: RecurrenceType = Field(..., description="How often the transaction recurs")
    start_date: date = Field(..., description="When to start recurring")
    end_date: Optional[date] = Field(None, description="When to stop recurring (null = forever)")

    @validator('end_date')
    def end_date_must_be_after_start(cls, v, values):
        if v is not None and 'start_date' in values and v < values['start_date']:
            raise ValueError('end_date must be after start_date')
        return v

    @validator('amount')
    def amount_must_be_positive(cls, v):
        if v <= 0:
            raise ValueError('amount must be positive')
        return v


class RecurringTransactionUpdate(BaseModel):
    description: Optional[str] = Field(None, min_length=1, max_length=255)
    amount: Optional[float] = Field(None, gt=0)
    transaction_type: Optional[str] = Field(None, pattern="^(income|expense)$")
    category_id: Optional[str] = None
    recurrence_type: Optional[RecurrenceType] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_active: Optional[bool] = None

    @validator('amount')
    def amount_must_be_positive(cls, v):
        if v is not None and v <= 0:
            raise ValueError('amount must be positive')
        return v


class RecurringTransactionResponse(BaseModel):
    id: str
    description: str
    amount: float
    transaction_type: str
    category_id: Optional[str]
    recurrence_type: RecurrenceType
    start_date: date
    end_date: Optional[date]
    next_occurrence: date
    is_active: bool
    last_generated: Optional[date]

    class Config:
        from_attributes = True

    @validator('id', 'category_id', pre=True)
    def convert_uuid_to_str(cls, v):
        if v is not None and hasattr(v, '__str__'):
            return str(v)
        return v


class RecurringTransactionListResponse(BaseModel):
    recurring_transactions: List[RecurringTransactionResponse]
    total: int


class GenerateTransactionResponse(BaseModel):
    message: str
    transaction_id: Optional[str] = None
    next_occurrence: date
