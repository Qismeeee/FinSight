from typing import List, Dict, Any, Optional


# Central subscription plan configuration for the system.
# This is the single source of truth for plans; frontend must never hardcode plans.
_SUBSCRIPTION_PLANS: List[Dict[str, Any]] = [
    {
        "code": "free",
        "name": "Miễn phí",
        "price_monthly": 0,
        "currency": "VND",
        "period": "/tháng",
        "description": "Hoàn hảo để bắt đầu quản lý tài chính cá nhân",
        "features": [
            "Tối đa 100 giao dịch/tháng",
            "2 thành viên gia đình",
            "Báo cáo cơ bản",
            "AI tư vấn giới hạn",
            "Hỗ trợ email",
        ],
        "cta": "Bắt đầu miễn phí",
        "popular": False,
        "sort_order": 1,
        "is_active": True,
        "badge_note": None,
    },
    {
        "code": "pro",
        "name": "Pro",
        "price_monthly": 99000,
        "currency": "VND",
        "period": "/tháng",
        "description": "Dành cho gia đình muốn quản lý tài chính chuyên nghiệp",
        "features": [
            "Không giới hạn giao dịch",
            "Tối đa 5 thành viên",
            "Báo cáo chi tiết & xuất file",
            "AI tư vấn không giới hạn",
            "Mục tiêu tiết kiệm nâng cao",
            "Hỗ trợ ưu tiên",
        ],
        "cta": "Chọn gói Pro",
        "popular": True,
        "sort_order": 2,
        "is_active": True,
        "badge_note": "⚡ Tiết kiệm 20% khi thanh toán theo năm",
    },
    {
        "code": "business",
        "name": "Business",
        "price_monthly": 299000,
        "currency": "VND",
        "period": "/tháng",
        "description": "Giải pháp toàn diện cho doanh nghiệp gia đình",
        "features": [
            "Tất cả tính năng Pro",
            "Không giới hạn thành viên",
            "Quản lý đa chi nhánh",
            "API tích hợp",
            "Báo cáo tùy chỉnh",
            "Hỗ trợ 24/7",
        ],
        "cta": "Liên hệ tư vấn",
        "popular": False,
        "sort_order": 3,
        "is_active": True,
        "badge_note": None,
    },
]


def get_active_plans() -> List[Dict[str, Any]]:
    """Return all active plans sorted by sort_order."""
    active = [p for p in _SUBSCRIPTION_PLANS if p.get("is_active", True)]
    return sorted(active, key=lambda p: p.get("sort_order", 0))


def get_plan_codes() -> List[str]:
    """Return list of valid plan codes."""
    return [p["code"] for p in get_active_plans()]


def normalize_subscription_tier(tier: Optional[str]) -> str:
    """
    Normalize and validate subscription tier coming from clients.
    Falls back to 'free' if tier is missing or invalid.
    """
    if not tier:
        return "free"
    tier_normalized = tier.strip().lower()
    valid_codes = set(get_plan_codes())
    if tier_normalized not in valid_codes:
        return "free"
    return tier_normalized


