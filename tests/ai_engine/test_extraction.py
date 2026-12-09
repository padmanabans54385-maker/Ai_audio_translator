"""Phase 3 tests for media validation, FFmpeg audio extraction, and audio conversion."""

from pathlib import Path
import subprocess
import tempfile

import pytest
import soundfile as sf

from ai_engine.extraction.audio_extractor import (
    AudioExtractionError,
    cleanup_temp_dir,
    convert_audio_format,
    extract_audio_tracks,
)
from ai_engine.extraction.validator import (
    MediaValidationError,
    inspect_media,
    validate_video_for_dubbing,
)


def _generate_mp4(target: Path, with_audio: bool = True, duration: int = 2) -> Path:
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c=blue:s=320x240:d={duration}",
    ]
    if with_audio:
        cmd.extend(["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=44100:duration={duration}"])
    cmd.extend(["-t", str(duration), "-c:v", "libx264"])
    if with_audio:
        cmd.extend(["-c:a", "aac"])
    else:
        cmd.append("-an")
    cmd.append(str(target))
    subprocess.run(cmd, check=True, capture_output=True)
    return target


def test_media_validator_inspects_streams_and_rejects_no_audio() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        av_video = _generate_mp4(tmp / "with_audio.mp4", with_audio=True)
        mute_video = _generate_mp4(tmp / "no_audio.mp4", with_audio=False)

        info = inspect_media(av_video)
        assert info.has_audio is True
        assert info.width == 320
        assert info.height == 240
        assert info.duration >= 1.8

        with pytest.raises(MediaValidationError, match="audio stream"):
            validate_video_for_dubbing(mute_video, max_duration_seconds=60)

        with pytest.raises(MediaValidationError, match="exceeds maximum"):
            validate_video_for_dubbing(av_video, max_duration_seconds=1)


def test_ffmpeg_extract_audio_tracks_and_conversion() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        src_video = _generate_mp4(tmp / "speech_tone.mp4", with_audio=True, duration=2)
        original_size_before = src_video.stat().st_size

        out_dir = tmp / "extracted"
        temp_dir = tmp / "temp"
        result = extract_audio_tracks(src_video, output_dir=out_dir, temp_dir=temp_dir)

        assert result.original_audio_path.exists()
        assert result.asr_audio_path.exists()
        assert result.original_sample_rate == 44100
        assert result.asr_sample_rate == 16000
        assert result.asr_channels == 1
        assert result.is_silent is False
        assert result.peak_dbfs > -20.0
        # Original video remains untouched
        assert src_video.stat().st_size == original_size_before

        # Audio conversion helper via Pydub/FFmpeg
        converted_path = tmp / "converted_22k.wav"
        convert_audio_format(
            result.asr_audio_path,
            converted_path,
            target_format="wav",
            sample_rate=22050,
            channels=2,
        )
        conv_info = sf.info(str(converted_path))
        assert conv_info.samplerate == 22050
        assert conv_info.channels == 2

        # Cleanup temp dir
        (temp_dir / "scratch.tmp").write_text("temp")
        cleanup_temp_dir(temp_dir)
        assert not temp_dir.exists()


def test_extract_audio_tracks_raises_when_audio_missing() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        mute_video = _generate_mp4(tmp / "mute.mp4", with_audio=False)
        with pytest.raises(AudioExtractionError, match="audio stream"):
            extract_audio_tracks(mute_video, output_dir=tmp / "out")
