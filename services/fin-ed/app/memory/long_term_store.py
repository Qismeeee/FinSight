"""
PostgreSQL + pgvector store for persistent long-term memories.

Handles:
- ai_sessions: Chat sessions
- ai_messages: Conversation history with optional embeddings
- ai_user_memories: Long-term user preferences, facts, summaries
- ai_tasks: Working memory for multi-step tasks
"""

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

import asyncpg

from .models import (
    MemoryCategory,
    MemoryType,
    Message,
    MessageRole,
    Session,
    Task,
    TaskStatus,
    TaskStep,
    UserMemory,
)

logger = logging.getLogger(__name__)

# Vector dimension for memory embeddings (smaller for faster similarity search)
MEMORY_EMBEDDING_DIM = 384


class LongTermStore:
    """PostgreSQL + pgvector store for persistent AI memories."""

    def __init__(self, database_url: str):
        """
        Initialize long-term store.

        Args:
            database_url: PostgreSQL connection URL
        """
        self.database_url = database_url
        self.pool: Optional[asyncpg.Pool] = None

    async def connect(self) -> None:
        """Establish connection pool."""
        if self.pool is None:
            db_schema = os.getenv("DB_SCHEMA", "fin_ed")
            self.pool = await asyncpg.create_pool(
                self.database_url,
                min_size=5,
                max_size=20,
                command_timeout=60,
                server_settings={"search_path": f"{db_schema},public"},
            )
            logger.info("✅ LongTermStore connection pool created")

    async def close(self) -> None:
        """Close connection pool."""
        if self.pool:
            await self.pool.close()
            self.pool = None
            logger.info("LongTermStore connection pool closed")

    async def _get_conn(self) -> asyncpg.Connection:
        """Get connection from pool."""
        await self.connect()
        return await self.pool.acquire()

    # ==================== Sessions ====================

    async def create_session(
        self,
        user_id: int,
        session_id: Optional[UUID] = None,
        title: Optional[str] = None,
        session_type: str = "chat",
        metadata: Optional[Dict[str, Any]] = None,
        expires_at: Optional[datetime] = None,
    ) -> Session:
        """
        Create a new AI session.

        Args:
            user_id: User identifier
            session_id: Optional UUID (generated if not provided)
            title: Session title
            session_type: Type of session (chat, analysis, planning)
            metadata: Additional metadata
            expires_at: Optional expiration time

        Returns:
            Created Session
        """
        await self.connect()

        async with self.pool.acquire() as conn:
            if session_id:
                row = await conn.fetchrow(
                    """
                    INSERT INTO fin_ed.ai_sessions 
                        (session_id, user_id, title, session_type, metadata, expires_at)
                    VALUES ($1, $2, $3, $4, $5::jsonb, $6)
                    RETURNING id, session_id, created_at, updated_at, is_active
                    """,
                    session_id,
                    user_id,
                    title,
                    session_type,
                    json.dumps(metadata or {}),
                    expires_at,
                )
            else:
                row = await conn.fetchrow(
                    """
                    INSERT INTO fin_ed.ai_sessions 
                        (user_id, title, session_type, metadata, expires_at)
                    VALUES ($1, $2, $3, $4::jsonb, $5)
                    RETURNING id, session_id, created_at, updated_at, is_active
                    """,
                    user_id,
                    title,
                    session_type,
                    json.dumps(metadata or {}),
                    expires_at,
                )

        logger.info(f"✅ Created session {row['session_id']} for user {user_id}")

        return Session(
            id=row["id"],
            session_id=row["session_id"],
            user_id=user_id,
            title=title,
            session_type=session_type,
            metadata=metadata or {},
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            expires_at=expires_at,
            is_active=row["is_active"],
        )

    async def get_session(self, session_id: UUID) -> Optional[Session]:
        """Get session by UUID."""
        await self.connect()

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT id, session_id, user_id, title, session_type, 
                       metadata, created_at, updated_at, expires_at, is_active
                FROM fin_ed.ai_sessions
                WHERE session_id = $1
                """,
                session_id,
            )

        if not row:
            return None

        return Session(
            id=row["id"],
            session_id=row["session_id"],
            user_id=row["user_id"],
            title=row["title"],
            session_type=row["session_type"],
            metadata=json.loads(row["metadata"]) if row["metadata"] else {},
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            expires_at=row["expires_at"],
            is_active=row["is_active"],
        )

    async def get_user_sessions(
        self,
        user_id: int,
        active_only: bool = True,
        limit: int = 20,
        offset: int = 0,
    ) -> List[Session]:
        """Get sessions for a user."""
        await self.connect()

        query = """
            SELECT id, session_id, user_id, title, session_type,
                   metadata, created_at, updated_at, expires_at, is_active
            FROM fin_ed.ai_sessions
            WHERE user_id = $1
        """
        params = [user_id]

        if active_only:
            query += " AND is_active = TRUE"

        query += " ORDER BY updated_at DESC LIMIT $2 OFFSET $3"
        params.extend([limit, offset])

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        return [
            Session(
                id=row["id"],
                session_id=row["session_id"],
                user_id=row["user_id"],
                title=row["title"],
                session_type=row["session_type"],
                metadata=json.loads(row["metadata"]) if row["metadata"] else {},
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                expires_at=row["expires_at"],
                is_active=row["is_active"],
            )
            for row in rows
        ]

    async def deactivate_session(self, session_id: UUID) -> bool:
        """Deactivate a session."""
        await self.connect()

        async with self.pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE fin_ed.ai_sessions 
                SET is_active = FALSE, updated_at = NOW()
                WHERE session_id = $1
                """,
                session_id,
            )

        return "UPDATE 1" in result

    # ==================== Messages ====================

    async def add_message(
        self,
        session_id: int,
        role: MessageRole,
        content: str,
        content_type: str = "text",
        embedding: Optional[List[float]] = None,
        token_count: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Message:
        """
        Add a message to a session.

        Args:
            session_id: Session internal ID
            role: Message role
            content: Message content
            content_type: Content type (text, markdown, json, etc.)
            embedding: Optional embedding vector
            token_count: Optional token count
            metadata: Additional metadata

        Returns:
            Created Message
        """
        await self.connect()

        embedding_str = None
        if embedding:
            embedding_str = "[" + ",".join(str(x) for x in embedding) + "]"

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO fin_ed.ai_messages
                    (session_id, role, content, content_type, embedding, token_count, metadata)
                VALUES ($1, $2, $3, $4, $5::vector, $6, $7::jsonb)
                RETURNING id, created_at
                """,
                session_id,
                role.value if isinstance(role, MessageRole) else role,
                content,
                content_type,
                embedding_str,
                token_count,
                json.dumps(metadata or {}),
            )

        logger.debug(f"Added message {row['id']} to session {session_id}")

        return Message(
            id=row["id"],
            session_id=session_id,
            role=role,
            content=content,
            content_type=content_type,
            embedding=embedding,
            token_count=token_count,
            metadata=metadata or {},
            created_at=row["created_at"],
        )

    async def get_session_messages(
        self,
        session_id: int,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[Message]:
        """Get messages for a session."""
        await self.connect()

        query = """
            SELECT id, session_id, role, content, content_type,
                   token_count, metadata, created_at
            FROM fin_ed.ai_messages
            WHERE session_id = $1
            ORDER BY created_at ASC
        """
        params = [session_id]

        if limit:
            query += " LIMIT $2 OFFSET $3"
            params.extend([limit, offset])

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        return [
            Message(
                id=row["id"],
                session_id=row["session_id"],
                role=MessageRole(row["role"]),
                content=row["content"],
                content_type=row["content_type"],
                token_count=row["token_count"],
                metadata=json.loads(row["metadata"]) if row["metadata"] else {},
                created_at=row["created_at"],
            )
            for row in rows
        ]

    async def search_messages_by_embedding(
        self,
        query_embedding: List[float],
        user_id: Optional[int] = None,
        session_id: Optional[int] = None,
        limit: int = 10,
    ) -> List[Tuple[Message, float]]:
        """
        Search messages by semantic similarity.

        Args:
            query_embedding: Query embedding vector
            user_id: Optional user filter
            session_id: Optional session filter
            limit: Max results

        Returns:
            List of (Message, similarity_score) tuples
        """
        await self.connect()

        embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"

        query = """
            SELECT m.id, m.session_id, m.role, m.content, m.content_type,
                   m.token_count, m.metadata, m.created_at,
                   1 - (m.embedding <=> $1::vector) as similarity
            FROM fin_ed.ai_messages m
            JOIN fin_ed.ai_sessions s ON m.session_id = s.id
            WHERE m.embedding IS NOT NULL
        """
        params = [embedding_str]
        param_idx = 2

        if user_id:
            query += f" AND s.user_id = ${param_idx}"
            params.append(user_id)
            param_idx += 1

        if session_id:
            query += f" AND m.session_id = ${param_idx}"
            params.append(session_id)
            param_idx += 1

        query += f" ORDER BY m.embedding <=> $1::vector LIMIT ${param_idx}"
        params.append(limit)

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        return [
            (
                Message(
                    id=row["id"],
                    session_id=row["session_id"],
                    role=MessageRole(row["role"]),
                    content=row["content"],
                    content_type=row["content_type"],
                    token_count=row["token_count"],
                    metadata=json.loads(row["metadata"]) if row["metadata"] else {},
                    created_at=row["created_at"],
                ),
                float(row["similarity"]),
            )
            for row in rows
        ]

    # ==================== User Memories ====================

    async def upsert_memory(
        self,
        user_id: int,
        memory_type: MemoryType,
        content: str,
        category: Optional[MemoryCategory] = None,
        key: Optional[str] = None,
        embedding: Optional[List[float]] = None,
        confidence: float = 1.0,
        source_session_id: Optional[int] = None,
        source_message_id: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
        expires_at: Optional[datetime] = None,
    ) -> UserMemory:
        """
        Upsert a user memory.

        Args:
            user_id: User identifier
            memory_type: Type of memory
            content: Memory content
            category: Optional category
            key: Unique key within user+type+category
            embedding: Optional embedding vector
            confidence: Confidence score (0-1)
            source_session_id: Optional source session
            source_message_id: Optional source message
            metadata: Additional metadata
            expires_at: Optional expiration

        Returns:
            Upserted UserMemory
        """
        await self.connect()

        embedding_str = None
        if embedding:
            embedding_str = "[" + ",".join(str(x) for x in embedding) + "]"

        type_value = memory_type.value if isinstance(memory_type, MemoryType) else memory_type
        cat_value = category.value if isinstance(category, MemoryCategory) else category

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO fin_ed.ai_user_memories
                    (user_id, memory_type, category, key, content, embedding,
                     confidence, source_session_id, source_message_id, metadata, expires_at)
                VALUES ($1, $2, $3, $4, $5, $6::vector, $7, $8, $9, $10::jsonb, $11)
                ON CONFLICT (user_id, memory_type, category, key)
                DO UPDATE SET
                    content = EXCLUDED.content,
                    embedding = EXCLUDED.embedding,
                    confidence = EXCLUDED.confidence,
                    source_session_id = EXCLUDED.source_session_id,
                    source_message_id = EXCLUDED.source_message_id,
                    metadata = EXCLUDED.metadata,
                    expires_at = EXCLUDED.expires_at,
                    updated_at = NOW()
                RETURNING id, created_at, updated_at, access_count, is_active
                """,
                user_id,
                type_value,
                cat_value,
                key,
                content,
                embedding_str,
                confidence,
                source_session_id,
                source_message_id,
                json.dumps(metadata or {}),
                expires_at,
            )

        logger.info(f"✅ Upserted memory {row['id']} for user {user_id}")

        return UserMemory(
            id=row["id"],
            user_id=user_id,
            memory_type=memory_type,
            category=category,
            key=key,
            content=content,
            embedding=embedding,
            confidence=confidence,
            source_session_id=source_session_id,
            source_message_id=source_message_id,
            metadata=metadata or {},
            access_count=row["access_count"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            expires_at=expires_at,
            is_active=row["is_active"],
        )

    async def get_user_memories(
        self,
        user_id: int,
        memory_type: Optional[MemoryType] = None,
        category: Optional[MemoryCategory] = None,
        active_only: bool = True,
        limit: int = 50,
    ) -> List[UserMemory]:
        """Get memories for a user."""
        await self.connect()

        query = """
            SELECT id, user_id, memory_type, category, key, content,
                   confidence, source_session_id, source_message_id, metadata,
                   access_count, last_accessed_at, created_at, updated_at,
                   expires_at, is_active
            FROM fin_ed.ai_user_memories
            WHERE user_id = $1
        """
        params = [user_id]
        param_idx = 2

        if memory_type:
            type_value = memory_type.value if isinstance(memory_type, MemoryType) else memory_type
            query += f" AND memory_type = ${param_idx}"
            params.append(type_value)
            param_idx += 1

        if category:
            cat_value = category.value if isinstance(category, MemoryCategory) else category
            query += f" AND category = ${param_idx}"
            params.append(cat_value)
            param_idx += 1

        if active_only:
            query += " AND is_active = TRUE"

        query += f" ORDER BY confidence DESC, updated_at DESC LIMIT ${param_idx}"
        params.append(limit)

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        return [
            UserMemory(
                id=row["id"],
                user_id=row["user_id"],
                memory_type=MemoryType(row["memory_type"]),
                category=MemoryCategory(row["category"]) if row["category"] else None,
                key=row["key"],
                content=row["content"],
                confidence=float(row["confidence"]),
                source_session_id=row["source_session_id"],
                source_message_id=row["source_message_id"],
                metadata=json.loads(row["metadata"]) if row["metadata"] else {},
                access_count=row["access_count"],
                last_accessed_at=row["last_accessed_at"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                expires_at=row["expires_at"],
                is_active=row["is_active"],
            )
            for row in rows
        ]

    async def search_memories_by_embedding(
        self,
        query_embedding: List[float],
        user_id: int,
        memory_type: Optional[MemoryType] = None,
        category: Optional[MemoryCategory] = None,
        limit: int = 10,
    ) -> List[Tuple[UserMemory, float]]:
        """
        Search memories by semantic similarity.

        Args:
            query_embedding: Query embedding vector
            user_id: User identifier
            memory_type: Optional type filter
            category: Optional category filter
            limit: Max results

        Returns:
            List of (UserMemory, similarity_score) tuples
        """
        await self.connect()

        embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"

        query = """
            SELECT id, user_id, memory_type, category, key, content,
                   confidence, source_session_id, source_message_id, metadata,
                   access_count, last_accessed_at, created_at, updated_at,
                   expires_at, is_active,
                   1 - (embedding <=> $1::vector) as similarity
            FROM fin_ed.ai_user_memories
            WHERE user_id = $2 AND embedding IS NOT NULL AND is_active = TRUE
        """
        params = [embedding_str, user_id]
        param_idx = 3

        if memory_type:
            type_value = memory_type.value if isinstance(memory_type, MemoryType) else memory_type
            query += f" AND memory_type = ${param_idx}"
            params.append(type_value)
            param_idx += 1

        if category:
            cat_value = category.value if isinstance(category, MemoryCategory) else category
            query += f" AND category = ${param_idx}"
            params.append(cat_value)
            param_idx += 1

        query += f" ORDER BY embedding <=> $1::vector LIMIT ${param_idx}"
        params.append(limit)

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        return [
            (
                UserMemory(
                    id=row["id"],
                    user_id=row["user_id"],
                    memory_type=MemoryType(row["memory_type"]),
                    category=MemoryCategory(row["category"]) if row["category"] else None,
                    key=row["key"],
                    content=row["content"],
                    confidence=float(row["confidence"]),
                    source_session_id=row["source_session_id"],
                    source_message_id=row["source_message_id"],
                    metadata=json.loads(row["metadata"]) if row["metadata"] else {},
                    access_count=row["access_count"],
                    last_accessed_at=row["last_accessed_at"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                    expires_at=row["expires_at"],
                    is_active=row["is_active"],
                ),
                float(row["similarity"]),
            )
            for row in rows
        ]

    async def touch_memory(self, memory_id: int) -> bool:
        """Update access count and last_accessed_at for a memory."""
        await self.connect()

        async with self.pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE fin_ed.ai_user_memories
                SET access_count = access_count + 1,
                    last_accessed_at = NOW()
                WHERE id = $1
                """,
                memory_id,
            )

        return "UPDATE 1" in result

    async def deactivate_memory(self, memory_id: int) -> bool:
        """Deactivate a memory."""
        await self.connect()

        async with self.pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE fin_ed.ai_user_memories
                SET is_active = FALSE, updated_at = NOW()
                WHERE id = $1
                """,
                memory_id,
            )

        return "UPDATE 1" in result

    # ==================== Tasks ====================

    async def create_task(
        self,
        user_id: int,
        task_type: str,
        task_id: Optional[UUID] = None,
        session_id: Optional[int] = None,
        description: Optional[str] = None,
        steps: Optional[List[TaskStep]] = None,
        priority: int = 5,
        metadata: Optional[Dict[str, Any]] = None,
        expires_at: Optional[datetime] = None,
    ) -> Task:
        """Create a new AI task."""
        await self.connect()

        steps_json = json.dumps([s.to_dict() for s in steps] if steps else [])

        async with self.pool.acquire() as conn:
            if task_id:
                row = await conn.fetchrow(
                    """
                    INSERT INTO fin_ed.ai_tasks
                        (task_id, user_id, session_id, task_type, description,
                         steps, priority, metadata, expires_at)
                    VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7, $8::jsonb, $9)
                    RETURNING id, task_id, status, current_step, created_at, updated_at
                    """,
                    task_id,
                    user_id,
                    session_id,
                    task_type,
                    description,
                    steps_json,
                    priority,
                    json.dumps(metadata or {}),
                    expires_at,
                )
            else:
                row = await conn.fetchrow(
                    """
                    INSERT INTO fin_ed.ai_tasks
                        (user_id, session_id, task_type, description,
                         steps, priority, metadata, expires_at)
                    VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7::jsonb, $8)
                    RETURNING id, task_id, status, current_step, created_at, updated_at
                    """,
                    user_id,
                    session_id,
                    task_type,
                    description,
                    steps_json,
                    priority,
                    json.dumps(metadata or {}),
                    expires_at,
                )

        logger.info(f"✅ Created task {row['task_id']} for user {user_id}")

        return Task(
            id=row["id"],
            task_id=row["task_id"],
            user_id=user_id,
            session_id=session_id,
            task_type=task_type,
            status=TaskStatus(row["status"]),
            description=description,
            steps=steps or [],
            current_step=row["current_step"],
            context={},
            priority=priority,
            metadata=metadata or {},
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            expires_at=expires_at,
        )

    async def get_task(self, task_id: UUID) -> Optional[Task]:
        """Get task by UUID."""
        await self.connect()

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT id, task_id, session_id, user_id, task_type, status,
                       description, steps, current_step, context, result,
                       error_message, priority, retry_count, max_retries, metadata,
                       created_at, updated_at, started_at, completed_at, expires_at
                FROM fin_ed.ai_tasks
                WHERE task_id = $1
                """,
                task_id,
            )

        if not row:
            return None

        steps_data = json.loads(row["steps"]) if row["steps"] else []
        steps = [
            TaskStep(
                step_id=s["step_id"],
                name=s["name"],
                status=TaskStatus(s["status"]),
                result=s.get("result"),
                error=s.get("error"),
            )
            for s in steps_data
        ]

        return Task(
            id=row["id"],
            task_id=row["task_id"],
            user_id=row["user_id"],
            session_id=row["session_id"],
            task_type=row["task_type"],
            status=TaskStatus(row["status"]),
            description=row["description"],
            steps=steps,
            current_step=row["current_step"],
            context=json.loads(row["context"]) if row["context"] else {},
            result=json.loads(row["result"]) if row["result"] else None,
            error_message=row["error_message"],
            priority=row["priority"],
            retry_count=row["retry_count"],
            max_retries=row["max_retries"],
            metadata=json.loads(row["metadata"]) if row["metadata"] else {},
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
            expires_at=row["expires_at"],
        )

    async def update_task_status(
        self,
        task_id: UUID,
        status: TaskStatus,
        current_step: Optional[int] = None,
        context: Optional[Dict[str, Any]] = None,
        result: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None,
    ) -> bool:
        """Update task status and related fields."""
        await self.connect()

        status_value = status.value if isinstance(status, TaskStatus) else status
        now = datetime.now(timezone.utc)

        updates = ["status = $2", "updated_at = $3"]
        params = [task_id, status_value, now]
        param_idx = 4

        if current_step is not None:
            updates.append(f"current_step = ${param_idx}")
            params.append(current_step)
            param_idx += 1

        if context is not None:
            updates.append(f"context = ${param_idx}::jsonb")
            params.append(json.dumps(context))
            param_idx += 1

        if result is not None:
            updates.append(f"result = ${param_idx}::jsonb")
            params.append(json.dumps(result))
            param_idx += 1

        if error_message is not None:
            updates.append(f"error_message = ${param_idx}")
            params.append(error_message)
            param_idx += 1

        if status == TaskStatus.IN_PROGRESS:
            updates.append("started_at = COALESCE(started_at, NOW())")
        elif status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED):
            updates.append("completed_at = NOW()")

        query = f"""
            UPDATE fin_ed.ai_tasks
            SET {', '.join(updates)}
            WHERE task_id = $1
        """

        async with self.pool.acquire() as conn:
            result_str = await conn.execute(query, *params)

        return "UPDATE 1" in result_str

    async def get_pending_tasks(
        self,
        user_id: Optional[int] = None,
        limit: int = 10,
    ) -> List[Task]:
        """Get pending/in-progress tasks, ordered by priority."""
        await self.connect()

        query = """
            SELECT id, task_id, session_id, user_id, task_type, status,
                   description, steps, current_step, context, result,
                   error_message, priority, retry_count, max_retries, metadata,
                   created_at, updated_at, started_at, completed_at, expires_at
            FROM fin_ed.ai_tasks
            WHERE status IN ('pending', 'in_progress')
        """
        params = []
        param_idx = 1

        if user_id:
            query += f" AND user_id = ${param_idx}"
            params.append(user_id)
            param_idx += 1

        query += f" ORDER BY priority DESC, created_at ASC LIMIT ${param_idx}"
        params.append(limit)

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        tasks = []
        for row in rows:
            steps_data = json.loads(row["steps"]) if row["steps"] else []
            steps = [
                TaskStep(
                    step_id=s["step_id"],
                    name=s["name"],
                    status=TaskStatus(s["status"]),
                    result=s.get("result"),
                    error=s.get("error"),
                )
                for s in steps_data
            ]

            tasks.append(
                Task(
                    id=row["id"],
                    task_id=row["task_id"],
                    user_id=row["user_id"],
                    session_id=row["session_id"],
                    task_type=row["task_type"],
                    status=TaskStatus(row["status"]),
                    description=row["description"],
                    steps=steps,
                    current_step=row["current_step"],
                    context=json.loads(row["context"]) if row["context"] else {},
                    result=json.loads(row["result"]) if row["result"] else None,
                    error_message=row["error_message"],
                    priority=row["priority"],
                    retry_count=row["retry_count"],
                    max_retries=row["max_retries"],
                    metadata=json.loads(row["metadata"]) if row["metadata"] else {},
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                    started_at=row["started_at"],
                    completed_at=row["completed_at"],
                    expires_at=row["expires_at"],
                )
            )

        return tasks
