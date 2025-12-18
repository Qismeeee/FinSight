from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal
from enum import Enum

class TransactionType(str, Enum):
    income = "income"
    expense = "expense"
    transfer = "transfer"

class TransactionSource(str, Enum):
    manual = "manual"
    vnpay_qr = "vnpay_qr"
    bank_sync = "bank_sync"
    receipt_ocr = "receipt_ocr"
    csv_import = "csv_import"

class TransactionBase(BaseModel):
    description: str = Field(..., min_length=1, description="Transaction description")
    amount: Decimal = Field(..., description="Transaction amount")
    merchant_name: Optional[str] = Field(None, max_length=255, description="Merchant name")
    transaction_date: Optional[date] = Field(None, description="Date of transaction")  # Made optional to match DB
    account_id: Optional[str] = Field(None, description="Account ID")
    notes: Optional[str] = Field(None, description="Transaction notes")
    location: Optional[str] = Field(None, max_length=255, description="Transaction location")
    category_source: Optional[str] = Field(None, description="Source of categorization")
    currency: Optional[str] = Field("VND", description="Currency code")
    transaction_type: Optional[str] = Field(None, description="Transaction type")  # Changed from TransactionType enum to str
    
    @validator('amount')
    def amount_must_be_non_zero(cls, v):
        if v == 0:
            raise ValueError('Amount cannot be zero')
        return v

class TransactionCreate(TransactionBase):
    category_id: Optional[str] = Field(None, description="Category ID for transaction")

class TransactionUpdate(BaseModel):
    description: Optional[str] = Field(None, min_length=1, max_length=500)
    amount: Optional[Decimal] = Field(None)
    merchant_name: Optional[str] = Field(None, max_length=200)
    transaction_date: Optional[date] = Field(None)
    category_id: Optional[str] = Field(None)
    notes: Optional[str] = Field(None)
    location: Optional[str] = Field(None, max_length=255)
    category_source: Optional[str] = Field(None)
    
    @validator('amount')
    def amount_must_be_non_zero(cls, v):
        if v is not None and v == 0:
            raise ValueError('Amount cannot be zero')
        return v

class TransactionResponse(TransactionBase):
    id: str
    user_id: str
    category_id: Optional[str] = None
    category_name: Optional[str] = None  # Add category name for frontend display
    merchant_id: Optional[str] = None
    posted_at: date
    transaction_date: date  # Required for frontend display (defaults to posted_at if null)
    tags: Optional[List[str]] = None  # Changed from dict to List[str] to match DB ARRAY
    external_transaction_id: Optional[str] = None
    plaid_transaction_id: Optional[str] = None
    ml_confidence: Optional[Decimal] = None
    is_recurring: Optional[bool] = False
    is_pending: Optional[bool] = False
    is_excluded_from_budget: Optional[bool] = False
    transaction_metadata: Optional[dict] = None  # Renamed from extra_data to match DB
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

    @validator('id', 'user_id', 'category_id', 'merchant_id', 'account_id', pre=True)
    def convert_uuid_to_str(cls, v):
        """Convert UUID objects to strings"""
        if v is not None and hasattr(v, '__str__'):
            return str(v)
        return v

    @validator('transaction_date', pre=True, always=True)
    def ensure_transaction_date(cls, v, values):
        """Ensure transaction_date defaults to posted_at if not provided"""
        if v is None and 'posted_at' in values:
            return values['posted_at']
        return v

class TransactionListResponse(BaseModel):
    transactions: List[TransactionResponse]
    total: int
    skip: int
    limit: int

class TransactionBulkCreate(BaseModel):
    transactions: List[TransactionCreate] = Field(..., min_items=1, max_items=1000)

class TransactionBulkError(BaseModel):
    index: int
    reason: str

class TransactionBulkResult(BaseModel):
    created: List[TransactionResponse]
    failed: List[TransactionBulkError]
    total_submitted: int
    total_created: int
    total_failed: int
    
class VietnamTransactionData(BaseModel):
    """Schema for Vietnamese banking data import"""
    user_id: str
    amount_vnd: int
    description: str
    category: str
    merchant: str
    location: str
    date: str
    bank: str
    payment_method: str
    is_fraud: bool = False