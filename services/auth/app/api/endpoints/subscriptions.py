from typing import List

from fastapi import APIRouter

from app.core.subscriptions import get_active_plans
from app.schemas.subscription import SubscriptionPlan


router = APIRouter()


@router.get("/plans", response_model=List[SubscriptionPlan])
async def list_subscription_plans() -> List[SubscriptionPlan]:
    """
    Public endpoint to fetch all active subscription plans.

    Frontend must use this endpoint for pricing display instead of hardcoding plans.
    """
    plans_dict = get_active_plans()
    return [SubscriptionPlan(**plan) for plan in plans_dict]


