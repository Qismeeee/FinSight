"""Vietnam API endpoints - fixed and optimized"""

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
from datetime import datetime, date
import json
import os
from pathlib import Path

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...models.vietnam_models import Account as BankAccount, VNPayTransaction, Receipt, VietnamCategory
from ...models.transaction import Transaction, TransactionSource
from ...services.vnpay_service_simple import vnpay_service, VNPayQRRequest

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
            "mcc_codes": cat.mcc_codes or [],
            "vietnam_merchants": cat.vietnam_merchants or []
        }
        for cat in categories
    ]


@router.get("/banks")
async def get_vietnam_banks():
    """Get list of Vietnamese banks - no auth required for testing"""
    banks = [
        {"code": "VCB", "name": "Vietcombank", "full_name": "Ngân hàng TMCP Ngoại thương Việt Nam"},
        {"code": "TCB", "name": "Techcombank", "full_name": "Ngân hàng TMCP Kỹ thương Việt Nam"},
        {"code": "STB", "name": "Sacombank", "full_name": "Ngân hàng TMCP Sài Gòn Thương Tín"},
        {"code": "VTB", "name": "VietinBank", "full_name": "Ngân hàng TMCP Công Thương Việt Nam"},
        {"code": "MB", "name": "MB Bank", "full_name": "Ngân hàng Quân đội"},
        {"code": "VAB", "name": "VPBank", "full_name": "Ngân hàng TMCP Việt Nam Thịnh Vượng"},
        {"code": "ACB", "name": "ACB", "full_name": "Ngân hàng TMCP Á Châu"},
    ]
    
    return {"banks": banks}


@router.get("/ewallets")
async def get_vietnam_ewallets():
    """Get list of Vietnamese e-wallets - no auth required for testing"""
    ewallets = [
        {"code": "VNPAY", "name": "VNPay", "full_name": "Ví điện tử VNPay"},
        {"code": "MOMO", "name": "MoMo", "full_name": "Ví điện tử MoMo"},
        {"code": "ZALOPAY", "name": "ZaloPay", "full_name": "Ví điện tử ZaloPay"},
        {"code": "SHOPEEPAY", "name": "ShopeePay", "full_name": "Ví điện tử ShopeePay"},
    ]
    
    return {"ewallets": ewallets}


@router.post("/accounts")
async def create_bank_account(
    bank_code: str = Form(...),
    account_number: str = Form(...),
    account_holder_name: str = Form(...),
    account_type: str = Form(...),
    account_name: Optional[str] = Form(None),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Create a Vietnamese bank account"""
    
    # Get bank info
    banks = [
        {"code": "VCB", "name": "Vietcombank"},
        {"code": "TCB", "name": "Techcombank"},
        {"code": "STB", "name": "Sacombank"},
    ]
    bank_info = next((b for b in banks if b["code"] == bank_code), None)
    
    if not bank_info:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid bank code"
        )
    
    # Check if account already exists
    existing_account = db.query(BankAccount).filter(
        BankAccount.user_id == user_id,
        BankAccount.bank_code == bank_code,
        BankAccount.account_number == account_number
    ).first()
    
    if existing_account:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account already exists"
        )
    
    # Create new account
    account = BankAccount(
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
        "account_type": account.account_type,
        "account_name": account.account_name,
        "is_primary": account.is_primary
    }


@router.get("/accounts")
async def get_bank_accounts(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get user's Vietnamese bank accounts"""
    
    accounts = db.query(BankAccount).filter(
        BankAccount.user_id == user_id
    ).all()
    
    return [
        {
            "id": str(account.id),
            "bank_code": account.bank_code,
            "bank_name": account.bank_name,
            "account_number": account.account_number,
            "account_name": account.account_name,
            "account_type": account.account_type,
            "balance": account.balance,
            "currency": account.currency,
            "is_primary": account.is_primary,
            "sync_status": account.sync_status
        }
        for account in accounts
    ]


@router.post("/vnpay/qr")
async def create_vnpay_qr(
    amount: int = Form(...),
    order_info: str = Form(...),
    order_type: str = Form(default="billpayment"),
    bank_code: Optional[str] = Form(None),
    language: str = Form(default="vn"),
    mobile: Optional[str] = Form(None),
    user_id: str = Depends(get_current_user_id)
):
    """Generate VNPay QR code for payment"""
    
    try:
        request = VNPayQRRequest(
            amount=amount,
            order_info=order_info,
            order_type=order_type,
            bank_code=bank_code,
            language=language,
            mobile=mobile
        )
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
    db: Session = Depends(get_database)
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
    user_id: str = Depends(get_current_user_id)
):
    """Get VNPay transaction status"""
    
    try:
        from ...core.database import SessionLocal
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
        
        result = vnpay_service.get_transaction_status(transaction_id)
        db.close()
        return result
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/receipts/upload")
async def upload_receipt(
    file: UploadFile = File(...),
    merchant_name: Optional[str] = Form(None),
    total_amount: Optional[str] = Form(None),
    receipt_date: Optional[str] = Form(None),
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
        content = await file.read()
        with open(file_path, "wb") as buffer:
            buffer.write(content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )
    
    # Parse receipt date
    parsed_date = None
    if receipt_date:
        try:
            parsed_date = datetime.strptime(receipt_date, '%Y-%m-%d')
        except ValueError:
            pass
    
    # Create receipt record
    receipt = Receipt(
        user_id=user_id,
        file_path=str(file_path),
        file_name=file.filename,
        file_size=len(content),
        mime_type=file.content_type,
        merchant_name=merchant_name,
        total_amount=total_amount,
        receipt_date=parsed_date,
        ocr_status="pending"
    )
    
    db.add(receipt)
    db.commit()
    db.refresh(receipt)
    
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
    description: str = Form(...),
    amount: str = Form(...),
    transaction_date: str = Form(...),
    merchant_name: Optional[str] = Form(None),
    category_id: Optional[str] = Form(None),
    notes: Optional[str] = Form(None),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Create manual transaction (Vietnam-optimized)"""
    
    # Parse amount (handle VND format)
    try:
        import re
        amount_clean = re.sub(r'[^\d.]', '', amount)
        amount_numeric = float(amount_clean)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid amount format"
        )
    
    # Parse transaction date
    try:
        parsed_date = datetime.strptime(transaction_date, '%Y-%m-%d').date()
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date format. Use YYYY-MM-DD"
        )
    
    # Create transaction
    transaction = Transaction(
        user_id=user_id,
        description=description,
        amount=amount,  # Store original string
        amount_numeric=amount_numeric,  # Store numeric for calculations
        merchant_name=merchant_name,
        transaction_date=parsed_date,
        posted_at=parsed_date,
        transaction_source=TransactionSource.manual,
        category_id=category_id,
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
        "transaction_source": transaction.transaction_source if hasattr(transaction.transaction_source, 'value') else str(transaction.transaction_source),
        "currency": transaction.currency,
        "created_at": transaction.created_at
    }


@router.get("/transactions")
async def get_transactions(
    limit: int = 50,
    offset: int = 0,
    category_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get transactions with Vietnam-specific filters"""
    
    query = db.query(Transaction).filter(Transaction.user_id == user_id)
    
    if category_id:
        query = query.filter(Transaction.category_id == category_id)
    
    if start_date:
        try:
            start_date_parsed = datetime.strptime(start_date, '%Y-%m-%d').date()
            query = query.filter(Transaction.transaction_date >= start_date_parsed)
        except ValueError:
            pass
    
    if end_date:
        try:
            end_date_parsed = datetime.strptime(end_date, '%Y-%m-%d').date()
            query = query.filter(Transaction.transaction_date <= end_date_parsed)
        except ValueError:
            pass
    
    transactions = query.order_by(Transaction.transaction_date.desc()).offset(offset).limit(limit).all()
    
    return [
        {
            "id": str(txn.id),
            "description": txn.description,
            "amount": txn.amount,
            "amount_numeric": float(txn.amount_numeric),
            "merchant_name": txn.merchant_name,
            "transaction_date": txn.transaction_date,
            "transaction_source": txn.transaction_source.value if hasattr(txn.transaction_source, 'value') else str(txn.transaction_source),
            "currency": txn.currency,
            "is_verified": txn.is_verified,
            "needs_review": txn.needs_review,
            "vnpay_transaction_id": str(txn.vnpay_transaction_id) if txn.vnpay_transaction_id else None,
            "receipt_id": str(txn.receipt_id) if txn.receipt_id else None
        }
        for txn in transactions
    ]