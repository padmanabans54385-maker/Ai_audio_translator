"""User ORM model."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING, List

from sqlalchemy import BigInteger, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base

if TYPE_CHECKING:
    from backend.app.models.dubbing import DubbingJob
    from backend.app.models.video import Video


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class User(Base):
    """Registered platform user account."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_quota_bytes: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=2 * 1024 * 1024 * 1024
    )
    storage_used_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    videos: Mapped[List["Video"]] = relationship(
        "Video", back_populates="user", cascade="all, delete-orphan"
    )
    dubbing_jobs: Mapped[List["DubbingJob"]] = relationship(
        "DubbingJob", back_populates="user", cascade="all, delete-orphan"
    )
