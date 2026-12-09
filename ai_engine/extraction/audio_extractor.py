"""FFmpeg audio extraction and audio format conversion for speech recognition."""

from dataclasses import dataclass
import logging
from pathlib import Path
import shutil
import subprocess
from typing import Optional

import numpy as np
from pydub import AudioSegment
import soundfile as sf

from ai_engine.extraction.validator import MediaValidationError, validate_video_for_dubbing

logger = logging.getLogger("dubstudio.ai.extraction")


class AudioExtractionError(RuntimeError):
    """Raised when FFmpeg audio extraction or conversion fails."""


@dataclass(frozen=True)
class AudioExtractionResult:
    """Paths and acoustic diagnostics for extracted job audio tracks."""

    original_audio_path: Path
    asr_audio_path: Path
    duration: float
    original_sample_rate: int
    original_channels: int
    asr_sample_rate: int
    asr_channels: int
    peak_dbfs: float
    rms_dbfs: float
    is_silent: bool


def _run_ffmpeg(args: list[str], timeout_seconds: int = 300) -> None:
    """Execute an FFmpeg command safely without shell invocation."""
    try:
        proc = subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except FileNotFoundError as exc:
        raise AudioExtractionError("ffmpeg binary is not installed or not on PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise AudioExtractionError("FFmpeg audio extraction timed out.") from exc

    if proc.returncode != 0:
        detail = (proc.stderr or "").strip() or f"exit code {proc.returncode}"
        raise AudioExtractionError(f"FFmpeg processing failed: {detail}")


def analyze_wav_levels(wav_path: Path) -> tuple[float, int, int, float, float, bool]:
    """Read WAV diagnostics via soundfile without holding full video in memory."""
    info = sf.info(str(wav_path))
    data, _sr = sf.read(str(wav_path), dtype="float32", always_2d=True)
    if data.size == 0:
        return 0.0, info.samplerate, info.channels, -120.0, -120.0, True

    peak = float(np.max(np.abs(data)))
    rms = float(np.sqrt(np.mean(np.square(data))))
    peak_dbfs = round(20.0 * np.log10(max(peak, 1e-9)), 2)
    rms_dbfs = round(20.0 * np.log10(max(rms, 1e-9)), 2)
    is_silent = peak < 1e-4

    return round(float(info.duration), 3), info.samplerate, info.channels, peak_dbfs, rms_dbfs, is_silent


def convert_audio_format(
    input_path: Path,
    output_path: Path,
    target_format: str = "wav",
    sample_rate: int = 16000,
    channels: int = 1,
) -> Path:
    """Convert an audio file to target format, sample rate, and channel count using Pydub/FFmpeg."""
    if not input_path.exists():
        raise AudioExtractionError(f"Input audio file not found: {input_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    audio = AudioSegment.from_file(str(input_path))
    converted = audio.set_frame_rate(sample_rate).set_channels(channels)
    if target_format.lower() == "wav":
        converted = converted.set_sample_width(2)  # 16-bit PCM

    converted.export(str(output_path), format=target_format.lower())
    return output_path


def extract_audio_tracks(
    video_path: Path,
    output_dir: Path,
    temp_dir: Optional[Path] = None,
    max_duration_seconds: int = 1800,
    preserve_sample_rate: int = 44100,
    asr_sample_rate: int = 16000,
) -> AudioExtractionResult:
    """Extract preserved stereo/original audio and 16 kHz mono ASR WAV from a source video."""
    try:
        media_info = validate_video_for_dubbing(
            video_path, max_duration_seconds=max_duration_seconds
        )
    except MediaValidationError as exc:
        raise AudioExtractionError(str(exc)) from exc

    output_dir.mkdir(parents=True, exist_ok=True)
    if temp_dir is not None:
        temp_dir.mkdir(parents=True, exist_ok=True)

    original_audio_path = output_dir / "original_audio.wav"
    asr_audio_path = output_dir / "asr_16k_mono.wav"

    # 1. Extract high-quality WAV preserving channel structure (capped at 2 channels for mixing)
    preserved_channels = 1 if (media_info.audio_channels or 2) == 1 else 2
    _run_ffmpeg(
        [
            "-i",
            str(video_path),
            "-vn",
            "-acodec",
            "pcm_s16le",
            "-ar",
            str(preserve_sample_rate),
            "-ac",
            str(preserved_channels),
            str(original_audio_path),
        ]
    )

    # 2. Extract 16 kHz mono WAV formatted for Faster-Whisper & pyannote.audio
    _run_ffmpeg(
        [
            "-i",
            str(original_audio_path),
            "-acodec",
            "pcm_s16le",
            "-ar",
            str(asr_sample_rate),
            "-ac",
            "1",
            str(asr_audio_path),
        ]
    )

    duration, orig_sr, orig_ch, peak_dbfs, rms_dbfs, is_silent = analyze_wav_levels(
        original_audio_path
    )
    asr_info = sf.info(str(asr_audio_path))

    logger.info(
        "Extracted audio from %s (duration=%.2fs, orig=%dHz/%dch, asr=%dHz/%dch, silent=%s)",
        video_path.name,
        duration,
        orig_sr,
        orig_ch,
        asr_info.samplerate,
        asr_info.channels,
        is_silent,
    )

    return AudioExtractionResult(
        original_audio_path=original_audio_path,
        asr_audio_path=asr_audio_path,
        duration=duration,
        original_sample_rate=orig_sr,
        original_channels=orig_ch,
        asr_sample_rate=asr_info.samplerate,
        asr_channels=asr_info.channels,
        peak_dbfs=peak_dbfs,
        rms_dbfs=rms_dbfs,
        is_silent=is_silent,
    )


def cleanup_temp_dir(temp_dir: Path) -> None:
    """Safely remove temporary job processing files if present."""
    if temp_dir.exists() and temp_dir.is_dir():
        shutil.rmtree(temp_dir, ignore_errors=True)
