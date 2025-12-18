"""
Mock VNPay Service for Demo/Testing
Realistic payment flow simulation without actual VNPay integration
"""

import os
import hashlib
import hmac
import uuid
import json
import time
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from urllib.parse import urlencode, quote
import base64
try:
    import qrcode
    HAS_QRCODE = True
except ImportError:
    HAS_QRCODE = False
    print("Warning: qrcode library not installed. QR code generation disabled.")
import io
from dataclasses import dataclass
from enum import Enum
import random
import string


class VNPayStatus(str, Enum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class VNPayBankCode(str, Enum):
    VCB = "VCB"  # Vietcombank
    TCB = "TCB"  # Techcombank
    ACB = "ACB"  # Asia Commercial Bank
    STB = "STB"  # Sacombank
    VTB = "VTB"  # Vietinbank
    MB = "MB"    # Military Bank
    HDB = "HDB"  # HDBank
    VPB = "VPB"  # VPBank
    VAB = "VAB"  # VIB
    DAB = "DAB"  # DongA Bank
    MOMO = "MOMO"  # MoMo E-wallet
    VNPAY = "VNPAY"  # VNPay E-wallet


@dataclass
class VNPayPaymentRequest:
    amount: int
    order_info: str
    order_type: str = "billpayment"
    bank_code: Optional[str] = None
    language: str = "vn"
    user_id: str = ""
    ip_address: str = "127.0.0.1"
    create_date: str = ""
    expire_date: Optional[str] = None


@dataclass
class VNPayTransaction:
    transaction_id: str
    vnpay_transaction_id: str
    amount: int
    order_info: str
    status: VNPayStatus
    bank_code: Optional[str]
    payment_date: Optional[datetime]
    create_date: datetime
    expire_date: datetime
    response_code: str
    transaction_no: Optional[str]


class MockVNPayService:
    """Mock VNPay service for demo purposes"""
    
    def __init__(self):
        # Demo credentials - IN PRODUCTION USE REAL ONES
        self.vnpay_tmn_code = os.getenv("VNPAY_TMN_CODE", "DEMO123456789")
        self.vnpay_secret_key = os.getenv("VNPAY_SECRET_KEY", "DEMO_SECRET_KEY_FOR_TESTING_ONLY")
        self.vnpay_payment_url = "https://demo.vnpayment.vn/paymentv2/vpcpay.html"
        self.api_url = "https://demo.vnpayment.vn/merchant_webapi/api/transaction"
        
        # Mock payment storage
        self.transactions: Dict[str, VNPayTransaction] = {}
        self.payment_urls: Dict[str, str] = {}
        
        # Mock bank processing times (in seconds)
        self.bank_processing_times = {
            "VCB": 2,
            "TCB": 3,
            "ACB": 2,
            "MOMO": 1,
            "VNPAY": 1,
            "default": 5
        }

    def _generate_transaction_id(self) -> str:
        """Generate realistic transaction ID"""
        timestamp = int(time.time())
        random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
        return f"FS{timestamp % 100000:05d}{random_str}"

    def _generate_vnpay_transaction_no(self) -> str:
        """Generate VNPay transaction number"""
        return str(int(time.time()) + random.randint(100000, 999999))

    def _create_secure_hash(self, data: Dict[str, str]) -> str:
        """Create VNPay-style secure hash"""
        # Sort data by key
        sorted_data = sorted(data.items())
        
        # Create hash data string
        hash_data = '&'.join([f"{key}={value}" for key, value in sorted_data if value])
        
        # Add secret key
        hash_data += f"&{self.vnpay_secret_key}"
        
        # Create MD5 hash (VNPay uses MD5)
        return hashlib.md5(hash_data.encode()).hexdigest()

    def _format_amount(self, amount: int) -> str:
        """Format amount for VNPay (no decimal places)"""
        return str(amount)

    def _get_current_vnpay_time(self) -> str:
        """Get current time in VNPay format (yyMMddHHmmss)"""
        now = datetime.now()
        return now.strftime("%y%m%d%H%M%S")

    def create_payment_url(self, request: VNPayPaymentRequest, base_url: str) -> Dict[str, Any]:
        """Create VNPay payment URL with QR code"""
        
        # Generate transaction IDs
        transaction_id = self._generate_transaction_id()
        vnpay_transaction_id = self._generate_vnpay_transaction_no()
        
        # Prepare VNPay parameters
        vnp_create_date = request.create_date or self._get_current_vnpay_time()
        vnp_expire_date = request.expire_date or self._get_expire_time(vnp_create_date)
        
        # VNPay required parameters
        vnp_params = {
            'vnp_Version': '2.1.0',
            'vnp_Command': 'pay',
            'vnp_TmnCode': self.vnpay_tmn_code,
            'vnp_Locale': request.language,
            'vnp_CurrCode': 'VND',
            'vnp_TxnRef': transaction_id,
            'vnp_OrderInfo': request.order_info,
            'vnp_OrderType': request.order_type,
            'vnp_Amount': self._format_amount(request.amount * 100),  # VNPay uses amount * 100
            'vnp_ReturnUrl': f"{base_url}/payment/vnpay/return",
            'vnp_IpAddr': request.ip_address,
            'vnp_CreateDate': vnp_create_date,
            'vnp_ExpireDate': vnp_expire_date
        }
        
        # Add optional bank code
        if request.bank_code:
            vnp_params['vnp_BankCode'] = request.bank_code
        
        # Create secure hash
        secure_hash = self._create_secure_hash(vnp_params)
        vnp_params['vnp_SecureHash'] = secure_hash
        
        # Create payment URL
        payment_url = f"{self.vnpay_payment_url}?{urlencode(vnp_params)}"
        
        # Store transaction
        transaction = VNPayTransaction(
            transaction_id=transaction_id,
            vnpay_transaction_id=vnpay_transaction_id,
            amount=request.amount,
            order_info=request.order_info,
            status=VNPayStatus.PENDING,
            bank_code=request.bank_code,
            payment_date=None,
            create_date=datetime.now(),
            expire_date=self._parse_vnpay_datetime(vnp_expire_date),
            response_code="",
            transaction_no=None
        )
        
        self.transactions[transaction_id] = transaction
        self.payment_urls[transaction_id] = payment_url
        
        # Generate QR code for mobile payment
        qr_data = self._generate_qr_data(vnp_params)
        qr_code_url = self._generate_qr_code(qr_data, base_url)
        
        return {
            "payment_url": payment_url,
            "transaction_id": transaction_id,
            "vnpay_transaction_id": vnpay_transaction_id,
            "qr_code_url": qr_code_url,
            "expires_at": int(transaction.expire_date.timestamp()),
            "amount": request.amount,
            "order_info": request.order_info
        }

    def _generate_qr_data(self, vnp_params: Dict[str, str]) -> str:
        """Generate QR code data for VNPay mobile app"""
        # Simplified QR data for demo
        return json.dumps({
            "vnp_TxnRef": vnp_params["vnp_TxnRef"],
            "vnp_Amount": vnp_params["vnp_Amount"],
            "vnp_OrderInfo": vnp_params["vnp_OrderInfo"],
            "vnp_TmnCode": vnp_params["vnp_TmnCode"]
        })

    def _generate_qr_code(self, qr_data: str, base_url: str) -> str:
        """Generate QR code image and return URL"""
        if not HAS_QRCODE:
            # Return a placeholder if qrcode not available
            svg_data = b'<svg width="200" height="200" xmlns="http://www.w3.org/2000/svg"><rect width="200" height="200" fill="white"/><text x="100" y="100" text-anchor="middle" font-size="12">QR Code</text></svg>'
            return f"data:image/svg+xml;base64,{base64.b64encode(svg_data).decode()}"
            
        try:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(qr_data)
            qr.make(fit=True)
            
            # Create QR code image
            img = qr.make_image(fill_color="black", back_color="white")
            
            # Save to bytes buffer
            buffer = io.BytesIO()
            img.save(buffer, format='PNG')
            img_str = base64.b64encode(buffer.getvalue()).decode()
            
            # Return as data URL
            return f"data:image/png;base64,{img_str}"
        except Exception as e:
            print(f"Error generating QR code: {e}")
            # Return placeholder if QR generation fails
            placeholder_svg = '<svg width="200" height="200" xmlns="http://www.w3.org/2000/svg"><rect width="200" height="200" fill="white"/><text x="100" y="100" text-anchor="middle" font-size="12">QR Error</text></svg>'
            return f"data:image/svg+xml;base64,{base64.b64encode(placeholder_svg.encode()).decode()}"

    def _get_expire_time(self, create_time: str, minutes: int = 15) -> str:
        """Get expire time from create time"""
        create_dt = self._parse_vnpay_datetime(create_time)
        expire_dt = create_dt + timedelta(minutes=minutes)
        return expire_dt.strftime("%y%m%d%H%M%S")

    def _parse_vnpay_datetime(self, vnpay_time: str) -> datetime:
        """Parse VNPay datetime format (yyMMddHHmmss)"""
        return datetime.strptime(vnpay_time, "%y%m%d%H%M%S")

    def process_payment_return(self, vnp_params: Dict[str, str]) -> Dict[str, Any]:
        """Process VNPay return URL parameters"""
        
        transaction_id = vnp_params.get('vnp_TxnRef', '')
        response_code = vnp_params.get('vnp_ResponseCode', '')
        transaction_no = vnp_params.get('vnp_TransactionNo', '')
        secure_hash = vnp_params.get('vnp_SecureHash', '')
        
        # Verify secure hash
        calculated_hash = self._create_secure_hash({
            k: v for k, v in vnp_params.items() 
            if k != 'vnp_SecureHash' and v
        })
        
        if secure_hash != calculated_hash:
            return {
                "success": False,
                "message": "Invalid signature",
                "transaction_id": transaction_id
            }
        
        # Update transaction status
        if transaction_id in self.transactions:
            transaction = self.transactions[transaction_id]
            
            if response_code == "00":
                transaction.status = VNPayStatus.SUCCESS
                transaction.payment_date = datetime.now()
                transaction.transaction_no = transaction_no
            elif response_code == "24":
                transaction.status = VNPayStatus.CANCELLED
            elif response_code == "51":
                transaction.status = VNPayStatus.FAILED
            else:
                transaction.status = VNPayStatus.FAILED
            
            transaction.response_code = response_code
            
            return {
                "success": transaction.status == VNPayStatus.SUCCESS,
                "message": self._get_response_message(response_code),
                "transaction_id": transaction_id,
                "status": transaction.status.value,
                "amount": transaction.amount,
                "order_info": transaction.order_info
            }
        
        return {
            "success": False,
            "message": "Transaction not found",
            "transaction_id": transaction_id
        }

    def _get_response_message(self, response_code: str) -> str:
        """Get response message for response code"""
        messages = {
            "00": "Giao dịch thành công",
            "01": "Giao dịch chưa hoàn tất",
            "02": "Giao dịch bị lỗi",
            "03": "Reversed",
            "04": "Giao dịch đảo-chiều (GD đã bị khớp nghịch)",
            "05": "Xử lý trả kết quả",
            "06": "VNPAY xử lý yêu cầu hoàn tiền",
            "07": "Giao dịch bị nghi ngờ gian lận",
            "08": "Yêu cầu bị từ chối",
            "09": "Yêu cầu bị từ chối - Thẻ/Tài khoản bị khóa",
            "10": "Yêu cầu bị từ chối - Thẻ/Tài khoản chưa đăng ký dịch vụ",
            "11": "Yêu cầu bị từ chối - Sai thông tin thẻ/tài khoản",
            "12": "Yêu cầu bị từ chối - Thẻ/Tài khoản không đủ tiền",
            "13": "Yêu cầu bị từ chối - Sai mã OTP",
            "24": "Khách hàng hủy giao dịch",
            "51": "Kết quả thanh toán thất bại",
            "65": "Tài khoản chưa được kích hoạt",
            "75": "Ngân hàng thanh toán đang bảo trì",
            "99": "Lỗi khác"
        }
        return messages.get(response_code, "Mã lỗi không xác định")

    def get_transaction_status(self, transaction_id: str) -> Optional[Dict[str, Any]]:
        """Get transaction status"""
        if transaction_id in self.transactions:
            transaction = self.transactions[transaction_id]
            return {
                "transaction_id": transaction.transaction_id,
                "vnpay_transaction_id": transaction.vnpay_transaction_id,
                "amount": transaction.amount,
                "order_info": transaction.order_info,
                "status": transaction.status.value,
                "bank_code": transaction.bank_code,
                "payment_date": transaction.payment_date.isoformat() if transaction.payment_date else None,
                "create_date": transaction.create_date.isoformat(),
                "expire_date": transaction.expire_date.isoformat(),
                "is_expired": datetime.now() > transaction.expire_date and transaction.status == VNPayStatus.PENDING
            }
        return None

    def simulate_payment_completion(self, transaction_id: str, success: bool = True) -> bool:
        """Simulate payment completion for testing"""
        if transaction_id in self.transactions:
            transaction = self.transactions[transaction_id]
            
            if transaction.status == VNPayStatus.PENDING:
                if success:
                    transaction.status = VNPayStatus.SUCCESS
                    transaction.payment_date = datetime.now()
                    transaction.transaction_no = self._generate_vnpay_transaction_no()
                    transaction.response_code = "00"
                else:
                    transaction.status = VNPayStatus.FAILED
                    transaction.response_code = "51"
                return True
        return False

    def get_supported_banks(self) -> List[Dict[str, str]]:
        """Get list of supported banks"""
        banks = [
            {"code": "VCB", "name": "Vietcombank", "type": "bank"},
            {"code": "TCB", "name": "Techcombank", "type": "bank"},
            {"code": "ACB", "name": "Ngân hàng Á Châu", "type": "bank"},
            {"code": "STB", "name": "Sacombank", "type": "bank"},
            {"code": "VTB", "name": "Vietinbank", "type": "bank"},
            {"code": "MB", "name": "Military Bank", "type": "bank"},
            {"code": "HDB", "name": "HDBank", "type": "bank"},
            {"code": "VPB", "name": "VPBank", "type": "bank"},
            {"code": "VAB", "name": "VIB", "type": "bank"},
            {"code": "DAB", "name": "DongA Bank", "type": "bank"},
            {"code": "MOMO", "name": "Ví điện tử MoMo", "type": "ewallet"},
            {"code": "VNPAY", "name": "Ví VNPay", "type": "ewallet"}
        ]
        return banks


# Global instance
mock_vnpay_service = MockVNPayService()