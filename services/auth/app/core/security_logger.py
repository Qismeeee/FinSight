"""
Security logging service for audit trails
"""
import json
from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from fastapi import Request

from app.models.security_log import SecurityLog
from app.core.database import SessionLocal


class SecurityLogger:
    @staticmethod
    def log_event(
        event_type: str,
        user_id: Optional[str] = None,
        success: str = "true",
        event_details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        db: Optional[Session] = None
    ):
        """Log security event to database"""
        close_db = False
        if db is None:
            db = SessionLocal()
            close_db = True
            
        try:
            log_entry = SecurityLog(
                user_id=user_id,
                event_type=event_type,
                event_details=json.dumps(event_details) if event_details else None,
                ip_address=ip_address,
                user_agent=user_agent,
                success=success,
                created_at=datetime.utcnow()
            )
            
            db.add(log_entry)
            db.commit()
            
        except Exception as e:
            print(f"Failed to log security event: {e}")
            db.rollback()
        finally:
            if close_db:
                db.close()

    @staticmethod
    def extract_request_info(request: Request) -> tuple:
        """Extract IP and user agent from request"""
        # Get real IP (considering reverse proxy)
        ip = request.headers.get("x-forwarded-for", "").split(",")[0]
        if not ip:
            ip = request.headers.get("x-real-ip", "")
        if not ip:
            ip = request.client.host if request.client else "unknown"
            
        user_agent = request.headers.get("user-agent", "unknown")
        return ip.strip(), user_agent

    @staticmethod
    def log_login_attempt(user_id: Optional[str], success: bool, request: Request, 
                         details: Optional[Dict] = None):
        """Log login attempt"""
        ip, user_agent = SecurityLogger.extract_request_info(request)
        SecurityLogger.log_event(
            event_type="LOGIN_ATTEMPT",
            user_id=user_id,
            success="true" if success else "false",
            event_details=details,
            ip_address=ip,
            user_agent=user_agent
        )

    @staticmethod
    def log_token_revocation(user_id: str, token_type: str, request: Request, 
                           reason: str = "user_logout"):
        """Log token revocation"""
        ip, user_agent = SecurityLogger.extract_request_info(request)
        SecurityLogger.log_event(
            event_type="TOKEN_REVOKED",
            user_id=user_id,
            success="true",
            event_details={
                "token_type": token_type,
                "reason": reason,
                "timestamp": datetime.utcnow().isoformat()
            },
            ip_address=ip,
            user_agent=user_agent
        )

    @staticmethod
    def log_password_change(user_id: str, request: Request, success: bool = True):
        """Log password change event"""
        ip, user_agent = SecurityLogger.extract_request_info(request)
        SecurityLogger.log_event(
            event_type="PASSWORD_CHANGED",
            user_id=user_id,
            success="true" if success else "false",
            event_details={
                "timestamp": datetime.utcnow().isoformat(),
                "all_tokens_revoked": True
            },
            ip_address=ip,
            user_agent=user_agent
        )