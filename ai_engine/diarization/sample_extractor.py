"""Extract clean speaker reference voice samples from extracted job audio."""

import logging
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

import numpy as np
import soundfile as sf

logger = logging.getLogger("dubstudio.ai.diarization.sample")


def extract_speaker_reference_audio(
    source_wav_path: Path,
    intervals: Iterable[Tuple[float, float]],
    output_path: Path,
    max_duration_seconds: float = 15.0,
) -> Optional[Path]:
    """Concatenate up to max_duration_seconds of a speaker's audio spans into a WAV sample."""
    if not source_wav_path.exists():
        logger.warning("Cannot extract speaker sample; source WAV missing: %s", source_wav_path)
        return None

    sorted_intervals = sorted(
        [(max(0.0, float(s)), max(0.0, float(e))) for s, e in intervals if e > s],
        key=lambda pair: pair[0],
    )
    if not sorted_intervals:
        return None

    info = sf.info(str(source_wav_path))
    sample_rate = info.samplerate
    channels = info.channels
    total_frames = info.frames
    max_frames = int(max_duration_seconds * sample_rate)
    pad_frames = int(0.1 * sample_rate)
    silence_pad = np.zeros((pad_frames, channels), dtype="float32")

    collected_chunks: List[np.ndarray] = []
    accumulated_frames = 0

    with sf.SoundFile(str(source_wav_path), mode="r") as wav_file:
        for start_sec, end_sec in sorted_intervals:
            if accumulated_frames >= max_frames:
                break
            start_frame = min(total_frames, int(start_sec * sample_rate))
            end_frame = min(total_frames, int(end_sec * sample_rate))
            frame_count = end_frame - start_frame
            if frame_count <= 0:
                continue

            remaining = max_frames - accumulated_frames
            frames_to_read = min(frame_count, remaining)

            wav_file.seek(start_frame)
            chunk = wav_file.read(frames=frames_to_read, dtype="float32", always_2d=True)
            if chunk.size == 0:
                continue

            if collected_chunks:
                collected_chunks.append(silence_pad)
            collected_chunks.append(chunk)
            accumulated_frames += chunk.shape[0]

    if not collected_chunks:
        return None

    merged = np.vstack(collected_chunks)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_path), merged, sample_rate, subtype="PCM_16")
    logger.info(
        "Wrote speaker reference sample %s (%.2fs, %dHz)",
        output_path.name,
        merged.shape[0] / float(sample_rate),
        sample_rate,
    )
    return output_path
