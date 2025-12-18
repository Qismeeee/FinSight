"""Vietnam-specific API endpoints for FinSight Budget Service"""

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
from datetime import datetime, date
import json
import os
from pathlib import Path

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...models.user import User
from ..models.vietnam_models import Account, VNPayTransaction, Receipt, VietnamCategory
from ..models.transaction import Transaction, TransactionSource
from ..services.vnpay_service import vnpay_service, VNPayQRRequest, VNPayTransactionCreate
from ..data.vietnam_default_data import create_vietnam_banks, create_vietnam_ewallets

router = APIRouter(prefix="/vietnam", tags=["Vietnam Features"])


@router.get("/categories")
async def get_vietnam_categories(
    parent_id: Optional[str] = None,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get Vietnam-specific transaction categories"""
    
    query = db.query(VietnamCategory).filter(
        VietnamCategory.is_active == True
    )
    
    if parent_id:
        query = query.filter(VietnamCategory.parent_id == parent_id)
    else:
        query = query.filter(VietnamCategory.parent_id.is_(None))
    
    categories = query.order_by(VietnamCategory.sort_order, VietnamCategory.name_vi).all()
    
    return [
        {
            "id": str(cat.id),
            "name_vi": cat.name_vi,
            "name_en": cat.name_en,
            "description_vi": cat.description_vi,
            "description_en": cat.description_en,
            "icon": cat.icon,
            "color": cat.color,
            "level": cat.level,
            "mcc_codes": cat.mcc_codes,
            "vietnam_merchants": cat.vietnam_merchants
        }
        for cat in categories
    ]


@router.get("/banks")
async def get_vietnam_banks(
    current_user: User = Depends(get_current_user)
):
    """Get list of Vietnamese banks"""
    banks = create_vietnam_banks(None)
    
    return {
        "banks": [
            {
                "code": bank["code"],
                "name": bank["name"],
                "full_name": bank["full_name"]
            }
            for bank in banks
        ]
    }


@router.get("/ewallets")
async def get_vietnam_ewallets(
    current_user: User = Depends(get_current_user)
):
    """Get list of Vietnamese e-wallets"""
    ewallets = create_vietnam_ewallets(None)
    
    return {
        "ewallets": [
            {
                "code": ewallet["code"],
                "name": ewallet["name"],
                "full_name": ewallet["full_name"]
            }
            for ewallet in ewallets
        ]
    }


@router.post("/accounts")
async def create_bank_account(
    bank_code: str,
    account_number: str,
    account_holder_name: str,
    account_type: str,
    account_name: Optional[str] = None,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Create a Vietnamese bank account"""
    
    # Get bank info
    banks = create_vietnam_banks(None)
    bank_info = next((b for b in banks if b["code"] == bank_code), None)
    
    if not bank_info:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid bank code"
        )
    
    # Check if account already exists
    existing_account = db.query(Account).filter(
        Account.user_id == user_id,
        Account.bank_code == bank_code,
        Account.account_number == account_number
    ).first()
    
    if existing_account:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account already exists"
        )
    
    # Create new account
    account = Account(
        user_id=user_id,
        bank_code=bank_code,
        bank_name=bank_info["name"],
        account_number=account_number,
        account_holder_name=account_holder_name,
        account_type=account_type,
        account_name=account_name or f"{bank_info['name']} - {account_number[-4:]}",
        is_primary=False
    )
    
    db.add(account)
    db.commit()
    db.refresh(account)
    
    return {
        "id": str(account.id),
        "bank_code": account.bank_code,
        "bank_name": account.bank_name,
        "account_number": account.account_number,
        "account_holder_name": account.account_holder_name,
        "account_type": account.account_type.value,
        "account_name": account.account_name,
        "is_primary": account.is_primary
    }


@router.get("/accounts")
async def get_bank_accounts(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get user's Vietnamese bank accounts"""
    
    accounts = db.query(Account).filter(
        Account.user_id == user_id
    ).all()
    
    return [
        {
            "id": str(account.id),
            "bank_code": account.bank_code,
            "bank_name": account.bank_name,
            "account_number": account.account_number,
            "account_name": account.account_name,
            "account_type": account.account_type.value,
            "balance": account.balance,
            "currency": account.currency,
            "is_primary": account.is_primary,
            "sync_status": account.sync_status
        }
        for account in accounts
    ]


@router.post("/vnpay/qr")
async def create_vnpay_qr(
    request: VNPayQRRequest,
    user_id: str = Depends(get_current_user_id)
):
    """Generate VNPay QR code for payment"""
    
    try:
        result = vnpay_service.generate_qr_payment_url(request, str(user_id))
        return result
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/vnpay/callback")
async def vnpay_callback(
    vnpay_params: Dict[str, Any],
    db: Session = Depends(get_db)
):
    """Handle VNPay payment callback (webhook)"""
    
    try:
        result = vnpay_service.verify_payment_callback(vnpay_params)
        
        # If payment successful, create corresponding transaction
        if result["success"]:
            from ..services.vnpay_service import create_transaction_from_vnpay
            
            vnpay_txn = db.query(VNPayTransaction).filter(
                VNPayTransaction.vnpay_transaction_id == result["transaction_id"]
            ).first()
            
            if vnpay_txn:
                transaction_id = create_transaction_from_vnpay(vnpay_txn, db)
                result["transaction_id"] = transaction_id
        
        return result
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/vnpay/transactions/{transaction_id}")
async def get_vnpay_transaction(
    transaction_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get VNPay transaction status"""
    
    try:
        # Verify user owns this transaction
        db = SessionLocal()
        vnpay_txn = db.query(VNPayTransaction).filter(
            VNPayTransaction.vnpay_transaction_id == transaction_id,
            VNPayTransaction.user_id == user_id
        ).first()
        
        if not vnpay_txn:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transaction not found"
            )
        
        return vnpay_service.get_transaction_status(transaction_id)
        
    finally:
        db.close()


@router.post("/receipts/upload")
async def upload_receipt(
    file: UploadFile = File(...),
    merchant_name: Optional[str] = None,
    total_amount: Optional[str] = None,
    receipt_date: Optional[date] = None,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Upload receipt image for OCR processing"""
    
    # Validate file type
    if not file.content_type or not file.content_type.startswith('image/'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be an image"
        )
    
    # Create upload directory if it doesn't exist
    upload_dir = Path("uploads/receipts")
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate unique filename
    file_extension = file.filename.split('.')[-1] if '.' in file.filename else 'jpg'
    filename = f"{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{file_extension}"
    file_path = upload_dir / filename
    
    # Save file
    try:
        with open(file_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )
    
    # Create receipt record
    receipt = Receipt(
        user_id=user_id,
        file_path=str(file_path),
        file_name=file.filename,
        file_size=len(content),
        mime_type=file.content_type,
        merchant_name=merchant_name,
        total_amount=total_amount,
        receipt_date=datetime.combine(receipt_date, datetime.min.time()) if receipt_date else None,
        ocr_status="pending"
    )
    
    db.add(receipt)
    db.commit()
    db.refresh(receipt)
    
    # Trigger OCR processing (async task)
    # TODO: Add OCR processing task here
    
    return {
        "receipt_id": str(receipt.id),
        "file_name": file.filename,
        "file_size": len(content),
        "ocr_status": "pending",
        "uploaded_at": receipt.created_at
    }


@router.get("/receipts")
async def get_receipts(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get user's uploaded receipts"""
    
    receipts = db.query(Receipt).filter(
        Receipt.user_id == user_id
    ).order_by(Receipt.created_at.desc()).all()
    
    return [
        {
            "id": str(receipt.id),
            "file_name": receipt.file_name,
            "merchant_name": receipt.merchant_name,
            "total_amount": receipt.total_amount,
            "receipt_date": receipt.receipt_date,
            "ocr_status": receipt.ocr_status,
            "ocr_confidence": receipt.ocr_confidence,
            "is_verified": receipt.is_verified,
            "created_at": receipt.created_at
        }
        for receipt in receipts
    ]


@router.post("/transactions/manual")
async def create_manual_transaction(
    description: str,
    amount: str,
    transaction_date: date,
    merchant_name: Optional[str] = None,
    category_id: Optional[str] = None,
    account_id: Optional[str] = None,
    notes: Optional[str] = None,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Create manual transaction (Vietnam-optimized)"""
    
    # Parse amount (handle VND format)
    try:
        # Remove non-numeric characters except decimal point
        import re
        amount_clean = re.sub(r'[^\d.]', '', amount)
        amount_numeric = float(amount_clean)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid amount format"
        )
    
    # Create transaction
    transaction = Transaction(
        user_id=user_id,
        description=description,
        amount=amount,  # Store original string
        amount_numeric=amount_numeric,  # Store numeric for calculations
        merchant_name=merchant_name,
        transaction_date=transaction_date,
        posted_at=transaction_date,
        transaction_source=TransactionSource.manual,
        category_id=category_id,
        account_id=account_id,
        notes=notes,
        currency="VND",
        is_verified=True
    )
    
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    
    return {
        "id": str(transaction.id),
        "description": transaction.description,
        "amount": transaction.amount,
        "amount_numeric": float(transaction.amount_numeric),
        "merchant_name": transaction.merchant_name,
        "transaction_date": transaction.transaction_date,
        "transaction_source": transaction.transaction_source.value,
        "currency": transaction.currency,
        "created_at": transaction.created_at
    }


@router.get("/transactions")
async def get_transactions(
    limit: int = 50,
    offset: int = 0,
    category_id: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get transactions with Vietnam-specific filters"""
    
    query = db.query(Transaction).filter(Transaction.user_id == user_id)
    
    if category_id:
        query = query.filter(Transaction.category_id == category_id)
    
    if start_date:
        query = query.filter(Transaction.transaction_date >= start_date)
    
    if end_date:
        query = query.filter(Transaction.transaction_date <= end_date)
    
    transactions = query.order_by(Transaction.transaction_date.desc()).offset(offset).limit(limit).all()
    
    return [
        {
            "id": str(txn.id),
            "description": txn.description,
            "amount": txn.amount,
            "amount_numeric": float(txn.amount_numeric),
            "merchant_name": txn.merchant_name,
            "transaction_date": txn.transaction_date,
            "transaction_source": txn.transaction_source.value,
            "currency": txn.currency,
            "is_verified": txn.is_verified,
            "needs_review": txn.needs_review,
            "vnpay_transaction_id": str(txn.vnpay_transaction_id) if txn.vnpay_transaction_id else None,
            "receipt_id": str(txn.receipt_id) if txn.receipt_id else None
        }
        for txn in transactions
    ]