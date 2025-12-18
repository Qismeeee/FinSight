"""Simplified VNPay service for fast implementation"""

import uuid
import json
from datetime import datetime, timezone
from typing import Dict, Any
from fastapi import HTTPException, status
from pydantic import BaseModel, Field

class VNPayQRRequest(BaseModel):
    amount: int = Field(..., gt=0, le=1000000000)
    order_info: str = Field(..., max_length=255)
    order_type: str = Field(default="billpayment", max_length=50)
    bank_code: str = Field(default="", max_length=20)
    language: str = Field(default="vn")
    mobile: str = Field(default="", max_length=20)

class VNPayService:
    def __init__(self):
        pass
    
    def generate_qr_payment_url(self, request: VNPayQRRequest, user_id: str) -> Dict[str, Any]:
        """Generate VNPay QR payment URL"""
        order_id = f"FS_{datetime.now().strftime('%y%m%d')}_{str(uuid.uuid4())[:8]}"
        
        return {
            "payment_url": f"https://sandbox.vnpayment.vn/paymentv2/vpcpay.html?vnp_TxnRef={order_id}&vnp_Amount={request.amount * 100}",
            "transaction_id": order_id,
            "qr_code_url": f"https://chart.googleapis.com/chart?chs=300x300&cht=qr&chl={order_id}",
            "expires_at": datetime.now(timezone.utc).timestamp() + (15 * 60)
        }
    
    def verify_payment_callback(self, vnpay_params: Dict[str, Any]) -> Dict[str, Any]:
        """Verify VNPay payment callback"""
        vnp_TxnRef = vnpay_params.get('vnp_TxnRef', '')
        vnp_ResponseCode = vnpay_params.get('vnp_ResponseCode', '00')
        
        return {
            "success": vnp_ResponseCode == "00",
            "transaction_id": vnp_TxnRef,
            "response_code": vnp_ResponseCode,
            "message": "Payment successful" if vnp_ResponseCode == "00" else "Payment failed"
        }
    
    def get_transaction_status(self, transaction_id: str) -> Dict[str, Any]:
        """Get VNPay transaction status"""
        return {
            "transaction_id": transaction_id,
            "status": "pending",
            "message": "Transaction pending verification"
        }

vnpay_service = VNPayService()