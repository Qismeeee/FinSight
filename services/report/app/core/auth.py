import os
import jwt
import uuid
import hashlib
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from typing import Optional

from app.core.database import get_database

security = HTTPBearer()

# JWT Configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "your-secret-key-here")
ALGORITHM = "HS256"


def verify_token(token: str) -> Optional[dict]:
    """Verify JWT token and return payload"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.PyJWTError:
        return None


def get_current_user_id(authorization: str = Depends(security)) -> uuid.UUID:
    """Extract user ID from JWT token and convert to UUID"""
    token = authorization.credentials
    
    payload = verify_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "INVALID_TOKEN", "message": "Invalid or expired token"}
        )
    
    email = payload.get("sub")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "INVALID_TOKEN_PAYLOAD", "message": "Token missing user information"}
        )
    
    # Convert email to deterministic UUID
    return email_to_uuid(email)


def email_to_uuid(email: str) -> uuid.UUID:
    """Convert email to deterministic UUID using SHA-256 hash"""
    # Create deterministic UUID from email hash
    hash_bytes = hashlib.sha256(email.encode('utf-8')).digest()
    # Use first 16 bytes for UUID
    return uuid.UUID(bytes=hash_bytes[:16])