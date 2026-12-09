"""Authentication and user profile routes."""

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.database import get_db
from backend.app.models.user import User
from backend.app.schemas.auth import (
    AuthTokenResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    UserProfileResponse,
    UserUpdateRequest,
)
from backend.app.security.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

logger = logging.getLogger("dubstudio.auth")
router = APIRouter(prefix="/api/auth", tags=["authentication"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthTokenResponse:
    """Register a new user account with hashed password and default storage quota."""
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    settings = get_settings()
    quota_bytes = settings.default_user_quota_mb * 1024 * 1024

    user = User(
        name=payload.name.strip(),
        email=normalized_email,
        password_hash=hash_password(payload.password),
        storage_quota_bytes=quota_bytes,
        storage_used_bytes=0,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)
    logger.info("Registered new user id=%s", user.id)
    return AuthTokenResponse(
        access_token=token,
        user=UserProfileResponse.model_validate(user),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login_user(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthTokenResponse:
    """Authenticate an existing user and issue a JWT access token."""
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token(user.id)
    logger.info("User logged in id=%s", user.id)
    return AuthTokenResponse(
        access_token=token,
        user=UserProfileResponse.model_validate(user),
    )


@router.post("/logout", response_model=MessageResponse)
def logout_user(current_user: User = Depends(get_current_user)) -> MessageResponse:
    """Acknowledge client logout for the authenticated user."""
    logger.info("User logged out id=%s", current_user.id)
    return MessageResponse(message="Logged out successfully.")


@router.get("/me", response_model=UserProfileResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserProfileResponse:
    """Return the authenticated user's profile."""
    return UserProfileResponse.model_validate(current_user)


@router.patch("/me", response_model=UserProfileResponse)
def update_me(
    payload: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Update profile fields for the authenticated user."""
    if payload.name is not None:
        current_user.name = payload.name.strip()
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return UserProfileResponse.model_validate(current_user)


@router.delete("/me", response_model=MessageResponse)
def delete_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete the user account and any associated stored media files."""
    settings = get_settings()
    storage_root = settings.storage_path

    for video in current_user.videos:
        file_path = Path(video.original_file)
        if not file_path.is_absolute():
            file_path = (Path.cwd() / file_path).resolve()
        try:
            if file_path.exists() and storage_root in file_path.parents:
                file_path.unlink()
        except OSError as exc:
            logger.warning("Failed to remove video file %s during user deletion: %s", file_path, exc)

    user_id = current_user.id
    db.delete(current_user)
    db.commit()
    logger.info("Deleted user account and media id=%s", user_id)
    return MessageResponse(message="Account and associated media deleted.")
