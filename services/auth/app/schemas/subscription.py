from typing import List, Optional

from pydantic import BaseModel


class SubscriptionPlan(BaseModel):
    code: str
    name: str
    price_monthly: int
    currency: str
    period: str
    description: str
    features: List[str]
    cta: str
    popular: bool
    sort_order: int
    badge_note: Optional[str] = None

    class Config:
        from_attributes = True


