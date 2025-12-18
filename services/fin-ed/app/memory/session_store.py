"""
Redis-based session and working memory store.

Handles:
- session:{session_id}:history - last N messages (list)
- user:{user_id}:profile_cache - cached enriched profile (hash)
- task:{task_id}:state - working memory for multi-step tasks (hash)
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import redis.asyncio as redis

from .models import SessionHistory, TaskStatus, UserProfile

logger = logging.getLogger(__name__)


class SessionStore:
    """Redis-based store for session and working memory."""

    # Key prefixes
    SESSION_HISTORY_PREFIX = "session"
    USER_PROFILE_PREFIX = "user"
    TASK_STATE_PREFIX = "task"

    # Defaults
    DEFAULT_HISTORY_LIMIT = 50
    DEFAULT_HISTORY_TTL = 3600 * 24  # 24 hours
    DEFAULT_PROFILE_TTL = 3600  # 1 hour
    DEFAULT_TASK_TTL = 3600 * 4  # 4 hours

    def __init__(
        self,
        redis_url: str,
        history_limit: int = DEFAULT_HISTORY_LIMIT,
        history_ttl: int = DEFAULT_HISTORY_TTL,
        profile_ttl: int = DEFAULT_PROFILE_TTL,
        task_ttl: int = DEFAULT_TASK_TTL,
    ):
        """
        Initialize session store.

        Args:
            redis_url: Redis connection URL
            history_limit: Max messages to keep in session history
            history_ttl: TTL for session history in seconds
            profile_ttl: TTL for user profile cache in seconds
            task_ttl: TTL for task state in seconds
        """
        self.redis_url = redis_url
        self.history_limit = history_limit
        self.history_ttl = history_ttl
        self.profile_ttl = profile_ttl
        self.task_ttl = task_ttl
        self._client: Optional[redis.Redis] = None

    async def connect(self) -> None:
        """Establish Redis connection."""
        if self._client is None:
            self._client = redis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True,
            )
            logger.info("✅ SessionStore Redis connection established")

    async def close(self) -> None:
        """Close Redis connection."""
        if self._client:
            await self._client.close()
            self._client = None
            logger.info("SessionStore Redis connection closed")

    @property
    def client(self) -> redis.Redis:
        """Get Redis client, ensuring connection."""
        if self._client is None:
            raise RuntimeError("SessionStore not connected. Call connect() first.")
        return self._client

    # ==================== Session History ====================

    def _session_history_key(self, session_id: str) -> str:
        """Generate Redis key for session history."""
        return f"{self.SESSION_HISTORY_PREFIX}:{session_id}:history"

    async def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> int:
        """
        Add a message to session history.

        Args:
            session_id: Session identifier
            role: Message role (user, assistant, system, tool)
            content: Message content
            metadata: Optional metadata

        Returns:
            Current message count in history
        """
        await self.connect()
        key = self._session_history_key(session_id)

        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat(),
            "metadata": metadata or {},
        }

        async with self.client.pipeline(transaction=True) as pipe:
            pipe.rpush(key, json.dumps(message))
            pipe.ltrim(key, -self.history_limit, -1)  # Keep last N messages
            pipe.expire(key, self.history_ttl)
            pipe.llen(key)
            results = await pipe.execute()

        count = results[-1]
        logger.debug(f"Added message to session {session_id}, count={count}")
        return count

    async def get_history(
        self,
        session_id: str,
        limit: Optional[int] = None,
    ) -> SessionHistory:
        """
        Get session conversation history.

        Args:
            session_id: Session identifier
            limit: Optional limit (defaults to all stored messages)

        Returns:
            SessionHistory with messages
        """
        await self.connect()
        key = self._session_history_key(session_id)

        if limit:
            messages_raw = await self.client.lrange(key, -limit, -1)
        else:
            messages_raw = await self.client.lrange(key, 0, -1)

        messages = [json.loads(m) for m in messages_raw]

        return SessionHistory(
            session_id=session_id,
            messages=messages,
            message_count=len(messages),
        )

    async def clear_history(self, session_id: str) -> bool:
        """
        Clear session history.

        Args:
            session_id: Session identifier

        Returns:
            True if key existed and was deleted
        """
        await self.connect()
        key = self._session_history_key(session_id)
        result = await self.client.delete(key)
        logger.info(f"Cleared history for session {session_id}")
        return result > 0

    async def extend_history_ttl(self, session_id: str, ttl: Optional[int] = None) -> bool:
        """
        Extend TTL for session history.

        Args:
            session_id: Session identifier
            ttl: New TTL in seconds (defaults to history_ttl)

        Returns:
            True if key exists and TTL was set
        """
        await self.connect()
        key = self._session_history_key(session_id)
        return await self.client.expire(key, ttl or self.history_ttl)

    # ==================== User Profile Cache ====================

    def _user_profile_key(self, user_id: int) -> str:
        """Generate Redis key for user profile cache."""
        return f"{self.USER_PROFILE_PREFIX}:{user_id}:profile_cache"

    async def set_user_profile(
        self,
        user_id: int,
        profile: UserProfile,
        ttl: Optional[int] = None,
    ) -> None:
        """
        Cache user profile.

        Args:
            user_id: User identifier
            profile: UserProfile to cache
            ttl: Optional TTL override
        """
        await self.connect()
        key = self._user_profile_key(user_id)

        profile_data = profile.to_dict()
        profile_data["last_updated"] = datetime.utcnow().isoformat()

        # Store as hash
        await self.client.hset(key, mapping={
            k: json.dumps(v) if isinstance(v, (dict, list)) else str(v) if v is not None else ""
            for k, v in profile_data.items()
        })
        await self.client.expire(key, ttl or self.profile_ttl)
        logger.debug(f"Cached profile for user {user_id}")

    async def get_user_profile(self, user_id: int) -> Optional[UserProfile]:
        """
        Get cached user profile.

        Args:
            user_id: User identifier

        Returns:
            UserProfile if cached, None otherwise
        """
        await self.connect()
        key = self._user_profile_key(user_id)

        data = await self.client.hgetall(key)
        if not data:
            return None

        # Parse JSON fields
        preferences = json.loads(data.get("preferences", "{}"))
        facts = json.loads(data.get("facts", "{}"))
        goals = json.loads(data.get("goals", "[]"))
        summary = data.get("summary") or None
        last_updated_str = data.get("last_updated")
        last_updated = (
            datetime.fromisoformat(last_updated_str)
            if last_updated_str and last_updated_str != "None"
            else None
        )

        return UserProfile(
            user_id=user_id,
            preferences=preferences,
            facts=facts,
            goals=goals,
            summary=summary,
            last_updated=last_updated,
        )

    async def invalidate_user_profile(self, user_id: int) -> bool:
        """
        Invalidate user profile cache.

        Args:
            user_id: User identifier

        Returns:
            True if cache existed and was deleted
        """
        await self.connect()
        key = self._user_profile_key(user_id)
        result = await self.client.delete(key)
        logger.info(f"Invalidated profile cache for user {user_id}")
        return result > 0

    # ==================== Task State (Working Memory) ====================

    def _task_state_key(self, task_id: str) -> str:
        """Generate Redis key for task state."""
        return f"{self.TASK_STATE_PREFIX}:{task_id}:state"

    async def set_task_state(
        self,
        task_id: str,
        state: Dict[str, Any],
        ttl: Optional[int] = None,
    ) -> None:
        """
        Store task working state.

        Args:
            task_id: Task identifier
            state: State dictionary to store
            ttl: Optional TTL override
        """
        await self.connect()
        key = self._task_state_key(task_id)

        state["updated_at"] = datetime.utcnow().isoformat()

        await self.client.hset(key, mapping={
            k: json.dumps(v) if isinstance(v, (dict, list)) else str(v) if v is not None else ""
            for k, v in state.items()
        })
        await self.client.expire(key, ttl or self.task_ttl)
        logger.debug(f"Set task state for {task_id}")

    async def get_task_state(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        Get task working state.

        Args:
            task_id: Task identifier

        Returns:
            State dictionary if exists, None otherwise
        """
        await self.connect()
        key = self._task_state_key(task_id)

        data = await self.client.hgetall(key)
        if not data:
            return None

        # Try to parse JSON values
        result = {}
        for k, v in data.items():
            try:
                result[k] = json.loads(v)
            except (json.JSONDecodeError, TypeError):
                result[k] = v

        return result

    async def update_task_state(
        self,
        task_id: str,
        updates: Dict[str, Any],
    ) -> bool:
        """
        Update specific fields in task state.

        Args:
            task_id: Task identifier
            updates: Fields to update

        Returns:
            True if task state exists and was updated
        """
        await self.connect()
        key = self._task_state_key(task_id)

        if not await self.client.exists(key):
            return False

        updates["updated_at"] = datetime.utcnow().isoformat()

        await self.client.hset(key, mapping={
            k: json.dumps(v) if isinstance(v, (dict, list)) else str(v) if v is not None else ""
            for k, v in updates.items()
        })
        return True

    async def delete_task_state(self, task_id: str) -> bool:
        """
        Delete task state.

        Args:
            task_id: Task identifier

        Returns:
            True if state existed and was deleted
        """
        await self.connect()
        key = self._task_state_key(task_id)
        result = await self.client.delete(key)
        logger.info(f"Deleted task state for {task_id}")
        return result > 0

    # ==================== Utilities ====================

    async def ping(self) -> bool:
        """Check Redis connection."""
        await self.connect()
        try:
            await self.client.ping()
            return True
        except Exception as e:
            logger.error(f"Redis ping failed: {e}")
            return False
