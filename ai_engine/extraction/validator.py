"""Media container validation and ffprobe metadata inspection."""

from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
from typing import Optional


class MediaValidationError(ValueError):
    """Raised when a video or audio file fails validation."""


@dataclass(frozen=True)
class MediaInfo:
    """Structured video and audio stream metadata from ffprobe."""

    duration: float
    video_codec: Optional[str]
    width: Optional[int]
    height: Optional[int]
    fps: Optional[float]
    has_audio: bool
    audio_codec: Optional[str]
    audio_sample_rate: Optional[int]
    audio_channels: Optional[int]


def _parse_fps(rate_str: Optional[str]) -> Optional[float]:
    if not rate_str or "/" not in rate_str:
        return None
    num_str, den_str = rate_str.split("/", 1)
    try:
        num = float(num_str)
        den = float(den_str)
        return round(num / den, 3) if den > 0 else None
    except ValueError:
        return None


def inspect_media(file_path: Path, timeout_seconds: int = 15) -> MediaInfo:
    """Inspect a media file using ffprobe and return structured stream info."""
    if not file_path.exists():
        raise MediaValidationError(f"Media file does not exist: {file_path}")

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
            timeout=timeout_seconds,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("ffprobe is not installed or not on PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise MediaValidationError("Timed out inspecting media container.") from exc

    if result.returncode != 0:
        raise MediaValidationError("Uploaded file is not a valid or readable media container.")

    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise MediaValidationError("Failed to parse media metadata from ffprobe.") from exc

    streams = payload.get("streams", [])
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video_stream is None:
        raise MediaValidationError("Uploaded file does not contain a valid video stream.")

    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    duration_raw = payload.get("format", {}).get("duration") or video_stream.get("duration")
    try:
        duration = float(duration_raw) if duration_raw is not None else 0.0
    except (TypeError, ValueError):
        duration = 0.0

    if duration <= 0:
        raise MediaValidationError("Could not determine a valid positive video duration.")

    sample_rate = None
    channels = None
    if audio_stream is not None:
        try:
            sample_rate = int(audio_stream["sample_rate"]) if audio_stream.get("sample_rate") else None
        except (TypeError, ValueError):
            sample_rate = None
        try:
            channels = int(audio_stream["channels"]) if audio_stream.get("channels") else None
        except (TypeError, ValueError):
            channels = None

    return MediaInfo(
        duration=round(duration, 3),
        video_codec=video_stream.get("codec_name"),
        width=video_stream.get("width"),
        height=video_stream.get("height"),
        fps=_parse_fps(video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate")),
        has_audio=audio_stream is not None,
        audio_codec=audio_stream.get("codec_name") if audio_stream else None,
        audio_sample_rate=sample_rate,
        audio_channels=channels,
    )


def validate_video_for_dubbing(file_path: Path, max_duration_seconds: int) -> MediaInfo:
    """Validate that a video has both video and audio streams within duration limits."""
    info = inspect_media(file_path)
    if info.duration > max_duration_seconds:
        raise MediaValidationError(
            f"Video duration ({info.duration:.1f}s) exceeds maximum allowed limit "
            f"of {max_duration_seconds}s."
        )
    if not info.has_audio:
        raise MediaValidationError(
            "Source video does not contain an audio stream to transcribe and dub."
        )
    return info
