"""Vietnamese categories and default data seeding"""

from sqlalchemy.orm import Session
from sqlalchemy import text
from datetime import datetime
import uuid


def create_vietnam_categories(db: Session):
    """Create Vietnam-specific transaction categories"""
    
    categories = [
        # Level 1 - Main Categories
        {
            "name_vi": "Ăn uống & Đồ ăn",
            "name_en": "Food & Dining",
            "description_vi": "Chi tiêu cho đồ ăn, nhà hàng, cà phê",
            "description_en": "Spending on food, restaurants, coffee",
            "parent_id": None,
            "level": 1,
            "icon": "restaurant",
            "color": "#FF6B6B",
            "is_system": True,
            "mcc_codes": [5812, 5814, 5462, 5499, 5813, 5411, 5422, 5441, 5451],
            "vietnam_merchants": ["Highlands Coffee", "The Coffee House", "Starbucks", "Phở 24", "Lẩu", "Đồ ăn vặt"]
        },
        {
            "name_vi": "Di chuyển & Giao thông",
            "name_en": "Transportation",
            "description_vi": "Chi tiêu cho xe cộ, xăng dầu, taxi, công cộng",
            "description_en": "Spending on vehicles, fuel, taxi, public transport",
            "parent_id": None,
            "level": 1,
            "icon": "directions_car",
            "color": "#45B7D1",
            "is_system": True,
            "mcc_codes": [4111, 4112, 4121, 4131, 4784, 5541, 5542, 7512],
            "vietnam_merchants": ["Grab", "Gojek", "Taxi", "Xe bus", "Xăng dầu", "Bảo Hiểm"]
        },
        {
            "name_vi": "Mua sắm & Tiêu dùng",
            "name_en": "Shopping & Retail",
            "description_vi": "Mua sắm quần áo, đồ dùng cá nhân, tiện lợi",
            "description_en": "Shopping for clothes, personal items, convenience goods",
            "parent_id": None,
            "level": 1,
            "icon": "shopping_bag",
            "color": "#4ECDC4",
            "is_system": True,
            "mcc_codes": [5311, 5310, 5331, 5399, 5231, 5251, 5261, 5271, 5281],
            "vietnam_merchants": ["VinMart", "Co.opmart", "Big C", "Lotteria", "Shoppee", "Lazada"]
        },
        {
            "name_vi": "Hóa đơn & Tiện ích",
            "name_en": "Bills & Utilities",
            "description_vi": "Tiền điện, nước, internet, điện thoại, thuê nhà",
            "description_en": "Electricity, water, internet, phone, rent payments",
            "parent_id": None,
            "level": 1,
            "icon": "receipt",
            "color": "#FECA57",
            "is_system": True,
            "mcc_codes": [4900, 4812, 4813, 4814, 4899, 5211],
            "vietnam_merchants": ["EVN", "Savico", "Viettel", "FPT", "Vinaphone"]
        },
        {
            "name_vi": "Giải trí & Nghỉ dưỡng",
            "name_en": "Entertainment & Leisure",
            "description_vi": "Xem phim, du lịch, thể thao, giải trí",
            "description_en": "Movies, travel, sports, entertainment",
            "parent_id": None,
            "level": 1,
            "icon": "movie",
            "color": "#96CEB4",
            "is_system": True,
            "mcc_codes": [7832, 7841, 7922, 7991, 7994, 7997, 7998, 7999],
            "vietnam_merchants": ["CGV", "BHD Star", "Cineplex", "Du lịch", "Khách sạn"]
        },
        {
            "name_vi": "Y tế & Chăm sóc sức khỏe",
            "name_en": "Healthcare & Wellness",
            "description_vi": "Bệnh viện, thuốc, bảo hiểm, chăm sóc cá nhân",
            "description_en": "Hospital, medicine, insurance, personal care",
            "parent_id": None,
            "level": 1,
            "icon": "local_hospital",
            "color": "#FF9FF3",
            "is_system": True,
            "mcc_codes": [4119, 5122, 5975, 5976, 5977, 5978, 8099],
            "vietnam_merchants": ["Bệnh viện", "Nhà thuốc", "FPT Shop", "Thegioididong"]
        },
        {
            "name_vi": "Giáo dục & Học tập",
            "name_en": "Education & Learning",
            "description_vi": "Học phí, sách, khóa học, tài liệu",
            "description_en": "Tuition, books, courses, materials",
            "parent_id": None,
            "level": 1,
            "icon": "school",
            "color": "#54A0FF",
            "is_system": True,
            "mcc_codes": [8211, 8220, 8241, 8244, 8249, 8299, 8398],
            "vietnam_merchants": ["Fahasa", "Nhi Đồng", "Trung tâm Anh ngữ", "Luyện thi"]
        },
        {
            "name_vi": "Thu nhập & Lương",
            "name_en": "Income & Salary",
            "description_vi": "Lương, thưởng, thu nhập thêm, đầu tư",
            "description_en": "Salary, bonuses, additional income, investments",
            "parent_id": None,
            "level": 1,
            "icon": "account_balance",
            "color": "#00D2D3",
            "is_system": True,
            "mcc_codes": [6536, 6538, 6540],
            "vietnam_merchants": ["Công ty", "Freelance", "Đầu tư", "Kinh doanh"]
        },
        {
            "name_vi": "Chuyển tiền & Giao dịch",
            "name_en": "Transfers & Payments",
            "description_vi": "Chuyển khoản, thanh toán, trả nợ",
            "description_en": "Transfers, payments, debt repayment",
            "parent_id": None,
            "level": 1,
            "icon": "swap_horiz",
            "color": "#A29BFE",
            "is_system": True,
            "mcc_codes": [6538, 6540, 6536, 6012],
            "vietnam_merchants": ["Chuyển khoản", "Thanh toán hóa đơn", "Trả góp"]
        },
        {
            "name_vi": "Khác & Chưa phân loại",
            "name_en": "Other & Uncategorized",
            "description_vi": "Các khoản chi tiêu khác chưa phân loại",
            "description_en": "Other uncategorized expenses",
            "parent_id": None,
            "level": 1,
            "icon": "category",
            "color": "#C4C4C4",
            "is_system": True,
            "mcc_codes": [],
            "vietnam_merchants": ["Khác"]
        }
    ]
    
    # Insert categories into database
    for cat_data in categories:
        category = {
            "id": str(uuid.uuid4()),
            "name_vi": cat_data["name_vi"],
            "name_en": cat_data.get("name_en"),
            "description_vi": cat_data.get("description_vi"),
            "description_en": cat_data.get("description_en"),
            "parent_id": cat_data.get("parent_id"),
            "level": cat_data.get("level", 1),
            "mcc_codes": cat_data.get("mcc_codes", []),
            "vietnam_merchants": cat_data.get("vietnam_merchants", []),
            "icon": cat_data.get("icon"),
            "color": cat_data.get("color"),
            "is_system": cat_data.get("is_system", False),
            "is_active": True,
            "sort_order": cat_data.get("sort_order", 0),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }
        
        db.execute(text("""
            INSERT INTO vietnam_categories (
                id, name_vi, name_en, description_vi, description_en, parent_id, level,
                mcc_codes, vietnam_merchants, icon, color, is_system, is_active, sort_order,
                created_at, updated_at
            ) VALUES (
                :id, :name_vi, :name_en, :description_vi, :description_en, :parent_id, :level,
                :mcc_codes, :vietnam_merchants, :icon, :color, :is_system, :is_active, :sort_order,
                :created_at, :updated_at
            )
        """), category)
    
    db.commit()


def create_vietnam_banks(db: Session):
    """Create Vietnam bank list for account setup"""
    
    vietnam_banks = [
        {"code": "VCB", "name": "Vietcombank", "full_name": "Ngân hàng TMCP Ngoại thương Việt Nam"},
        {"code": "TCB", "name": "Techcombank", "full_name": "Ngân hàng TMCP Kỹ thương Việt Nam"},
        {"code": "STB", "name": "Sacombank", "full_name": "Ngân hàng TMCP Sài Gòn Thương Tín"},
        {"code": "VTB", "name": "VietinBank", "full_name": "Ngân hàng TMCP Công Thương Việt Nam"},
        {"code": "MB", "name": "MB Bank", "full_name": "Ngân hàng Quân đội"},
        {"code": "VAB", "name": "VPBank", "full_name": "Ngân hàng TMCP Việt Nam Thịnh Vượng"},
        {"code": "ACB", "name": "ACB", "full_name": "Ngân hàng TMCP Á Châu"},
        {"code": "HDB", "name": "HDBank", "full_name": "Ngân hàng TMCP Phát triển Nhà Đồng bằng sông Cửu Long"},
        {"code": "TCB", "name": "TPBank", "full_name": "Ngân hàng TMCP Tiên Phong"},
        {"code": "NAB", "name": "NamABank", "full_name": "Ngân hàng TMCP Nam Á"},
        {"code": "MSB", "name": "MSB", "full_name": "Ngân hàng TMCP Hàng hải Việt Nam"},
        {"code": "VBB", "name": "VietBank", "full_name": "Ngân hàng TMCP Việt Nam Thương Tín"},
        {"code": "OJB", "name": "OceanBank", "full_name": "Ngân hàng TMCP Đại Dương"},
        {"code": "PGB", "name": "PGBank", "full_name": "Ngân hàng TMCP Xăng dầu Petrolimex"},
        {"code": "CBB", "name": "CIMB", "full_name": "Ngân hàng TMCP CIMB Việt Nam"},
        {"code": "VAY", "name": "Agribank", "full_name": "Ngân hàng Nông nghiệp và Phát triển Nông thôn Việt Nam"},
        {"code": "BIDV", "name": "BIDV", "full_name": "Ngân hàng Đầu tư và Phát triển Việt Nam"}
    ]
    
    return vietnam_banks


def create_vietnam_ewallets(db: Session):
    """Create Vietnam e-wallet list"""
    
    ewallets = [
        {"code": "VNPAY", "name": "VNPay", "full_name": "Ví điện tử VNPay"},
        {"code": "MOMO", "name": "MoMo", "full_name": "Ví điện tử MoMo"},
        {"code": "ZALOPAY", "name": "ZaloPay", "full_name": "Ví điện tử ZaloPay"},
        {"code": "SHOPEEPAY", "name": "ShopeePay", "full_name": "Ví điện tử ShopeePay"},
        {"code": "VIETTELPAY", "name": "Viettel Pay", "full_name": "Ví điện tử Viettel Pay"},
        {"code": "AIRPAY", "name": "AirPay", "full_name": "Ví điện tử AirPay"},
        {"code": "VTCPAY", "name": "VTC Pay", "full_name": "Ví điện tử VTC Pay"},
        {"code": "WALLET", "name": "Appota Pay", "full_name": "Ví điện tử Appota Pay"}
    ]
    
    return ewallets


def seed_default_data(db: Session):
    """Seed all Vietnam-specific default data"""
    
    try:
        # Create categories
        create_vietnam_categories(db)
        
        # Get bank and e-wallet lists for reference
        banks = create_vietnam_banks(db)
        ewallets = create_vietnam_ewallets(db)
        
        print(f"✅ Created Vietnam categories")
        print(f"📋 Available banks: {len(banks)}")
        print(f"💳 Available e-wallets: {len(ewallets)}")
        
        return {
            "categories_created": True,
            "banks": banks,
            "ewallets": ewallets
        }
        
    except Exception as e:
        print(f"❌ Error seeding default data: {e}")
        db.rollback()
        raise


if __name__ == "__main__":
    from ..core.database import SessionLocal
    
    db = SessionLocal()
    try:
        result = seed_default_data(db)
        print("✅ Vietnam default data seeded successfully!")
    finally:
        db.close()