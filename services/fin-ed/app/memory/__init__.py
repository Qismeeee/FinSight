"""
Memory System for FinSight AI.

Provides multi-tier memory management:
- Session Store: Redis-based short-term memory for active conversations
- Long-term Store: PostgreSQL + pgvector for persistent user memories
- Repository: High-level CRUD operations combining both stores
"""

from .models import (
    MemoryType,
    MemoryCategory,
    TaskStatus,
    MessageRole,
    Session,
    Message,
    UserMemory,
    Task,
    SessionHistory,
    UserProfile,
)
from .session_store import SessionStore
from .long_term_store import LongTermStore
from .repository import MemoryRepository

__all__ = [
    # Enums
    "MemoryType",
    "MemoryCategory",
    "TaskStatus",
    "MessageRole",
    # Models
    "Session",
    "Message",
    "UserMemory",
    "Task",
    "SessionHistory",
    "UserProfile",
    # Stores
    "SessionStore",
    "LongTermStore",
    # Repository
    "MemoryRepository",
]
