from fastapi import APIRouter, Depends, HTTPException, status, Request, Form, File, UploadFile
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
import json
import uuid
import re
import logging
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from pathlib import Path

logger = logging.getLogger(__name__)

# Error message constants
ERROR_USER_NOT_FOUND = "User not found"
ERROR_INVALID_TOKEN = "Invalid or expired reset token"
ERROR_WEAK_PASSWORD = "Password does not meet security requirements"
ERROR_EMAIL_EXISTS = "A user with this email already exists"

from app.core.database import get_database
from app.core.security import get_password_hash, verify_password, create_access_token, create_refresh_token, verify_token
from app.core.token_blacklist import revoke_token, is_token_revoked
from app.core.security_logger import SecurityLogger
from app.models.user import User
from app.core.subscriptions import normalize_subscription_tier
from app.schemas.auth import (
    AuthResponse, UserProfile, TokenResponse, SecurityLogResponse, 
    LoginRequest, ChangePasswordRequest, UserRegistrationWithAvatar,
    RefreshTokenRequest, EmailVerificationRequest, UserProfileUpdate
)

router = APIRouter()
security = HTTPBearer()

def validate_password_strength(password: str) -> List[Dict[str, str]]:
    """Validate password meets security requirements"""
    errors = []

    if len(password) < 8:
        errors.append({"field": "password", "message": "Password must be at least 8 characters long"})

    if len(password) > 128:
        errors.append({"field": "password", "message": "Password must be no more than 128 characters long"})

    if not re.search(r'[A-Z]', password):
        errors.append({"field": "password", "message": "Password must contain at least one uppercase letter"})

    if not re.search(r'[a-z]', password):
        errors.append({"field": "password", "message": "Password must contain at least one lowercase letter"})

    if not re.search(r'\d', password):
        errors.append({"field": "password", "message": "Password must contain at least one number"})

    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        errors.append({"field": "password", "message": "Password must contain at least one special character"})

    # Check for common weak patterns - only exact matches
    password_lower = password.lower()
    common_patterns = ['123456', 'password', 'qwerty', 'abc123', '111111', 'letmein', 'admin', 'welcome']
    if password_lower in common_patterns:
        errors.append({"field": "password", "message": "Password is too common and easily guessable"})

    # Check if password is mostly repeated characters
    if len(set(password_lower)) < 4:
        errors.append({"field": "password", "message": "Password must contain more variety in characters"})

    return errors

def validate_file_upload(file: UploadFile, max_size_mb: int = 5) -> tuple[bytes, str]:
    """Securely validate and process file upload"""
    # Validate content type
    allowed_types = ["image/jpeg", "image/jpg", "image/png", "image/gif", "image/webp"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "INVALID_FILE_TYPE", "message": "Only JPEG, PNG, GIF, and WebP images are allowed"}
        )
    
    # Read content
    content = file.file.read()
    
    # Validate file size
    if len(content) > max_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={"error": "FILE_TOO_LARGE", "message": f"File size must be less than {max_size_mb}MB"}
        )
    
    # Validate file is not empty
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "EMPTY_FILE", "message": "Avatar file cannot be empty"}
        )
    
    # Validate file extension safely
    file_extension = "png"  # default
    if file.filename and "." in file.filename:
        extension = file.filename.split(".")[-1].lower()
        if extension in ["jpg", "jpeg", "png", "gif", "webp"]:
            file_extension = extension
    
    return content, file_extension

def get_current_user(authorization: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_database)):
    """Get current authenticated user from JWT token"""
    token = authorization.credentials

    # SECURITY: Validate JWT signature FIRST before checking blacklist
    payload = verify_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "INVALID_TOKEN", "message": "Invalid or expired token"}
        )

    # Only check blacklist for valid tokens
    if is_token_revoked(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "TOKEN_REVOKED", "message": "Token has been revoked"}
        )

    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "USER_NOT_FOUND", "message": ERROR_USER_NOT_FOUND}
        )
    return user

@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register_user(
    registration_data: UserRegistrationWithAvatar = Depends(UserRegistrationWithAvatar.as_form),
    db: Session = Depends(get_database)
):
    """Register a new user account with optional avatar upload"""
    existing_user = db.query(User).filter(User.email == registration_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": "EMAIL_ALREADY_EXISTS",
                "message": ERROR_EMAIL_EXISTS,
                "details": [{"field": "email", "message": "email already registered"}]
            }
        )

    # Handle avatar upload if provided
    avatar_url = None
    if registration_data.avatar and registration_data.avatar.filename:
        try:
            content, file_extension = validate_file_upload(registration_data.avatar)
            
            # Create upload directory
            upload_dir = Path("uploads/avatars")
            upload_dir.mkdir(parents=True, exist_ok=True)
            
            # Create unique filename
            unique_filename = f"{uuid.uuid4()}.{file_extension}"
            file_path = upload_dir / unique_filename
            
            # Write file securely
            with open(file_path, "wb") as buffer:
                buffer.write(content)
            
            avatar_url = f"/uploads/avatars/{unique_filename}"
            
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={"error": "FILE_UPLOAD_FAILED", "message": "Failed to save avatar file"}
            )

    # Validate password strength
    password_errors = validate_password_strength(registration_data.password)
    if password_errors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "WEAK_PASSWORD",
                "message": ERROR_WEAK_PASSWORD,
                "details": password_errors
            }
        )
    
    password_hash = get_password_hash(registration_data.password)
    
    logger.info(f"Creating user: {registration_data.email}")

    # Normalize and validate requested subscription tier against backend config
    subscription_tier = normalize_subscription_tier(getattr(registration_data, "subscription_tier", None))
    
    new_user = User(
        email=registration_data.email,
        first_name=registration_data.first_name,
        last_name=registration_data.last_name,
        password_hash=password_hash,
        subscription_tier=subscription_tier,
        email_verified=False,
        avatar_url=avatar_url,
        preferences=json.dumps({
            "currency": registration_data.currency.value,
            "timezone": registration_data.timezone.value,
            "notifications_enabled": registration_data.notifications_enabled
        })
    )

    try:
        db.add(new_user)
        logger.info(f"Added user to session: {registration_data.email}")
        db.commit()
        logger.info(f"Committed user: {registration_data.email}")
        db.refresh(new_user)
        logger.info(f"User created successfully: {new_user.id}, email: {new_user.email}")
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create user {registration_data.email}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "USER_CREATION_FAILED", "message": f"Failed to create user: {str(e)}"}
        )


    token_data = {"sub": str(new_user.id), "email": new_user.email, "role": new_user.role or "user"}
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)

    # Extract preferences - handle both dict and JSON string formats
    preferences_dict = None
    if isinstance(new_user.preferences, dict):
        preferences_dict = new_user.preferences
    elif new_user.preferences:
        preferences_dict = json.loads(new_user.preferences)
    
    user_profile = UserProfile(
        id=str(new_user.id),
        email=str(new_user.email),
        first_name=str(new_user.first_name),
        last_name=str(new_user.last_name),
        email_verified=bool(new_user.email_verified),
        created_at=new_user.created_at,  # type: ignore
        avatar_url=new_user.avatar_url,  # type: ignore
        preferences=preferences_dict  # type: ignore
    )

    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=3600,
        user=user_profile
    )

@router.post("/login", response_model=AuthResponse)
async def login_user(
    login_data: LoginRequest,
    request: Request,
    db: Session = Depends(get_database)
):
    """Authenticate user login"""
    from datetime import timedelta
    
    user = db.query(User).filter(User.email == login_data.email).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "INVALID_CREDENTIALS", "message": "Email or password is incorrect"}
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "ACCOUNT_DISABLED", "message": "Account is disabled"}
        )

    if user.locked_until and user.locked_until > datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "ACCOUNT_LOCKED", "message": "Account is temporarily locked due to multiple failed login attempts"}
        )

    if not verify_password(login_data.password, str(user.password_hash)):
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        if user.failed_login_attempts >= 5:
            user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=15)
        try:
            db.commit()
        except Exception as e:
            logger.error(f"Failed to update user failed login attempts: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "INVALID_CREDENTIALS", "message": "Email or password is incorrect"}
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    db.commit()

    token_data = {"sub": str(user.id), "email": user.email, "role": user.role or "user"}
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)

    from app.models.user_session import UserSession
    
    new_session = UserSession(
        user_id=user.id,
        session_token=access_token,
        refresh_token=refresh_token,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=3600),
        is_active=True
    )
    
    db.add(new_session)
    db.commit()

    # Parse preferences if stored as JSON string
    prefs = {}
    if hasattr(user, 'notification_preferences') and user.notification_preferences:
        import json
        if isinstance(user.notification_preferences, str):
            try:
                prefs = json.loads(user.notification_preferences)
            except (json.JSONDecodeError, TypeError):
                prefs = {}
        elif isinstance(user.notification_preferences, dict):
            prefs = user.notification_preferences
    
    user_profile = UserProfile(
        id=str(user.id),
        email=str(user.email),
        first_name=str(user.first_name) if user.first_name else "",
        last_name=str(user.last_name) if user.last_name else "",
        email_verified=bool(user.email_verified),
        created_at=user.created_at,  # type: ignore
        avatar_url=None,  # Avatar feature not implemented yet
        preferences=prefs
    )

    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=3600,
        user=user_profile
    )

@router.post("/refresh", response_model=TokenResponse)
async def refresh_token_endpoint(
    request: RefreshTokenRequest,
    db: Session = Depends(get_database)
):
    """Refresh access token"""
    if is_token_revoked(request.refresh_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "TOKEN_REVOKED", "message": "Refresh token has been revoked"}
        )

    payload = verify_token(request.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "INVALID_REFRESH_TOKEN", "message": "Invalid refresh token"}
        )

    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "USER_NOT_FOUND", "message": ERROR_USER_NOT_FOUND}
        )

    token_data = {"sub": str(user.id), "email": user.email, "role": user.role or "user"}
    access_token = create_access_token(token_data)

    return TokenResponse(access_token=access_token, expires_in=3600)

@router.post("/verify-email")
async def verify_email(
    request: EmailVerificationRequest,
    db: Session = Depends(get_database)
):
    """Verify user email address"""
    payload = verify_token(request.token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "INVALID_TOKEN", "message": "Invalid or expired verification token"}
        )

    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "USER_NOT_FOUND", "message": ERROR_USER_NOT_FOUND}
        )

    user.email_verified = True  # type: ignore
    db.commit()
    return {"message": "Email verified successfully"}

@router.post("/logout")
async def logout_user(
    authorization: HTTPAuthorizationCredentials = Depends(security),
    current_user: User = Depends(get_current_user)
):
    """Logout user (invalidate tokens)"""
    token = authorization.credentials
    payload = verify_token(token)
    if payload and payload.get("exp"):
        expires_in = payload["exp"] - int(datetime.now(timezone.utc).timestamp())
        if expires_in > 0:
            revoke_token(token, expires_in)

    return {"message": "Logout successful"}

@router.get("/me", response_model=UserProfile)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user profile (alias for /profile)"""
    # Extract preferences - handle both dict and JSON string formats
    preferences_dict = None
    if isinstance(current_user.preferences, dict):
        preferences_dict = current_user.preferences
    elif current_user.preferences:
        preferences_dict = json.loads(current_user.preferences)
    
    return UserProfile(
        id=str(current_user.id),
        email=str(current_user.email),
        first_name=str(current_user.first_name),
        last_name=str(current_user.last_name),
        email_verified=bool(current_user.email_verified),
        created_at=current_user.created_at,  # type: ignore
        avatar_url=current_user.avatar_url,  # type: ignore
        preferences=preferences_dict  # type: ignore
    )

@router.get("/profile", response_model=UserProfile)
async def get_user_profile(current_user: User = Depends(get_current_user)):
    """Get user profile information"""
    # Extract preferences - handle both dict and JSON string formats
    preferences_dict = None
    if isinstance(current_user.preferences, dict):
        preferences_dict = current_user.preferences
    elif current_user.preferences:
        preferences_dict = json.loads(current_user.preferences)
    
    return UserProfile(
        id=str(current_user.id),
        email=str(current_user.email),
        first_name=str(current_user.first_name),
        last_name=str(current_user.last_name),
        email_verified=bool(current_user.email_verified),
        created_at=current_user.created_at,  # type: ignore
        avatar_url=current_user.avatar_url,  # type: ignore
        preferences=preferences_dict  # type: ignore
    )

@router.put("/profile", response_model=UserProfile)
async def update_user_profile_put(
    first_name: Optional[str] = Form(None, description="First name"),
    last_name: Optional[str] = Form(None, description="Last name"),
    preferences: Optional[str] = Form(None, description="User preferences as JSON string"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_database)
):
    """Update user profile (PUT method)"""
    if first_name is not None:
        current_user.first_name = first_name  # type: ignore
    if last_name is not None:
        current_user.last_name = last_name  # type: ignore
    if preferences is not None:
        try:
            json.loads(preferences)  # Validate JSON
            current_user.preferences = preferences  # type: ignore
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": "INVALID_JSON", "message": "Preferences must be valid JSON"}
            )

    db.commit()
    db.refresh(current_user)

    # Extract preferences - handle both dict and JSON string formats
    preferences_dict = None
    if isinstance(current_user.preferences, dict):
        preferences_dict = current_user.preferences
    elif current_user.preferences:
        preferences_dict = json.loads(current_user.preferences)

    return UserProfile(
        id=str(current_user.id),
        email=str(current_user.email),
        first_name=str(current_user.first_name),
        last_name=str(current_user.last_name),
        email_verified=bool(current_user.email_verified),
        created_at=current_user.created_at,  # type: ignore
        avatar_url=current_user.avatar_url,  # type: ignore
        preferences=preferences_dict  # type: ignore
    )

@router.patch("/profile", response_model=UserProfile)
async def update_user_profile(
    first_name: Optional[str] = Form(None, description="First name"),
    last_name: Optional[str] = Form(None, description="Last name"),
    preferences: Optional[str] = Form(None, description="User preferences as JSON string"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_database)
):
    """Update user profile"""
    if first_name is not None:
        current_user.first_name = first_name  # type: ignore
    if last_name is not None:
        current_user.last_name = last_name  # type: ignore
    if preferences is not None:
        try:
            json.loads(preferences)  # Validate JSON
            current_user.preferences = preferences  # type: ignore
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": "INVALID_JSON", "message": "Preferences must be valid JSON"}
            )

    db.commit()
    db.refresh(current_user)

    # Extract preferences - handle both dict and JSON string formats
    preferences_dict = None
    if isinstance(current_user.preferences, dict):
        preferences_dict = current_user.preferences
    elif current_user.preferences:
        preferences_dict = json.loads(current_user.preferences)

    return UserProfile(
        id=str(current_user.id),
        email=str(current_user.email),
        first_name=str(current_user.first_name),
        last_name=str(current_user.last_name),
        email_verified=bool(current_user.email_verified),
        created_at=current_user.created_at,  # type: ignore
        avatar_url=current_user.avatar_url,  # type: ignore
        preferences=preferences_dict  # type: ignore
    )

@router.post("/profile/avatar")
async def upload_avatar(
    avatar: UploadFile = File(..., description="Avatar image file (JPEG/PNG, max 5MB)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_database)
):
    """Upload user avatar"""
    try:
        content, file_extension = validate_file_upload(avatar)
        
        upload_dir = Path("uploads/avatars")
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        unique_filename = f"{uuid.uuid4()}.{file_extension}"
        file_path = upload_dir / unique_filename
        
        with open(file_path, "wb") as buffer:
            buffer.write(content)
        
        # Delete old avatar if exists
        if current_user.avatar_url:
            old_path = Path(f".{current_user.avatar_url}")
            if old_path.exists() and old_path.is_file():
                try:
                    old_path.unlink()
                except Exception as e:
                    logger.warning(f"Failed to delete old avatar {old_path}: {e}")
        
        avatar_url = f"/uploads/avatars/{unique_filename}"
        current_user.avatar_url = avatar_url  # type: ignore
        db.commit()
        
        return {"avatar_url": avatar_url, "message": "Avatar uploaded successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "UPLOAD_FAILED", "message": "Failed to upload avatar"}
        )

@router.delete("/profile/avatar")
async def delete_avatar(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_database)
):
    """Remove user avatar"""
    if current_user.avatar_url:
        try:
            # Validate the avatar URL belongs to this user and is safe
            if not current_user.avatar_url.startswith("/uploads/avatars/"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"error": "INVALID_AVATAR_URL", "message": "Invalid avatar URL"}
                )
            
            # Extract filename and validate it's a UUID
            filename = current_user.avatar_url.split("/")[-1]
            try:
                # Validate filename format (UUID.extension)
                name_part = filename.split(".")[0]
                uuid.UUID(name_part)  # This will raise ValueError if not a valid UUID
            except (ValueError, IndexError):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"error": "INVALID_FILENAME", "message": "Invalid avatar filename"}
                )
            
            # Construct safe file path
            avatar_dir = Path("uploads/avatars")
            file_path = avatar_dir / filename
            
            # Additional safety check - ensure path is within avatar directory
            if not str(file_path.resolve()).startswith(str(avatar_dir.resolve())):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"error": "PATH_TRAVERSAL", "message": "Invalid file path"}
                )
            
            # Delete file if it exists
            if file_path.exists() and file_path.is_file():
                file_path.unlink()
                
        except HTTPException:
            raise
        except Exception as e:
            logger.warning(f"Failed to delete avatar file: {e}")
        
        current_user.avatar_url = None  # type: ignore
        db.commit()

    return {"message": "Avatar removed successfully"}

@router.post("/forgot-password")
async def forgot_password(
    email: str = Form(..., description="Email address for password reset"),
    db: Session = Depends(get_database)
):
    """Request password reset email"""
    # Find user by email
    user = db.query(User).filter(User.email == email).first()
    
    # Always return success message for security (don't leak user existence)
    # But only generate token if user exists
    if user:
        # Generate reset token (JWT with type "reset" and short expiry)
        reset_token_data = {
            "sub": str(user.id),
            "email": user.email,
            "type": "reset"
        }
        # Create token with 1 hour expiry
        from jose import jwt
        from datetime import timedelta
        expire = datetime.now(timezone.utc) + timedelta(hours=1)
        reset_token_data.update({"exp": expire})
        
        from app.core.security import SECRET_KEY, ALGORITHM
        reset_token = jwt.encode(reset_token_data, SECRET_KEY, algorithm=ALGORITHM)
        
        # Log the reset attempt
        from app.models.security_log import SecurityLog
        log = SecurityLog(
            user_id=user.id,
            event_type="password_reset_requested",
            event_details=f"Password reset requested for {email}",
            ip_address=None,
            success="true"
        )
        db.add(log)
        db.commit()
        
        logger.info(f"Password reset token generated for user: {email}")
        # In production, send this token via email
        # For now, we just log the event
    
    # Always return generic success message
    return {"message": "Reset password email sent"}

@router.post("/reset-password")
async def reset_password(
    token: str = Form(..., description="Password reset token"),
    new_password: str = Form(..., description="New password"),
    db: Session = Depends(get_database)
):
    """Reset password using reset token"""
    # Verify reset token
    payload = verify_token(token)
    if not payload or payload.get("type") != "reset":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "INVALID_TOKEN", "message": ERROR_INVALID_TOKEN}
        )
    
    # Find user
    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "USER_NOT_FOUND", "message": ERROR_USER_NOT_FOUND}
        )
    
    # Validate new password strength
    password_errors = validate_password_strength(new_password)
    if password_errors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "WEAK_PASSWORD",
                "message": ERROR_WEAK_PASSWORD,
                "details": password_errors
            }
        )
    
    # Update password
    user.password_hash = get_password_hash(new_password)  # type: ignore
    
    # Log the password reset
    from app.models.security_log import SecurityLog
    log = SecurityLog(
        user_id=user.id,
        event_type="password_reset_completed",
        event_details="Password successfully reset",
        ip_address=None,
        success="true"
    )
    db.add(log)
    db.commit()
    
    logger.info(f"Password reset successful for user: {user.email}")
    
    return {"message": "Password reset successfully"}

@router.post("/change-password")
async def change_password(
    password_data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    authorization: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_database)
):
    """Change user password and revoke all tokens"""
    if not verify_password(password_data.current_password, str(current_user.password_hash)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "INVALID_PASSWORD", "message": "Current password is incorrect"}
        )

    current_user.password_hash = get_password_hash(password_data.new_password)  # type: ignore
    db.commit()

    token = authorization.credentials
    payload = verify_token(token)
    if payload and payload.get("exp"):
        expires_in = payload["exp"] - int(datetime.now(timezone.utc).timestamp())
        if expires_in > 0:
            revoke_token(token, expires_in)


    return {
        "message": "Password changed successfully",
        "note": "Please login again with your new password"
    }

@router.get("/security-logs", response_model=List[SecurityLogResponse])
async def get_user_security_logs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_database),
    limit: int = 50
):
    """Get user's security audit log (login history, etc.)"""
    from app.models.security_log import SecurityLog

    logs = db.query(SecurityLog).filter(
        SecurityLog.user_id == current_user.id
    ).order_by(SecurityLog.created_at.desc()).limit(limit).all()

    return [
        SecurityLogResponse(
            id=str(log.id),
            event_type=str(log.event_type),
            event_details=str(log.event_details) if log.event_details else None,
            ip_address=str(log.ip_address) if log.ip_address else None,
            success=str(log.success),
            created_at=log.created_at  # type: ignore
        ) for log in logs
    ]

@router.get("/uploads/avatars/{filename}")
async def get_avatar(filename: str):
    """Serve avatar images"""
    file_path = Path(f"uploads/avatars/{filename}")
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "FILE_NOT_FOUND", "message": "Avatar file not found"}
        )
    
    return FileResponse(
        path=str(file_path),
        media_type="image/png",
        filename=filename
    )
