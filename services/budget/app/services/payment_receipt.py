"""
Payment Receipt Generator for VNPay Transactions
Creates detailed Vietnamese payment receipts
"""

import json
from datetime import datetime
from typing import Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class PaymentReceipt:
    """Payment receipt data structure"""
    transaction_id: str
    vnpay_transaction_id: str
    amount: int
    order_info: str
    payment_date: datetime
    payment_method: str
    bank_code: Optional[str]
    merchant_name: Optional[str]
    status: str
    fee: int = 0
    currency: str = "VND"


class VNPayReceiptGenerator:
    """Generate payment receipts in Vietnamese format"""
    
    def __init__(self):
        self.company_info = {
            "name": "FinSight Vietnam",
            "address": "123 Nguyễn Trãi, Thanh Xuân, Hà Nội",
            "phone": "1900-1234",
            "email": "support@finsight.vn",
            "tax_code": "1234567890"
        }

    def generate_receipt_html(self, receipt: PaymentReceipt) -> str:
        """Generate HTML receipt for email/printing"""
        
        return f"""
        <!DOCTYPE html>
        <html lang="vi">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Biện lai thanh toán VNPay - {receipt.transaction_id}</title>
            <style>
                body {{
                    font-family: 'Segoe UI', Arial, sans-serif;
                    margin: 0;
                    padding: 20px;
                    background-color: #f5f5f5;
                }}
                .receipt-container {{
                    max-width: 600px;
                    margin: 0 auto;
                    background: white;
                    border-radius: 10px;
                    box-shadow: 0 4px 15px rgba(0,0,0,0.1);
                    overflow: hidden;
                }}
                .receipt-header {{
                    background: linear-gradient(135deg, #0072BC 0%, #004a87 100%);
                    color: white;
                    padding: 30px;
                    text-align: center;
                    position: relative;
                }}
                .receipt-header h1 {{
                    margin: 0;
                    font-size: 28px;
                    font-weight: 300;
                }}
                .receipt-header .logo {{
                    font-size: 24px;
                    margin-bottom: 10px;
                }}
                .receipt-body {{
                    padding: 30px;
                }}
                .info-section {{
                    margin-bottom: 30px;
                }}
                .info-section h3 {{
                    color: #333;
                    border-bottom: 2px solid #0072BC;
                    padding-bottom: 10px;
                    margin-bottom: 15px;
                }}
                .info-row {{
                    display: flex;
                    justify-content: space-between;
                    padding: 8px 0;
                    border-bottom: 1px solid #eee;
                }}
                .info-row:last-child {{
                    border-bottom: none;
                }}
                .info-label {{
                    font-weight: 600;
                    color: #666;
                }}
                .info-value {{
                    font-weight: 500;
                    color: #333;
                }}
                .amount-section {{
                    background: #f8f9fa;
                    padding: 20px;
                    border-radius: 8px;
                    text-align: center;
                    margin: 20px 0;
                }}
                .amount-label {{
                    font-size: 14px;
                    color: #666;
                    margin-bottom: 10px;
                }}
                .amount-value {{
                    font-size: 32px;
                    font-weight: bold;
                    color: #0072BC;
                }}
                .status-success {{
                    background: #d4edda;
                    color: #155724;
                    padding: 15px;
                    border-radius: 8px;
                    text-align: center;
                    font-weight: 600;
                }}
                .footer {{
                    background: #f8f9fa;
                    padding: 20px 30px;
                    text-align: center;
                    font-size: 12px;
                    color: #666;
                    border-top: 1px solid #eee;
                }}
                .watermark {{
                    position: absolute;
                    top: 50%;
                    left: 50%;
                    transform: translate(-50%, -50%) rotate(-45deg);
                    font-size: 100px;
                    color: rgba(255,255,255,0.1);
                    pointer-events: none;
                }}
                .qr-section {{
                    text-align: center;
                    margin: 20px 0;
                }}
                .qr-placeholder {{
                    width: 120px;
                    height: 120px;
                    border: 2px dashed #ccc;
                    display: inline-flex;
                    align-items: center;
                    justify-content: center;
                    color: #999;
                    font-size: 12px;
                }}
                @media print {{
                    body {{ background: white; }}
                    .receipt-container {{ box-shadow: none; }}
                }}
            </style>
        </head>
        <body>
            <div class="receipt-container">
                <div class="receipt-header">
                    <div class="watermark">FINSECURE</div>
                    <div class="logo">💳</div>
                    <h1>BIÊN LAI THANH TOÁN</h1>
                    <p>Hệ thống FinSight Vietnam</p>
                </div>
                
                <div class="receipt-body">
                    <!-- Transaction Info -->
                    <div class="info-section">
                        <h3>📋 Thông tin giao dịch</h3>
                        <div class="info-row">
                            <span class="info-label">Mã giao dịch:</span>
                            <span class="info-value">{receipt.transaction_id}</span>
                        </div>
                        <div class="info-row">
                            <span class="info-label">Mã VNPay:</span>
                            <span class="info-value">{receipt.vnpay_transaction_id}</span>
                        </div>
                        <div class="info-row">
                            <span class="info-label">Thời gian:</span>
                            <span class="info-value">{receipt.payment_date.strftime('%H:%M:%S %d/%m/%Y')}</span>
                        </div>
                        <div class="info-row">
                            <span class="info-label">Trạng thái:</span>
                            <span class="info-value">✅ Thành công</span>
                        </div>
                    </div>
                    
                    <!-- Payment Details -->
                    <div class="info-section">
                        <h3>💰 Chi tiết thanh toán</h3>
                        <div class="info-row">
                            <span class="info-label">Nội dung:</span>
                            <span class="info-value">{receipt.order_info}</span>
                        </div>
                        <div class="info-row">
                            <span class="info-label">Phương thức:</span>
                            <span class="info-value">{self._get_payment_method_name(receipt.payment_method, receipt.bank_code)}</span>
                        </div>
                        {self._get_merchant_info(receipt.merchant_name)}
                    </div>
                    
                    <!-- Amount -->
                    <div class="amount-section">
                        <div class="amount-label">SỐ TIỀN THANH TOÁN</div>
                        <div class="amount-value">{self._format_currency(receipt.amount)}</div>
                    </div>
                    
                    <!-- QR Code Section -->
                    <div class="qr-section">
                        <div class="qr-placeholder">Mã xác thực</div>
                    </div>
                    
                    <!-- Success Message -->
                    <div class="status-success">
                        ✅ Thanh toán thành công! Cảm ơn quý khách đã sử dụng dịch vụ.
                    </div>
                </div>
                
                <!-- Footer -->
                <div class="footer">
                    <p><strong>{self.company_info['name']}</strong></p>
                    <p>Địa chỉ: {self.company_info['address']}</p>
                    <p>Hotline: {self.company_info['phone']} | Email: {self.company_info['email']}</p>
                    <p>Mã số thuế: {self.company_info['tax_code']}</p>
                    <p style="margin-top: 15px; font-style: italic;">Đây là biên lai điện tử, có giá trị pháp lý như biên lai giấy.</p>
                </div>
            </div>
        </body>
        </html>
        """

    def _get_payment_method_name(self, payment_method: str, bank_code: Optional[str] = None) -> str:
        """Get Vietnamese payment method name"""
        if payment_method == "vnpay_qr":
            if bank_code:
                bank_names = {
                    "VCB": "Vietcombank",
                    "TCB": "Techcombank", 
                    "ACB": "Ngân hàng Á Châu",
                    "MOMO": "Ví điện tử MoMo",
                    "VNPAY": "Ví VNPay"
                }
                return f"QR Code {bank_names.get(bank_code, bank_code)}"
            return "QR Code VNPay"
        elif payment_method == "bank_transfer":
            return "Chuyển khoản ngân hàng"
        elif payment_method == "cash":
            return "Tiền mặt"
        else:
            return "Thanh toán trực tuyến"

    def _get_merchant_info(self, merchant_name: Optional[str]) -> str:
        """Get merchant information row"""
        if merchant_name:
            return f"""
                        <div class="info-row">
                            <span class="info-label">Nhà cung cấp:</span>
                            <span class="info-value">{merchant_name}</span>
                        </div>
                    """
        return ""

    def _format_currency(self, amount: int) -> str:
        """Format currency in Vietnamese style"""
        return f"{amount:,} VNĐ"

    def generate_receipt_json(self, receipt: PaymentReceipt) -> Dict[str, Any]:
        """Generate receipt data in JSON format"""
        return {
            "receipt_id": receipt.transaction_id,
            "transaction_id": receipt.transaction_id,
            "vnpay_transaction_id": receipt.vnpay_transaction_id,
            "amount": receipt.amount,
            "formatted_amount": self._format_currency(receipt.amount),
            "order_info": receipt.order_info,
            "payment_date": receipt.payment_date.isoformat(),
            "payment_method": receipt.payment_method,
            "payment_method_name": self._get_payment_method_name(receipt.payment_method, receipt.bank_code),
            "bank_code": receipt.bank_code,
            "merchant_name": receipt.merchant_name,
            "status": receipt.status,
            "fee": receipt.fee,
            "currency": receipt.currency,
            "company": self.company_info,
            "generated_at": datetime.now().isoformat()
        }

    def generate_sms_confirmation(self, receipt: PaymentReceipt) -> str:
        """Generate SMS confirmation message"""
        return f"""FinSight: GD thanh toán thanh cong. Ma GD: {receipt.transaction_id[:8].upper()}. So Tien: {self._format_currency(receipt.amount)}. Noi dung: {receipt.order_info[:30]}...Cam on quy khach!"""

    def generate_email_subject(self, receipt: PaymentReceipt) -> str:
        """Generate email subject"""
        return f"[FinSight] Xác nhận thanh toán thành công - {receipt.transaction_id[:8].upper()}"

    def generate_email_body(self, receipt: PaymentReceipt) -> str:
        """Generate email body"""
        return f"""
Kính gửi Quý khách,

Chúng tôi xin xác nhận giao dịch thanh toán thành công trên hệ thống FinSight Vietnam:

THÔNG TIN GIAO DỊCH:
- Mã giao dịch: {receipt.transaction_id}
- Số tiền: {self._format_currency(receipt.amount)}
- Nội dung: {receipt.order_info}
- Thời gian: {receipt.payment_date.strftime('%H:%M:%S %d/%m/%Y')}
- Phương thức: {self._get_payment_method_name(receipt.payment_method, receipt.bank_code)}

Chi tiết biên lai được đính kèm trong email này. Quý khách có thể sử dụng biên lai này để đối chiếu khi cần thiết.

Cảm ơn Quý khách đã tin tưởng và sử dụng dịch vụ của FinSight Vietnam.

Trân trọng,
Đội ngũ FinSight Vietnam

---
Thông tin liên hệ:
Hotline: {self.company_info['phone']}
Email: {self.company_info['email']}
Website: https://finsight.vn
        """


# Global instance
receipt_generator = VNPayReceiptGenerator()