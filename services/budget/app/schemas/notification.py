from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime


class NotificationBase(BaseModel):
    title: str
    message: str
    type: Optional[str] = "info"


class NotificationCreate(NotificationBase):
    pass


class Notification(NotificationBase):
    id: UUID
    user_id: str
    read: bool
    created_at: datetime

    class Config:
        from_attributes = True
        populate_by_name = True

    @classmethod
    def from_orm(cls, obj):
        """Convert model to schema with proper attribute mapping (Pydantic v2 compatible)"""
        return cls.model_validate(obj)
