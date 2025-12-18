from pydantic import BaseModel, EmailStr, Field
from typing import Optional, Dict, Any, Annotated
from datetime import datetime
import uuid
from enum import Enum
from fastapi import Form, File, UploadFile


class Timezone(str, Enum):
    """Timezone options for user preferences"""
    AMERICA_NEW_YORK = "America/New_York"
    AMERICA_LOS_ANGELES = "America/Los_Angeles"
    AMERICA_CHICAGO = "America/Chicago"
    EUROPE_LONDON = "Europe/London"
    EUROPE_PARIS = "Europe/Paris"
    ASIA_TOKYO = "Asia/Tokyo"
    ASIA_SINGAPORE = "Asia/Singapore"
    ASIA_HO_CHI_MINH = "Asia/Ho_Chi_Minh"
    AUSTRALIA_SYDNEY = "Australia/Sydney"


class Currency(str, Enum):
    """Currency options for user preferences"""
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"
    JPY = "JPY"
    CAD = "CAD"
    AUD = "AUD"
    CHF = "CHF"
    CNY = "CNY"
    INR = "INR"
    VND = "VND"


class UserRegistrationWithAvatar(BaseModel):
    """Form data registration with optional avatar upload"""
    email: EmailStr
    password: str
    first_name: str
    last_name: str
    currency: Currency = Currency.USD
    timezone: Timezone = Timezone.AMERICA_NEW_YORK
    notifications_enabled: bool = True
    # Requested subscription tier (plan code). Validated against backend config.
    subscription_tier: Optional[str] = "free"
    avatar: Optional[UploadFile] = None

    @classmethod
    def as_form(
        cls,
        email: EmailStr = Form(..., description="Contact email address"),
        password: str = Form(..., min_length=8, description="User password (minimum 8 characters)"),
        first_name: str = Form(..., description="User first name"),
        last_name: str = Form(..., description="User last name"),
        currency: Currency = Form(Currency.USD, description="Preferred currency"),
        timezone: Timezone = Form(Timezone.AMERICA_NEW_YORK, description="User timezone"),
        notifications_enabled: bool = Form(True, description="Enable email notifications"),
        subscription_tier: Optional[str] = Form("free", description="Requested subscription plan tier (e.g. free, pro, business)"),
        avatar: Optional[UploadFile] = File(None, description="Avatar image file (optional, JPEG/PNG, max 5MB)")
    ):
        return cls(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            currency=currency,
            timezone=timezone,
            notifications_enabled=notifications_enabled,
            subscription_tier=subscription_tier,
            avatar=avatar
        )


class UserRegistration(BaseModel):
    email: Annotated[EmailStr, Field(description="Contact email address")]
    password: Annotated[str, Field(min_length=8, description="User password (minimum 8 characters)")]
    first_name: Annotated[str, Field(min_length=1, description="User first name")]
    last_name: Annotated[str, Field(min_length=1, description="User last name")]
    currency: Annotated[Currency, Field(
        default=Currency.USD, 
        description="Select your preferred currency",
        examples=["USD", "EUR", "GBP", "JPY", "VND"]
    )]
    timezone: Annotated[Timezone, Field(
        default=Timezone.AMERICA_NEW_YORK, 
        description="Select your timezone",
        examples=["America/New_York", "Asia/Ho_Chi_Minh", "Europe/London", "Asia/Tokyo"]
    )]
    notifications_enabled: Annotated[bool, Field(default=True, description="Enable email notifications")]


class LoginRequest(BaseModel):
    email: Annotated[EmailStr, Field(description="user email address")]
    password: Annotated[str, Field(description="user password")]


class UserProfile(BaseModel):
    id: str
    email: str
    first_name: str
    last_name: str
    email_verified: bool
    created_at: datetime
    avatar_url: Optional[str] = None
    preferences: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class UserProfileUpdate(BaseModel):
    first_name: Annotated[Optional[str], Field(None, min_length=1, description="update first name")]
    last_name: Annotated[Optional[str], Field(None, min_length=1, description="update last name")]
    preferences: Annotated[Optional[Dict[str, Any]], Field(None, description="user preferences JSON")]


class ChangePasswordRequest(BaseModel):
    current_password: Annotated[str, Field(description="your current password")]
    new_password: Annotated[str, Field(min_length=8, description="new password (min 8 chars)")]


class RefreshTokenRequest(BaseModel):
    refresh_token: Annotated[str, Field(description="JWT refresh token")]


class EmailVerificationRequest(BaseModel):
    token: Annotated[str, Field(description="email verification token")]


class SecurityLogResponse(BaseModel):
    id: str
    event_type: str
    event_details: Optional[str]
    ip_address: Optional[str]
    success: str
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    expires_in: int


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    expires_in: int
    user: UserProfile


class ErrorResponse(BaseModel):
    error: str
    message: str
    details: Optional[list] = None