"""Authentication and user profile Pydantic schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    """Payload for registering a new user account."""

    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    """Payload for user login."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserUpdateRequest(BaseModel):
    """Payload for updating current user profile."""

    name: Optional[str] = Field(None, min_length=2, max_length=120)


class UserProfileResponse(BaseModel):
    """Public-safe representation of an authenticated user."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    storage_quota_bytes: int
    storage_used_bytes: int
    created_at: datetime


class AuthTokenResponse(BaseModel):
    """Authentication response containing JWT access token and user profile."""

    access_token: str
    token_type: str = "bearer"
    user: UserProfileResponse


class MessageResponse(BaseModel):
    """Generic status message response."""

    message: str
