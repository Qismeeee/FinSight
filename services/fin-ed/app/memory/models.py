"""
Pydantic models and dataclasses for the AI Memory System.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID


class MemoryType(str, Enum):
    """Types of long-term user memories."""
    PREFERENCE = "preference"
    FACT = "fact"
    SUMMARY = "summary"
    GOAL = "goal"
    BEHAVIOR = "behavior"


class MemoryCategory(str, Enum):
    """Categories for user memories."""
    SPENDING = "spending"
    SAVING = "saving"
    INVESTMENT = "investment"
    BUDGET = "budget"
    INCOME = "income"
    DEBT = "debt"
    GENERAL = "general"


class TaskStatus(str, Enum):
    """Status values for AI tasks."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MessageRole(str, Enum):
    """Roles for conversation messages."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


@dataclass
class Session:
    """Represents an AI chat session."""
    session_id: UUID
    user_id: int
    title: Optional[str] = None
    session_type: str = "chat"
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    is_active: bool = True
    id: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "session_id": str(self.session_id),
            "user_id": self.user_id,
            "title": self.title,
            "session_type": self.session_type,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "is_active": self.is_active,
        }


@dataclass
class Message:
    """Represents a conversation message."""
    session_id: int
    role: MessageRole
    content: str
    content_type: str = "text"
    embedding: Optional[List[float]] = None
    token_count: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: Optional[datetime] = None
    id: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "session_id": self.session_id,
            "role": self.role.value if isinstance(self.role, MessageRole) else self.role,
            "content": self.content,
            "content_type": self.content_type,
            "token_count": self.token_count,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def to_chat_format(self) -> Dict[str, str]:
        """Convert to OpenAI-compatible chat format."""
        return {
            "role": self.role.value if isinstance(self.role, MessageRole) else self.role,
            "content": self.content,
        }


@dataclass
class UserMemory:
    """Represents a long-term user memory."""
    user_id: int
    memory_type: MemoryType
    content: str
    category: Optional[MemoryCategory] = None
    key: Optional[str] = None
    embedding: Optional[List[float]] = None
    confidence: float = 1.0
    source_session_id: Optional[int] = None
    source_message_id: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    access_count: int = 0
    last_accessed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    is_active: bool = True
    id: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "memory_type": self.memory_type.value if isinstance(self.memory_type, MemoryType) else self.memory_type,
            "category": self.category.value if isinstance(self.category, MemoryCategory) else self.category,
            "key": self.key,
            "content": self.content,
            "confidence": self.confidence,
            "access_count": self.access_count,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "is_active": self.is_active,
        }


@dataclass
class TaskStep:
    """Represents a step in a multi-step task."""
    step_id: str
    name: str
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[Any] = None
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_id": self.step_id,
            "name": self.name,
            "status": self.status.value if isinstance(self.status, TaskStatus) else self.status,
            "result": self.result,
            "error": self.error,
        }


@dataclass
class Task:
    """Represents a multi-step AI task."""
    task_id: UUID
    user_id: int
    task_type: str
    session_id: Optional[int] = None
    status: TaskStatus = TaskStatus.PENDING
    description: Optional[str] = None
    steps: List[TaskStep] = field(default_factory=list)
    current_step: int = 0
    context: Dict[str, Any] = field(default_factory=dict)
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    priority: int = 5
    retry_count: int = 0
    max_retries: int = 3
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    id: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "task_id": str(self.task_id),
            "user_id": self.user_id,
            "session_id": self.session_id,
            "task_type": self.task_type,
            "status": self.status.value if isinstance(self.status, TaskStatus) else self.status,
            "description": self.description,
            "steps": [s.to_dict() for s in self.steps],
            "current_step": self.current_step,
            "context": self.context,
            "result": self.result,
            "error_message": self.error_message,
            "priority": self.priority,
            "retry_count": self.retry_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


@dataclass
class SessionHistory:
    """Container for session conversation history (from Redis)."""
    session_id: str
    messages: List[Dict[str, Any]] = field(default_factory=list)
    message_count: int = 0

    def to_chat_messages(self) -> List[Dict[str, str]]:
        """Convert to OpenAI-compatible chat messages format."""
        return [
            {"role": msg.get("role", "user"), "content": msg.get("content", "")}
            for msg in self.messages
        ]


@dataclass
class UserProfile:
    """Cached user profile with enriched data (from Redis)."""
    user_id: int
    preferences: Dict[str, Any] = field(default_factory=dict)
    facts: Dict[str, Any] = field(default_factory=dict)
    goals: List[str] = field(default_factory=list)
    summary: Optional[str] = None
    last_updated: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for caching."""
        return {
            "user_id": self.user_id,
            "preferences": self.preferences,
            "facts": self.facts,
            "goals": self.goals,
            "summary": self.summary,
            "last_updated": self.last_updated.isoformat() if self.last_updated else None,
        }
