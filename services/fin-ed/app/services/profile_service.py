"""
Profile Service - Aggregates user data from Auth, Budget, and Memory services.
Provides enriched user profiles for personalized AI responses.
Implements graceful degradation when external services are unavailable.
"""

import json
import logging
from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, Any, List

import redis.asyncio as redis

from app.core.config import settings
from app.services.auth_client import AuthClient
from app.services.budget_client import BudgetClient

logger = logging.getLogger(__name__)

PROFILE_CACHE_TTL = 300  # 5 minutes
PROFILE_CACHE_PREFIX = "profile:"
PREFERENCES_CACHE_PREFIX = "user_prefs:"


def _derive_age_group(age: Optional[int]) -> str:
    """Derive age group from numeric age."""
    if age is None:
        return "unknown"
    if age < 23:
        return "young_adult"
    elif age < 35:
        return "adult"
    elif age < 55:
        return "middle_aged"
    else:
        return "senior"


@dataclass
class EnrichedUserProfile:
    """Aggregated user profile from multiple services."""
    
    user_id: str
    # From Auth
    email: str = ""
    name: str = ""
    age: Optional[int] = None
    # Derived
    age_group: str = "unknown"
    # From Budget aggregates
    monthly_income_estimate: float = 0.0
    avg_monthly_expense: float = 0.0
    top_categories: List[Dict[str, Any]] = field(default_factory=list)
    budget_status: List[Dict[str, Any]] = field(default_factory=list)
    # From Memory
    risk_tolerance: str = "medium"
    investment_experience: str = "beginner"
    financial_goals: List[str] = field(default_factory=list)
    preferences: Dict[str, Any] = field(default_factory=dict)
    # Metadata
    data_sources: List[str] = field(default_factory=list)
    is_degraded: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EnrichedUserProfile":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class ProfileService:
    """
    Aggregates user data from Auth, Budget, and Memory services.
    Provides caching via Redis for performance.
    Implements graceful degradation when services are unavailable.
    """
    
    def __init__(
        self,
        auth_client: Optional[AuthClient] = None,
        budget_client: Optional[BudgetClient] = None,
        redis_client: Optional[redis.Redis] = None
    ):
        self.auth_client = auth_client or AuthClient()
        self.budget_client = budget_client or BudgetClient()
        self._redis: Optional[redis.Redis] = redis_client
        self._owns_clients = auth_client is None or budget_client is None
    
    async def _get_redis(self) -> Optional[redis.Redis]:
        """Get or create Redis connection."""
        if self._redis is None:
            try:
                self._redis = redis.from_url(
                    settings.REDIS_URL,
                    encoding="utf-8",
                    decode_responses=True
                )
                await self._redis.ping()
            except Exception as e:
                logger.warning(f"Redis connection failed: {e}")
                self._redis = None
        return self._redis
    
    async def close(self) -> None:
        """Close all client connections."""
        if self._owns_clients:
            await self.auth_client.close()
            await self.budget_client.close()
        if self._redis:
            await self._redis.aclose()
    
    async def _get_cached_profile(self, user_id: str) -> Optional[EnrichedUserProfile]:
        """Get profile from cache if available."""
        redis_client = await self._get_redis()
        if not redis_client:
            return None
        
        try:
            cached = await redis_client.get(f"{PROFILE_CACHE_PREFIX}{user_id}")
            if cached:
                data = json.loads(cached)
                logger.debug(f"Profile cache hit for user {user_id}")
                return EnrichedUserProfile.from_dict(data)
        except Exception as e:
            logger.warning(f"Cache read error: {e}")
        
        return None
    
    async def _cache_profile(self, profile: EnrichedUserProfile) -> None:
        """Cache profile in Redis."""
        redis_client = await self._get_redis()
        if not redis_client:
            return
        
        try:
            await redis_client.setex(
                f"{PROFILE_CACHE_PREFIX}{profile.user_id}",
                PROFILE_CACHE_TTL,
                json.dumps(profile.to_dict())
            )
            logger.debug(f"Cached profile for user {profile.user_id}")
        except Exception as e:
            logger.warning(f"Cache write error: {e}")
    
    async def _get_user_memory(self, user_id: str) -> Dict[str, Any]:
        """
        Get user preferences/memory from Redis.
        Memory is stored directly in Redis by the chat system.
        """
        redis_client = await self._get_redis()
        if not redis_client:
            return {}
        
        try:
            cached = await redis_client.get(f"{PREFERENCES_CACHE_PREFIX}{user_id}")
            if cached:
                return json.loads(cached)
        except Exception as e:
            logger.warning(f"Memory read error: {e}")
        
        return {}
    
    def _build_profile(
        self,
        user_id: str,
        auth_data: Optional[Dict[str, Any]],
        budget_data: Optional[Dict[str, Any]],
        memory_data: Optional[Dict[str, Any]],
        data_sources: List[str]
    ) -> EnrichedUserProfile:
        """
        Build profile from available data sources.
        Returns partial profile if some sources failed.
        """
        profile = EnrichedUserProfile(user_id=user_id)
        
        # Apply auth data if available
        if auth_data:
            profile.email = auth_data.get("email", "")
            profile.name = auth_data.get("name", auth_data.get("full_name", ""))
            profile.age = auth_data.get("age")
            profile.age_group = _derive_age_group(profile.age)
        
        # Apply budget data if available
        if budget_data:
            profile.monthly_income_estimate = float(
                budget_data.get("monthly_income", 0) or 
                budget_data.get("monthly_income_estimate", 0) or 0
            )
            profile.avg_monthly_expense = float(
                budget_data.get("avg_expense", 0) or 
                budget_data.get("avg_monthly_expense", 0) or 0
            )
            profile.top_categories = budget_data.get("top_categories", [])
            profile.budget_status = budget_data.get("budget_status", [])
        
        # Apply memory data if available
        if memory_data:
            profile.risk_tolerance = memory_data.get("risk_tolerance", "medium")
            profile.investment_experience = memory_data.get(
                "investment_experience", "beginner"
            )
            profile.financial_goals = memory_data.get("financial_goals", [])
            profile.preferences = memory_data.get("preferences", {})
        
        profile.data_sources = data_sources
        
        # Mark as degraded if any expected source failed
        expected_sources = {"auth", "budget"}
        actual_sources = set(data_sources) & expected_sources
        profile.is_degraded = len(actual_sources) < len(expected_sources)
        
        return profile
    
    async def get_enriched_profile(
        self,
        user_id: str,
        skip_cache: bool = False
    ) -> EnrichedUserProfile:
        """
        Get enriched user profile aggregating data from all services.
        Implements graceful degradation - returns partial data if some services fail.
        
        Args:
            user_id: User ID to fetch profile for
            skip_cache: Skip cache lookup and force fresh fetch
            
        Returns:
            EnrichedUserProfile with data from all available sources
        """
        if not skip_cache:
            cached = await self._get_cached_profile(user_id)
            if cached:
                return cached
        
        data_sources: List[str] = []
        
        # Fetch from Auth service - graceful failure
        auth_data: Optional[Dict[str, Any]] = None
        try:
            auth_data = await self.auth_client.get_user_profile(user_id)
            if auth_data:
                data_sources.append("auth")
        except Exception as e:
            logger.warning(
                f"Auth profile fetch failed for user {user_id}: {e}",
                exc_info=True
            )
        
        # Fetch from Budget service - graceful failure
        budget_data: Optional[Dict[str, Any]] = None
        try:
            budget_data = await self.budget_client.get_user_aggregates(user_id)
            if budget_data:
                data_sources.append("budget")
        except Exception as e:
            logger.warning(
                f"Budget aggregates fetch failed for user {user_id}: {e}",
                exc_info=True
            )
        
        # Fetch from Memory (Redis) - graceful failure
        memory_data: Optional[Dict[str, Any]] = None
        try:
            memory_data = await self._get_user_memory(user_id)
            if memory_data:
                data_sources.append("memory")
        except Exception as e:
            logger.warning(
                f"Memory fetch failed for user {user_id}: {e}",
                exc_info=True
            )
        
        # Build profile from available data
        profile = self._build_profile(
            user_id, auth_data, budget_data, memory_data, data_sources
        )
        
        # Log degraded state if applicable
        if profile.is_degraded:
            logger.warning(
                f"Profile for user {user_id} is degraded. "
                f"Available sources: {data_sources}, "
                f"Missing: {set(['auth', 'budget']) - set(data_sources)}"
            )
        else:
            logger.info(
                f"Built enriched profile for user {user_id}, "
                f"sources: {data_sources}"
            )
        
        # Cache the profile (even if degraded, for short-term use)
        await self._cache_profile(profile)
        
        return profile
    
    async def get_budget_context(
        self,
        user_id: str,
        time_range: str = "month"
    ) -> Dict[str, Any]:
        """
        Get budget context for AI personalization.
        Implements graceful degradation for partial data.
        
        Args:
            user_id: User ID
            time_range: Time range for transactions (day, week, month, year)
            
        Returns:
            Dict with budget summary and recent transactions
        """
        context: Dict[str, Any] = {
            "has_data": False,
            "aggregates": None,
            "recent_transactions": [],
            "is_degraded": False,
            "available_data": []
        }
        
        # Get aggregates - graceful failure
        try:
            aggregates = await self.budget_client.get_user_aggregates(user_id)
            if aggregates:
                context["aggregates"] = aggregates
                context["has_data"] = True
                context["available_data"].append("aggregates")
        except Exception as e:
            logger.warning(
                f"Failed to fetch budget aggregates for user {user_id}: {e}"
            )
            context["is_degraded"] = True
        
        # Get recent transactions - graceful failure
        try:
            transactions = await self.budget_client.get_user_transactions(
                user_id,
                limit=50,
                time_range=time_range
            )
            if transactions:
                context["recent_transactions"] = transactions
                context["has_data"] = True
                context["available_data"].append("transactions")
        except Exception as e:
            logger.warning(
                f"Failed to fetch transactions for user {user_id}: {e}"
            )
            context["is_degraded"] = True
        
        if context["is_degraded"]:
            logger.warning(
                f"Budget context for user {user_id} is degraded. "
                f"Available: {context['available_data']}"
            )
        
        return context
    
    async def update_user_preferences(
        self,
        user_id: str,
        preferences: Dict[str, Any]
    ) -> None:
        """
        Update user preferences in memory store.
        
        Args:
            user_id: User ID
            preferences: Dict of preferences to update (merged with existing)
        """
        redis_client = await self._get_redis()
        if not redis_client:
            logger.warning("Cannot update preferences: Redis unavailable")
            return
        
        try:
            # Get existing preferences
            existing = await self._get_user_memory(user_id)
            
            # Merge preferences
            if "preferences" not in existing:
                existing["preferences"] = {}
            existing["preferences"].update(preferences.get("preferences", preferences))
            
            # Update top-level fields if provided
            for key in ["risk_tolerance", "investment_experience", "financial_goals"]:
                if key in preferences:
                    existing[key] = preferences[key]
            
            # Save back
            await redis_client.set(
                f"{PREFERENCES_CACHE_PREFIX}{user_id}",
                json.dumps(existing)
            )
            
            # Invalidate profile cache
            await redis_client.delete(f"{PROFILE_CACHE_PREFIX}{user_id}")
            
            logger.info(f"Updated preferences for user {user_id}")
            
        except Exception as e:
            logger.error(f"Failed to update preferences: {e}")
            raise
    
    async def __aenter__(self) -> "ProfileService":
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()


# Singleton instance for dependency injection
_profile_service: Optional[ProfileService] = None


async def get_profile_service() -> ProfileService:
    """Get or create ProfileService singleton."""
    global _profile_service
    if _profile_service is None:
        _profile_service = ProfileService()
    return _profile_service
