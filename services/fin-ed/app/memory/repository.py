"""
High-level Memory Repository combining Redis and PostgreSQL stores.

Provides unified CRUD operations for:
- Session management
- Conversation history (Redis + PostgreSQL)
- User memories (long-term)
- Task management (working memory)
"""

import logging
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple, Union
from uuid import UUID, uuid4

from .long_term_store import LongTermStore
from .models import (
    MemoryCategory,
    MemoryType,
    Message,
    MessageRole,
    Session,
    SessionHistory,
    Task,
    TaskStatus,
    TaskStep,
    UserMemory,
    UserProfile,
)
from .session_store import SessionStore

logger = logging.getLogger(__name__)


class MemoryRepository:
    """
    High-level repository combining Redis and PostgreSQL memory stores.
    
    Provides:
    - Unified session/message management
    - Cached user profiles
    - Long-term memory CRUD
    - Task working memory
    """

    def __init__(
        self,
        database_url: str,
        redis_url: str,
        embedding_fn: Optional[Callable[[str], Union[List[float], Awaitable[List[float]]]]] = None,
        history_limit: int = 50,
        history_ttl: int = 86400,
        profile_ttl: int = 3600,
        task_ttl: int = 14400,
    ):
        """
        Initialize memory repository.

        Args:
            database_url: PostgreSQL connection URL
            redis_url: Redis connection URL
            embedding_fn: Optional async function to generate embeddings
            history_limit: Max messages in Redis session history
            history_ttl: TTL for Redis session history (seconds)
            profile_ttl: TTL for Redis profile cache (seconds)
            task_ttl: TTL for Redis task state (seconds)
        """
        self.long_term = LongTermStore(database_url)
        self.session_store = SessionStore(
            redis_url=redis_url,
            history_limit=history_limit,
            history_ttl=history_ttl,
            profile_ttl=profile_ttl,
            task_ttl=task_ttl,
        )
        self.embedding_fn = embedding_fn

    async def connect(self) -> None:
        """Connect to both stores."""
        await self.long_term.connect()
        await self.session_store.connect()
        logger.info("✅ MemoryRepository connected")

    async def close(self) -> None:
        """Close both store connections."""
        await self.long_term.close()
        await self.session_store.close()
        logger.info("MemoryRepository connections closed")

    # ==================== Session Management ====================

    async def create_session(
        self,
        user_id: int,
        title: Optional[str] = None,
        session_type: str = "chat",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Session:
        """
        Create a new chat session.

        Args:
            user_id: User identifier
            title: Optional session title
            session_type: Type of session
            metadata: Additional metadata

        Returns:
            Created Session
        """
        session = await self.long_term.create_session(
            user_id=user_id,
            title=title,
            session_type=session_type,
            metadata=metadata,
        )
        return session

    async def get_session(self, session_id: UUID) -> Optional[Session]:
        """Get session by UUID."""
        return await self.long_term.get_session(session_id)

    async def get_user_sessions(
        self,
        user_id: int,
        active_only: bool = True,
        limit: int = 20,
    ) -> List[Session]:
        """Get sessions for a user."""
        return await self.long_term.get_user_sessions(
            user_id=user_id,
            active_only=active_only,
            limit=limit,
        )

    async def end_session(self, session_id: UUID) -> bool:
        """
        End a session (deactivate and clear Redis cache).

        Args:
            session_id: Session UUID

        Returns:
            True if session was deactivated
        """
        await self.session_store.clear_history(str(session_id))
        return await self.long_term.deactivate_session(session_id)

    # ==================== Message Management ====================

    async def add_message(
        self,
        session: Session,
        role: MessageRole,
        content: str,
        content_type: str = "text",
        metadata: Optional[Dict[str, Any]] = None,
        persist: bool = True,
        generate_embedding: bool = False,
    ) -> Message:
        """
        Add a message to session history.

        Args:
            session: Session object
            role: Message role
            content: Message content
            content_type: Content type
            metadata: Additional metadata
            persist: Whether to persist to PostgreSQL
            generate_embedding: Whether to generate embedding

        Returns:
            Created Message
        """
        # Generate embedding if requested
        embedding = None
        if generate_embedding and self.embedding_fn:
            try:
                embedding = await self.embedding_fn(content)
            except Exception as e:
                logger.warning(f"Failed to generate embedding: {e}")

        # Add to Redis for fast access
        await self.session_store.add_message(
            session_id=str(session.session_id),
            role=role.value if isinstance(role, MessageRole) else role,
            content=content,
            metadata=metadata,
        )

        # Persist to PostgreSQL
        if persist:
            message = await self.long_term.add_message(
                session_id=session.id,
                role=role,
                content=content,
                content_type=content_type,
                embedding=embedding,
                metadata=metadata,
            )
            return message

        # Return a non-persisted message
        return Message(
            session_id=session.id,
            role=role,
            content=content,
            content_type=content_type,
            embedding=embedding,
            metadata=metadata or {},
            created_at=datetime.utcnow(),
        )

    async def get_recent_messages(
        self,
        session_id: UUID,
        limit: int = 20,
    ) -> SessionHistory:
        """
        Get recent messages from Redis cache.

        Args:
            session_id: Session UUID
            limit: Max messages to return

        Returns:
            SessionHistory from Redis
        """
        return await self.session_store.get_history(
            session_id=str(session_id),
            limit=limit,
        )

    async def get_full_history(
        self,
        session: Session,
        limit: Optional[int] = None,
    ) -> List[Message]:
        """
        Get full message history from PostgreSQL.

        Args:
            session: Session object
            limit: Optional limit

        Returns:
            List of Messages
        """
        return await self.long_term.get_session_messages(
            session_id=session.id,
            limit=limit,
        )

    async def search_past_conversations(
        self,
        query_embedding: List[float],
        user_id: int,
        limit: int = 10,
    ) -> List[Tuple[Message, float]]:
        """
        Search past conversations by semantic similarity.

        Args:
            query_embedding: Query embedding vector
            user_id: User identifier
            limit: Max results

        Returns:
            List of (Message, similarity) tuples
        """
        return await self.long_term.search_messages_by_embedding(
            query_embedding=query_embedding,
            user_id=user_id,
            limit=limit,
        )

    # ==================== User Memory Management ====================

    async def remember(
        self,
        user_id: int,
        memory_type: MemoryType,
        content: str,
        category: Optional[MemoryCategory] = None,
        key: Optional[str] = None,
        confidence: float = 1.0,
        source_session: Optional[Session] = None,
        source_message: Optional[Message] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> UserMemory:
        """
        Store a long-term memory for a user.

        Args:
            user_id: User identifier
            memory_type: Type of memory
            content: Memory content
            category: Optional category
            key: Unique key for upsert
            confidence: Confidence score
            source_session: Optional source session
            source_message: Optional source message
            metadata: Additional metadata

        Returns:
            Created/updated UserMemory
        """
        # Generate embedding if available
        embedding = None
        if self.embedding_fn:
            try:
                embedding = await self.embedding_fn(content)
            except Exception as e:
                logger.warning(f"Failed to generate memory embedding: {e}")

        memory = await self.long_term.upsert_memory(
            user_id=user_id,
            memory_type=memory_type,
            content=content,
            category=category,
            key=key,
            embedding=embedding,
            confidence=confidence,
            source_session_id=source_session.id if source_session else None,
            source_message_id=source_message.id if source_message else None,
            metadata=metadata,
        )

        # Invalidate profile cache
        await self.session_store.invalidate_user_profile(user_id)

        return memory

    async def recall(
        self,
        user_id: int,
        memory_type: Optional[MemoryType] = None,
        category: Optional[MemoryCategory] = None,
        limit: int = 50,
    ) -> List[UserMemory]:
        """
        Recall memories for a user.

        Args:
            user_id: User identifier
            memory_type: Optional type filter
            category: Optional category filter
            limit: Max memories to return

        Returns:
            List of UserMemories
        """
        return await self.long_term.get_user_memories(
            user_id=user_id,
            memory_type=memory_type,
            category=category,
            limit=limit,
        )

    async def recall_similar(
        self,
        query: str,
        user_id: int,
        memory_type: Optional[MemoryType] = None,
        category: Optional[MemoryCategory] = None,
        limit: int = 10,
    ) -> List[Tuple[UserMemory, float]]:
        """
        Recall memories similar to a query.

        Args:
            query: Query text
            user_id: User identifier
            memory_type: Optional type filter
            category: Optional category filter
            limit: Max results

        Returns:
            List of (UserMemory, similarity) tuples
        """
        if not self.embedding_fn:
            logger.warning("No embedding function configured for similarity search")
            return []

        query_embedding = await self.embedding_fn(query)

        results = await self.long_term.search_memories_by_embedding(
            query_embedding=query_embedding,
            user_id=user_id,
            memory_type=memory_type,
            category=category,
            limit=limit,
        )

        # Touch accessed memories
        for memory, _ in results:
            await self.long_term.touch_memory(memory.id)

        return results

    async def forget(self, memory_id: int) -> bool:
        """
        Deactivate a memory.

        Args:
            memory_id: Memory ID

        Returns:
            True if memory was deactivated
        """
        return await self.long_term.deactivate_memory(memory_id)

    # ==================== User Profile ====================

    async def get_user_profile(
        self,
        user_id: int,
        refresh: bool = False,
    ) -> UserProfile:
        """
        Get enriched user profile (from cache or build fresh).

        Args:
            user_id: User identifier
            refresh: Force refresh from database

        Returns:
            UserProfile with aggregated data
        """
        if not refresh:
            cached = await self.session_store.get_user_profile(user_id)
            if cached:
                return cached

        # Build profile from memories
        preferences = {}
        facts = {}
        goals = []
        summary = None

        memories = await self.long_term.get_user_memories(
            user_id=user_id,
            active_only=True,
            limit=100,
        )

        for memory in memories:
            if memory.memory_type == MemoryType.PREFERENCE:
                key = memory.key or memory.category.value if memory.category else "general"
                preferences[key] = memory.content
            elif memory.memory_type == MemoryType.FACT:
                key = memory.key or f"fact_{memory.id}"
                facts[key] = memory.content
            elif memory.memory_type == MemoryType.GOAL:
                goals.append(memory.content)
            elif memory.memory_type == MemoryType.SUMMARY:
                if not summary or memory.confidence > 0.8:
                    summary = memory.content

        profile = UserProfile(
            user_id=user_id,
            preferences=preferences,
            facts=facts,
            goals=goals,
            summary=summary,
            last_updated=datetime.utcnow(),
        )

        # Cache the profile
        await self.session_store.set_user_profile(user_id, profile)

        return profile

    # ==================== Task Management ====================

    async def create_task(
        self,
        user_id: int,
        task_type: str,
        session: Optional[Session] = None,
        description: Optional[str] = None,
        steps: Optional[List[TaskStep]] = None,
        priority: int = 5,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Task:
        """
        Create a new multi-step task.

        Args:
            user_id: User identifier
            task_type: Type of task
            session: Optional associated session
            description: Task description
            steps: Optional predefined steps
            priority: Priority (1-10)
            metadata: Additional metadata

        Returns:
            Created Task
        """
        task = await self.long_term.create_task(
            user_id=user_id,
            task_type=task_type,
            session_id=session.id if session else None,
            description=description,
            steps=steps,
            priority=priority,
            metadata=metadata,
        )

        # Initialize working state in Redis
        await self.session_store.set_task_state(
            task_id=str(task.task_id),
            state={
                "status": task.status.value,
                "current_step": task.current_step,
                "context": task.context,
            },
        )

        return task

    async def get_task(self, task_id: UUID) -> Optional[Task]:
        """Get task by UUID."""
        return await self.long_term.get_task(task_id)

    async def get_task_state(self, task_id: UUID) -> Optional[Dict[str, Any]]:
        """Get task working state from Redis."""
        return await self.session_store.get_task_state(str(task_id))

    async def update_task(
        self,
        task_id: UUID,
        status: Optional[TaskStatus] = None,
        current_step: Optional[int] = None,
        context: Optional[Dict[str, Any]] = None,
        result: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None,
    ) -> bool:
        """
        Update task status and state.

        Args:
            task_id: Task UUID
            status: New status
            current_step: Current step index
            context: Updated context
            result: Final result
            error_message: Error message if failed

        Returns:
            True if updated
        """
        # Update PostgreSQL
        if status:
            success = await self.long_term.update_task_status(
                task_id=task_id,
                status=status,
                current_step=current_step,
                context=context,
                result=result,
                error_message=error_message,
            )

            if not success:
                return False

        # Update Redis working state
        state_updates = {}
        if status:
            state_updates["status"] = status.value
        if current_step is not None:
            state_updates["current_step"] = current_step
        if context is not None:
            state_updates["context"] = context

        if state_updates:
            await self.session_store.update_task_state(str(task_id), state_updates)

        return True

    async def complete_task(
        self,
        task_id: UUID,
        result: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Mark task as completed.

        Args:
            task_id: Task UUID
            result: Final result

        Returns:
            True if updated
        """
        success = await self.update_task(
            task_id=task_id,
            status=TaskStatus.COMPLETED,
            result=result,
        )

        if success:
            await self.session_store.delete_task_state(str(task_id))

        return success

    async def fail_task(
        self,
        task_id: UUID,
        error_message: str,
    ) -> bool:
        """
        Mark task as failed.

        Args:
            task_id: Task UUID
            error_message: Error description

        Returns:
            True if updated
        """
        success = await self.update_task(
            task_id=task_id,
            status=TaskStatus.FAILED,
            error_message=error_message,
        )

        if success:
            await self.session_store.delete_task_state(str(task_id))

        return success

    async def get_pending_tasks(
        self,
        user_id: Optional[int] = None,
        limit: int = 10,
    ) -> List[Task]:
        """Get pending/in-progress tasks."""
        return await self.long_term.get_pending_tasks(
            user_id=user_id,
            limit=limit,
        )
