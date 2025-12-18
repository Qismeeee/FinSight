from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal
import uuid


class CategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    parent_category_id: Optional[uuid.UUID] = None
    color: Optional[str] = Field(None, pattern=r"^#[A-Fa-f0-9]{6}$")
    icon: Optional[str] = None


class CategoryCreate(CategoryBase):
    pass


class Category(CategoryBase):
    id: uuid.UUID
    category_type: str = Field(default="expense", description="Type: 'expense' or 'income'")
    is_system_category: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


class TransactionPredict(BaseModel):
    description: str = Field(..., example="STARBUCKS COFFEE #1234")
    amount: Optional[Decimal] = Field(None, example=4.75)
    merchant_name: Optional[str] = Field(None, example="Starbucks")
    mcc_code: Optional[int] = Field(None, example=5814)
    transaction_date: Optional[date] = None


class CategoryPredictionItem(BaseModel):
    category_id: uuid.UUID
    category_name: str
    confidence_score: Decimal = Field(..., ge=0, le=1)


class CategoryPrediction(BaseModel):
    category_id: uuid.UUID
    category_name: str
    confidence_score: Decimal = Field(..., ge=0, le=1, example=0.89)
    alternative_predictions: List[CategoryPredictionItem] = []


class CategoryCorrection(BaseModel):
    transaction_data: TransactionPredict
    correct_category_id: uuid.UUID
    predicted_category_id: uuid.UUID
    confidence_score: Optional[Decimal] = Field(None, ge=0, le=1)


class ErrorResponse(BaseModel):
    error: str
    message: str
    details: Optional[List[dict]] = None