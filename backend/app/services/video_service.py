"""Video validation, safe storage, ffprobe inspection, and cleanup utilities."""

import json
import logging
from pathlib import Path
import subprocess
from typing import Optional
import uuid

from fastapi import HTTPException, UploadFile, status

from backend.app.config import get_settings
from backend.app.models.user import User

logger = logging.getLogger("dubstudio.videos")

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm"}
CHUNK_SIZE_BYTES = 1024 * 1024  # 1 MiB


def sanitize_filename(filename: Optional[str]) -> str:
    """Return a clean basename safe for display without directory traversal."""
    if not filename:
        return "untitled.mp4"
    return Path(filename).name[:255]


def validate_video_extension(filename: Optional[str]) -> str:
    """Validate and return normalized lowercase file extension."""
    clean_name = sanitize_filename(filename)
    ext = Path(clean_name).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_VIDEO_EXTENSIONS))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported video format '{ext or 'none'}'. Allowed formats: {allowed}.",
        )
    return ext


def probe_video_duration(file_path: Path) -> float:
    """Inspect video container via ffprobe to verify video stream and extract duration."""
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(file_path),
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Media inspector (ffprobe) is not available on this server.",
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Timed out inspecting uploaded video file.",
        ) from exc

    if result.returncode != 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is not a valid or readable video container.",
        )

    try:
        metadata = json.loads(result.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to parse video metadata.",
        ) from exc

    streams = metadata.get("streams", [])
    has_video_stream = any(stream.get("codec_type") == "video" for stream in streams)
    if not has_video_stream:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file does not contain a valid video stream.",
        )

    duration_raw = metadata.get("format", {}).get("duration")
    if duration_raw is None:
        for stream in streams:
            if stream.get("codec_type") == "video" and stream.get("duration") is not None:
                duration_raw = stream.get("duration")
                break

    try:
        duration = float(duration_raw) if duration_raw is not None else 0.0
    except (TypeError, ValueError):
        duration = 0.0

    if duration <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not determine a valid positive video duration.",
        )

    return round(duration, 3)


async def save_uploaded_video(upload_file: UploadFile, user: User) -> tuple[Path, int, float, str]:
    """Stream uploaded video safely to user-scoped storage, enforcing size, quota, and duration."""
    settings = get_settings()
    ext = validate_video_extension(upload_file.filename)
    clean_name = sanitize_filename(upload_file.filename)

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    remaining_quota = max(0, user.storage_quota_bytes - user.storage_used_bytes)

    user_upload_dir = settings.storage_path / "uploads" / str(user.id)
    user_upload_dir.mkdir(parents=True, exist_ok=True)
    target_path = user_upload_dir / f"{uuid.uuid4().hex}{ext}"

    total_bytes = 0
    try:
        with target_path.open("wb") as out_file:
            while True:
                chunk = await upload_file.read(CHUNK_SIZE_BYTES)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum allowed upload size of {settings.max_upload_size_mb} MB.",
                    )
                if total_bytes > remaining_quota:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="Insufficient storage quota remaining for this upload.",
                    )
                out_file.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded video file is empty.",
            )

        duration = probe_video_duration(target_path)
        if duration > settings.max_video_duration_seconds:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Video duration ({duration:.1f}s) exceeds maximum allowed limit "
                    f"of {settings.max_video_duration_seconds}s."
                ),
            )
    except Exception:
        if target_path.exists():
            try:
                target_path.unlink()
            except OSError:
                logger.warning("Failed to clean up partial upload %s", target_path)
        raise
    finally:
        await upload_file.close()

    return target_path, total_bytes, duration, clean_name


def delete_stored_file(file_path_str: str) -> None:
    """Safely delete a stored file only if it resides inside the configured storage root."""
    settings = get_settings()
    storage_root = settings.storage_path
    file_path = Path(file_path_str)
    if not file_path.is_absolute():
        file_path = (Path.cwd() / file_path).resolve()
    else:
        file_path = file_path.resolve()

    if storage_root in file_path.parents and file_path.exists():
        file_path.unlink()
