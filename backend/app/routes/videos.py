"""Video upload, listing, preview streaming, and deletion routes."""

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.user import User
from backend.app.models.video import Video
from backend.app.schemas.auth import MessageResponse
from backend.app.schemas.video import VideoListResponse, VideoResponse
from backend.app.security.auth import get_current_user
from backend.app.services.video_service import delete_stored_file, save_uploaded_video

logger = logging.getLogger("dubstudio.videos")
router = APIRouter(prefix="/api/videos", tags=["videos"])


def _get_owned_video(video_id: int, user_id: int, db: Session) -> Video:
    """Fetch a video by ID and enforce ownership."""
    video = db.get(Video, video_id)
    if video is None or video.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found.",
        )
    return video


@router.post("/upload", response_model=VideoResponse, status_code=status.HTTP_201_CREATED)
async def upload_video(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoResponse:
    """Upload and validate a source video file for the authenticated user."""
    saved_path, file_size, duration, clean_name = await save_uploaded_video(file, current_user)

    video = Video(
        user_id=current_user.id,
        original_file=str(saved_path),
        original_filename=clean_name,
        mime_type=file.content_type or "video/mp4",
        duration=duration,
        file_size=file_size,
        status="uploaded",
    )
    current_user.storage_used_bytes += file_size

    db.add(video)
    db.add(current_user)
    db.commit()
    db.refresh(video)

    logger.info("Uploaded video id=%s user_id=%s size=%s", video.id, current_user.id, file_size)
    return VideoResponse.model_validate(video)


@router.get("", response_model=VideoListResponse)
def list_videos(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoListResponse:
    """List all videos uploaded by the authenticated user."""
    stmt = (
        select(Video)
        .where(Video.user_id == current_user.id)
        .order_by(Video.created_at.desc())
    )
    videos = list(db.scalars(stmt).all())
    return VideoListResponse(
        videos=[VideoResponse.model_validate(v) for v in videos],
        total=len(videos),
    )


@router.get("/{video_id}", response_model=VideoResponse)
def get_video(
    video_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoResponse:
    """Return metadata for a single owned video."""
    video = _get_owned_video(video_id, current_user.id, db)
    return VideoResponse.model_validate(video)


@router.get("/{video_id}/stream")
def stream_video(
    video_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Stream an owned source video file for authenticated preview."""
    video = _get_owned_video(video_id, current_user.id, db)
    file_path = Path(video.original_file)
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored video file is missing.",
        )
    return FileResponse(
        path=file_path,
        media_type=video.mime_type or "video/mp4",
        filename=video.original_filename or file_path.name,
    )


@router.delete("/{video_id}", response_model=MessageResponse)
def delete_video(
    video_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete an owned video file, associated jobs, and reclaim storage quota."""
    video = _get_owned_video(video_id, current_user.id, db)
    reclaimed_bytes = video.file_size
    stored_path = video.original_file

    db.delete(video)
    current_user.storage_used_bytes = max(0, current_user.storage_used_bytes - reclaimed_bytes)
    db.add(current_user)
    db.commit()

    delete_stored_file(stored_path)
    logger.info("Deleted video id=%s user_id=%s", video_id, current_user.id)
    return MessageResponse(message="Video deleted successfully.")
