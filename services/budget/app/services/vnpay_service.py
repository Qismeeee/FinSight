"""VNPay QR Code Integration for Vietnamese Market"""

import hashlib
import hmac
import uuid
import json
import os
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from pydantic import BaseModel, Field
import requests

from ..models.vietnam_models import VNPayTransaction, TransactionSource
from ..core.database import SessionLocal


class VNPayConfig:
    """VNPay configuration from environment variables"""
    
    # VNPay API endpoints (from env or defaults to sandbox)
    VNPAY_API_URL = os.getenv("VNPAY_PAYMENT_URL", "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html")
    VNPAY_QUERY_URL = os.getenv("VNPAY_API_URL", "https://sandbox.vnpayment.vn/merchant_webapi/api/transaction")
    
    # Merchant configuration (MUST be set in production)
    TMN_CODE = os.getenv("VNPAY_TMN_CODE", "")
    SECRET_KEY = os.getenv("VNPAY_SECRET_KEY", "")
    
    # Return URL for payment callback
    RETURN_URL = os.getenv("VNPAY_RETURN_URL", "http://localhost:3000/payment/callback")
    API_URL = os.getenv("VNPAY_API_CALLBACK_URL", "http://localhost:8002/api/v1/vnpay/callback")
    
    # QR code generation settings
    QR_EXPIRY_MINUTES = int(os.getenv("VNPAY_QR_EXPIRY_MINUTES", "15"))
    MAX_AMOUNT = int(os.getenv("VNPAY_MAX_AMOUNT", "1000000000"))  # 1 tỷ VND
    MIN_AMOUNT = int(os.getenv("VNPAY_MIN_AMOUNT", "1000"))  # 1k VND
    
    @classmethod
    def is_configured(cls) -> bool:
        """Check if VNPay is properly configured"""
        return bool(cls.TMN_CODE and cls.SECRET_KEY)


class VNPayQRRequest(BaseModel):
    """VNPay QR payment request model"""
    amount: int = Field(..., gt=0, le=VNPayConfig.MAX_AMOUNT, description="Amount in VND")
    order_info: str = Field(..., max_length=255, description="Order description")
    order_type: str = Field(default="billpayment", max_length=50)
    bank_code: Optional[str] = Field(None, max_length=20)
    language: str = Field(default="vn", regex="^(vn|en)$")
    mobile: Optional[str] = Field(None, max_length=20)


class VNPayTransactionCreate(BaseModel):
    """Model for creating VNPay transaction record"""
    user_id: str
    amount: int
    description: str
    merchant_name: Optional[str]
    category_id: Optional[str]


class VNPayService:
    """VNPay QR integration service"""
    
    def __init__(self):
        self.config = VNPayConfig()
    
    def generate_qr_payment_url(self, request: VNPayQRRequest, user_id: str) -> Dict[str, Any]:
        """
        Generate VNPay QR payment URL
        
        Args:
            request: QR payment request data
            user_id: User ID for tracking
            
        Returns:
            Dictionary containing payment URL and transaction info
        """
        
        # Check if VNPay is configured
        if not VNPayConfig.is_configured():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="VNPay chưa được cấu hình. Vui lòng thiết lập VNPAY_TMN_CODE và VNPAY_SECRET_KEY."
            )
        
        # Generate unique order ID
        order_id = f"FS_{datetime.now().strftime('%y%m%d')}_{str(uuid.uuid4())[:8]}"
        
        # Create transaction record
        transaction_data = {
            "user_id": user_id,
            "vnpay_transaction_id": order_id,
            "vnpay_order_id": order_id,
            "amount": request.amount,
            "description": request.order_info,
            "status": "pending",
            "created_at": datetime.now(timezone.utc),
            "transaction_data": {
                "order_info": request.order_info,
                "order_type": request.order_type,
                "bank_code": request.bank_code,
                "language": request.language,
                "mobile": request.mobile
            }
        }
        
        # Save to database
        db = SessionLocal()
        try:
            vnpay_txn = VNPayTransaction(**transaction_data)
            db.add(vnpay_txn)
            db.commit()
            
            # Generate payment URL
            payment_url = self._build_payment_url(request, order_id)
            
            return {
                "payment_url": payment_url,
                "transaction_id": order_id,
                "qr_code_url": self._generate_qr_code_url(payment_url),
                "expires_at": datetime.now(timezone.utc).timestamp() + (self.config.QR_EXPIRY_MINUTES * 60)
            }
            
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to generate VNPay QR: {str(e)}"
            )
        finally:
            db.close()
    
    def _build_payment_url(self, request: VNPayQRRequest, order_id: str) -> str:
        """Build VNPay payment URL with parameters"""
        
        # Base parameters
        params = {
            "vnp_Version": "2.1.0",
            "vnp_Command": "pay",
            "vnp_TmnCode": self.config.TMN_CODE,
            "vnp_Locale": request.language,
            "vnp_CurrCode": "VND",
            "vnp_TxnRef": order_id,
            "vnp_OrderInfo": request.order_info,
            "vnp_OrderType": request.order_type,
            "vnp_Amount": request.amount * 100,  # Convert to cents
            "vnp_ReturnUrl": self.config.RETURN_URL,
            "vnp_IpAddr": "127.0.0.1",  # Should get real IP
            "vnp_CreateDate": datetime.now().strftime('%Y%m%d%H%M%S')
        }
        
        # Optional parameters
        if request.bank_code:
            params["vnp_BankCode"] = request.bank_code
        
        # Sort parameters for signature
        sorted_params = sorted(params.items())
        
        # Create signature string
        sign_data = "&".join([f"{key}={value}" for key, value in sorted_params])
        signature = hmac.new(
            self.config.SECRET_KEY.encode('utf-8'),
            sign_data.encode('utf-8'),
            hashlib.sha512
        ).hexdigest()
        
        # Add signature to parameters
        params["vnp_SecureHash"] = signature
        
        # Build URL
        query_string = "&".join([f"{key}={value}" for key, value in params.items()])
        return f"{self.config.VNPAY_API_URL}?{query_string}"
    
    def _generate_qr_code_url(self, payment_url: str) -> str:
        """
        Generate QR code image URL from payment URL
        
        In production, you'd use a QR code generation service
        This is a placeholder implementation
        """
        # Using Google Charts API for demo (replace with production QR service)
        encoded_url = requests.utils.quote(payment_url)
        return f"https://chart.googleapis.com/chart?chs=300x300&cht=qr&chl={encoded_url}"
    
    def verify_payment_callback(self, vnpay_params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Verify VNPay payment callback
        
        Args:
            vnpay_params: Parameters from VNPay callback
            
        Returns:
            Verification result and transaction details
        """
        
        # Extract key parameters
        vnp_TxnRef = vnpay_params.get('vnp_TxnRef')
        vnp_ResponseCode = vnpay_params.get('vnp_ResponseCode')
        vnp_TransactionNo = vnpay_params.get('vnp_TransactionNo')
        vnp_SecureHash = vnpay_params.get('vnp_SecureHash')
        
        if not all([vnp_TxnRef, vnp_ResponseCode, vnp_SecureHash]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid VNPay callback parameters"
            )
        
        # Verify signature
        received_hash = vnp_SecureHash
        calculated_hash = self._calculate_response_hash(vnpay_params)
        
        if received_hash != calculated_hash:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid signature"
            )
        
        # Update transaction in database
        db = SessionLocal()
        try:
            vnpay_txn = db.query(VNPayTransaction).filter(
                VNPayTransaction.vnpay_transaction_id == vnp_TxnRef
            ).first()
            
            if not vnpay_txn:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Transaction not found"
                )
            
            # Update transaction status
            vnpay_txn.status = "processed" if vnp_ResponseCode == "00" else "error"
            vnpay_txn.processed_at = datetime.now(timezone.utc)
            vnpay_txn.transaction_data["vnpay_response"] = vnpay_params
            
            db.commit()
            
            return {
                "success": vnp_ResponseCode == "00",
                "transaction_id": vnp_TxnRef,
                "vnpay_transaction_no": vnp_TransactionNo,
                "response_code": vnp_ResponseCode,
                "message": "Payment successful" if vnp_ResponseCode == "00" else "Payment failed"
            }
            
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to process callback: {str(e)}"
            )
        finally:
            db.close()
    
    def _calculate_response_hash(self, vnpay_params: Dict[str, Any]) -> str:
        """Calculate hash for VNPay response verification"""
        
        # Remove vnp_SecureHash from params
        params = {k: v for k, v in vnpay_params.items() if k != 'vnp_SecureHash'}
        
        # Sort parameters
        sorted_params = sorted(params.items())
        
        # Create signature string
        sign_data = "&".join([f"{key}={value}" for key, value in sorted_params if value])
        
        # Calculate hash
        return hmac.new(
            self.config.SECRET_KEY.encode('utf-8'),
            sign_data.encode('utf-8'),
            hashlib.sha512
        ).hexdigest()
    
    def get_transaction_status(self, transaction_id: str) -> Dict[str, Any]:
        """
        Get VNPay transaction status
        
        Args:
            transaction_id: VNPay transaction ID
            
        Returns:
            Transaction status and details
        """
        
        db = SessionLocal()
        try:
            vnpay_txn = db.query(VNPayTransaction).filter(
                VNPayTransaction.vnpay_transaction_id == transaction_id
            ).first()
            
            if not vnpay_txn:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Transaction not found"
                )
            
            return {
                "transaction_id": vnpay_txn.vnpay_transaction_id,
                "status": vnpay_txn.status,
                "amount": vnpay_txn.transaction_data.get("amount"),
                "description": vnpay_txn.transaction_data.get("description"),
                "created_at": vnpay_txn.created_at,
                "processed_at": vnpay_txn.processed_at,
                "error_message": vnpay_txn.error_message
            }
            
        finally:
            db.close()


# Global VNPay service instance
vnpay_service = VNPayService()


def create_transaction_from_vnpay(vnpay_transaction: VNPayTransaction, db: Session) -> Optional[str]:
    """
    Create a regular transaction from VNPay transaction
    
    Args:
        vnpay_transaction: VNPay transaction record
        db: Database session
        
    Returns:
        Transaction ID if successful, None otherwise
    """
    
    try:
        from ..models.transaction import Transaction
        
        # Create regular transaction
        transaction = Transaction(
            user_id=vnpay_transaction.user_id,
            description=vnpay_transaction.transaction_data.get("description", "VNPay Payment"),
            amount=str(vnpay_transaction.transaction_data.get("amount", 0)),
            amount_numeric=vnpay_transaction.transaction_data.get("amount", 0),
            transaction_date=vnpay_transaction.transaction_date.date() if vnpay_transaction.transaction_date else datetime.now().date(),
            posted_at=vnpay_transaction.transaction_date.date() if vnpay_transaction.transaction_date else datetime.now().date(),
            transaction_source=TransactionSource.vnpay_qr,
            vnpay_transaction_id=vnpay_transaction.id,
            currency="VND",
            is_verified=True
        )
        
        db.add(transaction)
        db.commit()
        
        return str(transaction.id)
        
    except Exception as e:
        db.rollback()
        print(f"Error creating transaction from VNPay: {e}")
        return None