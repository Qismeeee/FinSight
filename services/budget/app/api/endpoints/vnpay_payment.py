"""
VNPay Payment API Endpoints - Mock Implementation
Realistic payment flow for demo purposes
"""

from fastapi import APIRouter, Depends, HTTPException, status, Form, Request, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
import asyncio
import json
import logging
from pydantic import BaseModel, Field

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...core.config import settings
from ...services.mock_vnpay_service import mock_vnpay_service, VNPayPaymentRequest, VNPayStatus
from ...models.vietnam_models import VNPayTransaction
from ...models.transaction import Transaction
from ...models.vietnam_models_simple import TransactionSource
from ...models.category import Category

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/vnpay", tags=["VNPay Payment"])


class VNPayQRRequest(BaseModel):
    amount: int = Field(..., gt=0, description="Số tiền thanh toán (VND)")
    order_info: str = Field(..., min_length=1, description="Thông tin đơn hàng")
    order_type: str = Field(default="billpayment", description="Loại đơn hàng")
    bank_code: Optional[str] = Field(None, description="Mã ngân hàng")
    language: str = Field(default="vn", pattern="^(vn|en)$", description="Ngôn ngữ")


class VNPayPaymentResponse(BaseModel):
    success: bool
    payment_url: Optional[str] = None
    transaction_id: Optional[str] = None
    vnpay_transaction_id: Optional[str] = None
    qr_code_url: Optional[str] = None
    expires_at: Optional[int] = None
    amount: Optional[int] = None
    order_info: Optional[str] = None
    message: Optional[str] = None


class PaymentStatusResponse(BaseModel):
    transaction_id: str
    status: str
    amount: int
    order_info: str
    payment_date: Optional[str] = None
    is_expired: bool
    vnpay_transaction_id: str


@router.post("/qr", response_model=VNPayPaymentResponse)
async def create_vnpay_qr(
    background_tasks: BackgroundTasks,
    request: Request,
    amount: int = Form(...),
    order_info: str = Form(...),
    order_type: str = Form(default="billpayment"),
    bank_code: Optional[str] = Form(None),
    language: str = Form(default="vn"),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Tạo mã QR thanh toán VNPay
    
    **Vietnamese Usage Examples:**
    - Cà phê: amount=75000, order_info="Cà phê Highlands Coffee"
    - Điện nước: amount=250000, order_info="Tiền điện tháng 11/2024"  
    - Đồ ăn: amount=150000, order_info="Trưa tối với bạn bè"
    - Shopping: amount=500000, order_info="Mua sắm tại Co.opmart"
    """
    
    try:
        # Validate minimum amount (VNPay minimum is 10,000 VND)
        if amount < 10000:
            return VNPayPaymentResponse(
                success=False,
                message="Số tiền tối thiểu là 10,000 VNĐ"
            )
        
        # Validate maximum amount (VNPay maximum is 100,000,000 VND)
        if amount > 100000000:
            return VNPayPaymentResponse(
                success=False,
                message="Số tiền tối đa là 100,000,000 VNĐ"
            )
        
        # Get client IP
        client_ip = request.client.host if request.client else "127.0.0.1"
        
        # Create VNPay payment request
        vnpay_request = VNPayPaymentRequest(
            amount=amount,
            order_info=order_info,
            order_type=order_type,
            bank_code=bank_code,
            language=language,
            user_id=user_id,
            ip_address=client_ip
        )
        
        # Generate payment URL
        base_url = settings.BUDGET_SERVICE_URL
        payment_result = mock_vnpay_service.create_payment_url(vnpay_request, base_url)
        
        # Save transaction to database
        transaction = VNPayTransaction(
            transaction_id=payment_result["transaction_id"],
            user_id=user_id,
            amount=amount,
            order_info=order_info,
            order_type=order_type,
            bank_code=bank_code,
            payment_status=VNPayStatus.PENDING.value,
            vnp_response_code="",
            vnp_transaction_no=payment_result["vnpay_transaction_id"],
            payment_url=payment_result["payment_url"],
            qr_code_url=payment_result["qr_code_url"],
            expires_at=datetime.fromtimestamp(payment_result["expires_at"])
        )
        
        db.add(transaction)
        db.commit()
        db.refresh(transaction)
        
        # Schedule expiry check (optional)
        background_tasks.add_task(schedule_payment_expiry, payment_result["transaction_id"])
        
        logger.info(f"Created VNPay payment: {payment_result['transaction_id']} for user {user_id}")
        
        return VNPayPaymentResponse(
            success=True,
            payment_url=payment_result["payment_url"],
            transaction_id=payment_result["transaction_id"],
            vnpay_transaction_id=payment_result["vnpay_transaction_id"],
            qr_code_url=payment_result["qr_code_url"],
            expires_at=payment_result["expires_at"],
            amount=amount,
            order_info=order_info,
            message="Tạo mã QR thanh toán thành công"
        )
        
    except Exception as e:
        logger.error(f"Error creating VNPay QR: {str(e)}")
        return VNPayPaymentResponse(
            success=False,
            message=f"Lỗi tạo mã QR: {str(e)}"
        )


@router.get("/return")
async def vnpay_return(
    request: Request,
    db: Session = Depends(get_database)
):
    """
    Xử lý callback trả về từ VNPay sau khi thanh toán
    """
    try:
        # Get all return parameters
        vnp_params = dict(request.query_params)
        
        # Process payment return
        result = mock_vnpay_service.process_payment_return(vnp_params)
        
        transaction_id = result.get("transaction_id", "")
        
        if transaction_id:
            # Update database record
            transaction = db.query(VNPayTransaction).filter(
                VNPayTransaction.transaction_id == transaction_id
            ).first()
            
            if transaction:
                transaction.payment_status = result.get("status", "failed")
                transaction.vnp_response_code = vnp_params.get('vnp_ResponseCode', '')
                transaction.vnp_transaction_no = vnp_params.get('vnp_TransactionNo', '')
                transaction.payment_date = datetime.now() if result.get("success") else None
                db.commit()
                
                # If payment successful, create FinSight transaction
                if result.get("success"):
                    await create_finsight_transaction(transaction, db)
                    logger.info(f"VNPay payment successful: {transaction_id}")
                else:
                    logger.warning(f"VNPay payment failed: {transaction_id}, reason: {result.get('message')}")
        
        # Return response based on payment result
        if result.get("success"):
            return {
                "success": True,
                "message": "Thanh toán thành công!",
                "transaction_id": transaction_id,
                "amount": result.get("amount"),
                "order_info": result.get("order_info")
            }
        else:
            return {
                "success": False,
                "message": result.get("message", "Thanh toán thất bại"),
                "transaction_id": transaction_id
            }
            
    except Exception as e:
        logger.error(f"Error processing VNPay return: {str(e)}")
        return {
            "success": False,
            "message": f"Lỗi xử lý thanh toán: {str(e)}"
        }


@router.get("/status/{transaction_id}")
async def get_payment_status(
    transaction_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Kiểm tra trạng thái thanh toán
    """
    try:
        # Verify transaction belongs to user
        transaction = db.query(VNPayTransaction).filter(
            VNPayTransaction.transaction_id == transaction_id,
            VNPayTransaction.user_id == user_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy giao dịch"
            )
        
        # Get status from mock service
        status_info = mock_vnpay_service.get_transaction_status(transaction_id)
        
        if not status_info:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy thông tin thanh toán"
            )
        
        return PaymentStatusResponse(
            transaction_id=status_info["transaction_id"],
            status=status_info["status"],
            amount=status_info["amount"],
            order_info=status_info["order_info"],
            payment_date=status_info.get("payment_date"),
            is_expired=status_info.get("is_expired", False),
            vnpay_transaction_id=status_info["vnpay_transaction_id"]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting payment status: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi kiểm tra trạng thái: {str(e)}"
        )


@router.post("/simulate/{transaction_id}")
async def simulate_payment(
    transaction_id: str,
    success: bool = True,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Mô phỏng hoàn thành thanh toán (chỉ dùng cho testing/demo)
    """
    try:
        # Verify transaction belongs to user and is pending
        transaction = db.query(VNPayTransaction).filter(
            VNPayTransaction.transaction_id == transaction_id,
            VNPayTransaction.user_id == user_id,
            VNPayTransaction.payment_status == VNPayStatus.PENDING.value
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy giao dịch đang chờ thanh toán"
            )
        
        # Simulate payment completion
        if mock_vnpay_service.simulate_payment_completion(transaction_id, success):
            # Update database
            transaction.payment_status = VNPayStatus.SUCCESS.value if success else VNPayStatus.FAILED.value
            transaction.payment_date = datetime.now() if success else None
            db.commit()
            
            # If successful, create FinSight transaction
            if success:
                await create_finsight_transaction(transaction, db)
            
            return {
                "success": True,
                "message": "Mô phỏng thanh toán thành công" if success else "Mô phỏng thanh toán thất bại",
                "transaction_id": transaction_id,
                "status": transaction.payment_status
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Không thể mô phỏng thanh toán"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error simulating payment: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi mô phỏng thanh toán: {str(e)}"
        )


@router.get("/banks")
async def get_supported_banks():
    """
    Lấy danh sách ngân hàng và ví điện tử hỗ trợ
    """
    try:
        banks = mock_vnpay_service.get_supported_banks()
        return {
            "success": True,
            "banks": banks
        }
    except Exception as e:
        logger.error(f"Error getting banks: {str(e)}")
        return {
            "success": False,
            "message": f"Lỗi lấy danh sách ngân hàng: {str(e)}"
        }


async def create_finsight_transaction(vnpay_transaction: VNPayTransaction, db: Session):
    """Create FinSight transaction when VNPay payment is successful"""
    try:
        # Determine transaction category based on order info
        category_id = determine_transaction_category(vnpay_transaction.order_info, db)
        
        # Create transaction record
        transaction = Transaction(
            user_id=vnpay_transaction.user_id,
            amount=float(vnpay_transaction.amount),
            amount_original=str(vnpay_transaction.amount),
            description=vnpay_transaction.order_info,
            transaction_date=vnpay_transaction.payment_date.date(),
            posted_at=vnpay_transaction.payment_date.date(),
            transaction_source=TransactionSource.vnpay_qr,
            merchant_name=extract_merchant_name(vnpay_transaction.order_info),
            category_id=category_id,
            is_verified=True,
            vnpay_transaction_id=vnpay_transaction.id,
            currency="VND"
        )
        
        db.add(transaction)
        db.commit()
        
        logger.info(f"Created FinSight transaction for VNPay: {vnpay_transaction.transaction_id}")
        
    except Exception as e:
        logger.error(f"Error creating FinSight transaction: {str(e)}")
        # Don't raise - we don't want to fail the payment because of this


def determine_transaction_category(order_info: str, db: Session) -> Optional[str]:
    """Determine transaction category based on order info by querying real categories from DB"""
    order_info_lower = order_info.lower()
    
    # Category name mappings for Vietnamese keywords
    category_keywords = {
        "food": ["cà phê", "cafe", "highlands", "coffee house", "trà sữa", "ăn tối", "nhà hàng", "lẩu", "nướng", "trưa", "ăn sáng", "đồ ăn"],
        "utilities": ["tiền điện", "điện", "nước", "internet", "truyền hình", "wifi", "cáp"],
        "transport": ["xăng", "xe", "grab", "gojek", "be", "taxi", "uber", "đi lại"],
        "shopping": ["mua sắm", "co.opmart", "big c", "vinmart", "lotte", "aeon"],
        "entertainment": ["giải trí", "phim", "cinema", "karaoke", "game"],
    }
    
    # Determine which category name to look for
    target_category_name = None
    for category_name, keywords in category_keywords.items():
        if any(keyword in order_info_lower for keyword in keywords):
            target_category_name = category_name
            break
    
    if not target_category_name:
        target_category_name = "other"
    
    # Query the database for matching category (case-insensitive)
    try:
        category = db.query(Category).filter(
            Category.name.ilike(f"%{target_category_name}%"),
            Category.is_active == True
        ).first()
        
        if category:
            return str(category.id)
        
        # Fallback: get any active category as default
        default_category = db.query(Category).filter(
            Category.is_active == True
        ).first()
        
        if default_category:
            return str(default_category.id)
            
    except Exception as e:
        logger.warning(f"Error querying category from DB: {e}")
    
    return None


def extract_merchant_name(order_info: str) -> str:
    """Extract merchant name from order info"""
    # Common Vietnamese merchants
    merchants = [
        "Highlands Coffee", "The Coffee House", "Trung Nguyên Legend",
        "Co.opmart", "Big C", "GO!", "VinMart",
        "Grab", "Gojek", "Be", "Xe ôm",
        "EVN", "EVN HN", "Savico"
    ]
    
    order_info_lower = order_info.lower()
    for merchant in merchants:
        if merchant.lower() in order_info_lower:
            return merchant
    
    return "Không xác định"


async def schedule_payment_expiry(transaction_id: str):
    """Background task to check payment expiry"""
    await asyncio.sleep(900)  # Wait 15 minutes
    
    status_info = mock_vnpay_service.get_transaction_status(transaction_id)
    if status_info and status_info.get("is_expired"):
        logger.info(f"Transaction {transaction_id} expired")
        # Here you could update database status, send notifications, etc.