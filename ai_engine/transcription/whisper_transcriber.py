"""Faster-Whisper speech recognition with lazy loading and memory cleanup."""

from dataclasses import dataclass
import gc
import logging
import math
from pathlib import Path
from typing import Any, Callable, List, Optional

logger = logging.getLogger("dubstudio.ai.transcription")


class TranscriptionError(RuntimeError):
    """Raised when Faster-Whisper speech recognition fails."""


@dataclass(frozen=True)
class TranscriptSegmentResult:
    """Single timestamped speech segment produced by Faster-Whisper."""

    segment_index: int
    start_time: float
    end_time: float
    text: str
    confidence: Optional[float]
    avg_logprob: Optional[float]
    no_speech_prob: Optional[float]


@dataclass(frozen=True)
class TranscriptionOutput:
    """Full transcription output including detected language and segments."""

    detected_language: str
    language_probability: float
    duration: float
    segments: List[TranscriptSegmentResult]


def _compute_confidence(avg_logprob: Optional[float], no_speech_prob: Optional[float]) -> Optional[float]:
    """Convert Whisper segment log-probability into a bounded [0, 1] confidence score."""
    if avg_logprob is not None:
        try:
            score = math.exp(float(avg_logprob))
            return round(max(0.0, min(1.0, score)), 4)
        except (OverflowError, ValueError):
            pass
    if no_speech_prob is not None:
        return round(max(0.0, min(1.0, 1.0 - float(no_speech_prob))), 4)
    return None


class FasterWhisperTranscriber:
    """Wrapper around Faster-Whisper with lazy model loading and explicit unload."""

    def __init__(
        self,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        cpu_threads: int = 4,
        model_factory: Optional[Callable[..., Any]] = None,
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.cpu_threads = cpu_threads
        self._model_factory = model_factory
        self._model: Any = None

    def _load_model(self) -> Any:
        if self._model is not None:
            return self._model

        logger.info(
            "Loading Faster-Whisper model=%s device=%s compute_type=%s",
            self.model_size,
            self.device,
            self.compute_type,
        )
        try:
            if self._model_factory is not None:
                self._model = self._model_factory(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type,
                )
            else:
                from faster_whisper import WhisperModel

                self._model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type,
                    cpu_threads=self.cpu_threads,
                )
        except Exception as exc:
            raise TranscriptionError(f"Failed to load Faster-Whisper model: {exc}") from exc

        return self._model

    def unload(self) -> None:
        """Release model weights from memory after inference completes."""
        if self._model is not None:
            self._model = None
            gc.collect()
            logger.info("Unloaded Faster-Whisper model from memory")

    def transcribe(
        self,
        audio_path: Path,
        language: Optional[str] = None,
        vad_filter: bool = True,
    ) -> TranscriptionOutput:
        """Transcribe a 16 kHz mono WAV file and return detected language and segments."""
        if not audio_path.exists():
            raise TranscriptionError(f"ASR audio file does not exist: {audio_path}")

        normalized_lang = None
        if language and language.strip().lower() not in {"", "auto"}:
            normalized_lang = language.strip().lower()

        model = self._load_model()
        try:
            raw_segments, info = model.transcribe(
                str(audio_path),
                language=normalized_lang,
                vad_filter=vad_filter,
                beam_size=5,
            )

            segments: List[TranscriptSegmentResult] = []
            for idx, seg in enumerate(raw_segments):
                text = (getattr(seg, "text", "") or "").strip()
                if not text:
                    continue
                start_time = round(float(getattr(seg, "start", 0.0)), 3)
                end_time = round(float(getattr(seg, "end", start_time)), 3)
                if end_time < start_time:
                    end_time = start_time
                avg_logprob = getattr(seg, "avg_logprob", None)
                no_speech_prob = getattr(seg, "no_speech_prob", None)
                segments.append(
                    TranscriptSegmentResult(
                        segment_index=len(segments),
                        start_time=start_time,
                        end_time=end_time,
                        text=text,
                        confidence=_compute_confidence(avg_logprob, no_speech_prob),
                        avg_logprob=round(float(avg_logprob), 4) if avg_logprob is not None else None,
                        no_speech_prob=(
                            round(float(no_speech_prob), 4) if no_speech_prob is not None else None
                        ),
                    )
                )
        except TranscriptionError:
            raise
        except Exception as exc:
            raise TranscriptionError(f"Faster-Whisper transcription failed: {exc}") from exc

        detected_lang = str(getattr(info, "language", normalized_lang or "en"))
        lang_prob = round(float(getattr(info, "language_probability", 0.0)), 4)
        duration = round(float(getattr(info, "duration", 0.0)), 3)

        logger.info(
            "Transcription completed: language=%s (prob=%.2f), segments=%d",
            detected_lang,
            lang_prob,
            len(segments),
        )
        return TranscriptionOutput(
            detected_language=detected_lang,
            language_probability=lang_prob,
            duration=duration,
            segments=segments,
        )
