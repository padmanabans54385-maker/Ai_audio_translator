"""Pydantic schemas for uploaded videos."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class VideoResponse(BaseModel):
    """Metadata returned for an uploaded video."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    original_filename: Optional[str]
    mime_type: Optional[str]
    duration: Optional[float]
    file_size: int
    status: str
    created_at: datetime


class VideoListResponse(BaseModel):
    """Paginated or full list of user videos."""

    videos: List[VideoResponse]
    total: int
