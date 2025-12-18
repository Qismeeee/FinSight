from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import uuid

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...models.notification import Notification
from ...schemas.notification import Notification as NotificationSchema

router = APIRouter()


@router.get("/", response_model=List[NotificationSchema])
async def get_notifications(
    unread_only: bool = False,
    limit: int = 50,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get all notifications for the current user"""
    try:
        query = db.query(Notification).filter(Notification.user_id == user_id)

        if unread_only:
            query = query.filter(Notification.read == False)

        notifications = query.order_by(
            Notification.created_at.desc()).limit(limit).all()
        return [NotificationSchema.model_validate(n) for n in notifications]
    except Exception as e:
        # Fail soft: return empty list instead of 500
        import logging
        logging.getLogger(__name__).warning(
            f"Failed to fetch notifications: {e}")
        return []


@router.post("/{notification_id}/read", response_model=NotificationSchema)
async def mark_notification_read(
    notification_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Mark a notification as read"""
    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == user_id
    ).first()

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )

    notification.read = True
    db.commit()
    db.refresh(notification)

    return NotificationSchema.from_orm(notification)


@router.delete("/{notification_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notification(
    notification_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Delete a notification"""
    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == user_id
    ).first()

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )

    db.delete(notification)
    db.commit()

    return None
