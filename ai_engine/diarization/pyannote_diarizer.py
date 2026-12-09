"""pyannote.audio Community-1 speaker diarization with lazy loading and overlap detection."""

from dataclasses import dataclass
import gc
import logging
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

logger = logging.getLogger("dubstudio.ai.diarization")


class DiarizationError(RuntimeError):
    """Raised when speaker diarization cannot run or fails."""


@dataclass(frozen=True)
class SpeakerTurn:
    """Single continuous speaker turn detected by diarization."""

    start_time: float
    end_time: float
    speaker_label: str
    raw_speaker_id: str


@dataclass(frozen=True)
class OverlapInterval:
    """Time span where two or more speakers talk simultaneously."""

    start_time: float
    end_time: float
    speaker_labels: List[str]


@dataclass(frozen=True)
class DiarizationResult:
    """Normalized diarization turns, ordered speaker labels, and detected overlaps."""

    turns: List[SpeakerTurn]
    speaker_labels: List[str]
    overlaps: List[OverlapInterval]


def detect_overlaps(turns: List[SpeakerTurn]) -> List[OverlapInterval]:
    """Identify overlapping speaker intervals from sorted diarization turns."""
    sorted_turns = sorted(turns, key=lambda t: (t.start_time, t.end_time))
    overlaps: List[OverlapInterval] = []
    for i, curr in enumerate(sorted_turns):
        for nxt in sorted_turns[i + 1 :]:
            if nxt.start_time >= curr.end_time:
                break
            if nxt.speaker_label == curr.speaker_label:
                continue
            ov_start = round(max(curr.start_time, nxt.start_time), 3)
            ov_end = round(min(curr.end_time, nxt.end_time), 3)
            if ov_end > ov_start:
                overlaps.append(
                    OverlapInterval(
                        start_time=ov_start,
                        end_time=ov_end,
                        speaker_labels=sorted({curr.speaker_label, nxt.speaker_label}),
                    )
                )
    return overlaps


def assign_speaker_for_span(
    start_time: float,
    end_time: float,
    turns: List[SpeakerTurn],
    fallback_label: str = "Speaker 1",
) -> str:
    """Assign the speaker label with maximum temporal overlap (or nearest turn) for a span."""
    if not turns:
        return fallback_label

    overlap_by_speaker: Dict[str, float] = {}
    for turn in turns:
        ov = min(end_time, turn.end_time) - max(start_time, turn.start_time)
        if ov > 0:
            overlap_by_speaker[turn.speaker_label] = (
                overlap_by_speaker.get(turn.speaker_label, 0.0) + ov
            )

    if overlap_by_speaker:
        return max(overlap_by_speaker.items(), key=lambda item: item[1])[0]

    # Fallback: nearest turn midpoint
    seg_mid = (start_time + end_time) / 2.0
    nearest = min(
        turns,
        key=lambda t: min(abs(seg_mid - t.start_time), abs(seg_mid - t.end_time)),
    )
    return nearest.speaker_label


def _extract_tracks(raw_output: Any) -> Iterable[Tuple[Any, Any, str]]:
    """Support both pyannote v3 Annotation and pyannote v4 DiarizeOutput objects."""
    annotation = getattr(raw_output, "speaker_diarization", raw_output)
    itertracks = getattr(annotation, "itertracks", None)
    if callable(itertracks):
        return itertracks(yield_label=True)
    raise DiarizationError("Unexpected diarization output format from pyannote pipeline.")


class PyannoteDiarizer:
    """Wrapper around pyannote/speaker-diarization-community-1 with lazy loading."""

    def __init__(
        self,
        model_id: str = "pyannote/speaker-diarization-community-1",
        hf_token: str = "",
        device: str = "cpu",
        pipeline_factory: Optional[Callable[..., Any]] = None,
    ) -> None:
        self.model_id = model_id
        self.hf_token = hf_token.strip()
        self.device = device
        self._pipeline_factory = pipeline_factory
        self._pipeline: Any = None

    def _load_pipeline(self) -> Any:
        if self._pipeline is not None:
            return self._pipeline

        if self._pipeline_factory is not None:
            self._pipeline = self._pipeline_factory(self.model_id, token=self.hf_token)
            return self._pipeline

        if not self.hf_token:
            raise DiarizationError(
                "Hugging Face access token (HF_TOKEN) is required for "
                f"'{self.model_id}' (CC-BY-4.0 gated repository). "
                "Accept the model terms on Hugging Face and configure HF_TOKEN."
            )

        try:
            from pyannote.audio import Pipeline
            import torch
        except ImportError as exc:
            raise DiarizationError(
                "pyannote.audio is not installed in this environment. "
                "Install ai_engine/diarization/requirements.txt in the diarization worker."
            ) from exc

        try:
            try:
                pipeline = Pipeline.from_pretrained(self.model_id, token=self.hf_token)
            except TypeError:
                pipeline = Pipeline.from_pretrained(
                    self.model_id, use_auth_token=self.hf_token
                )
            if self.device == "cuda" and torch.cuda.is_available():
                pipeline.to(torch.device("cuda"))
            self._pipeline = pipeline
        except Exception as exc:
            raise DiarizationError(
                f"Failed to load pyannote pipeline '{self.model_id}': {exc}"
            ) from exc

        return self._pipeline

    def unload(self) -> None:
        """Release diarization pipeline from memory."""
        if self._pipeline is not None:
            self._pipeline = None
            gc.collect()
            logger.info("Unloaded pyannote diarization pipeline from memory")

    def diarize(self, audio_path: Path) -> DiarizationResult:
        """Run speaker diarization on a 16 kHz mono WAV file."""
        if not audio_path.exists():
            raise DiarizationError(f"Audio file for diarization does not exist: {audio_path}")

        pipeline = self._load_pipeline()
        try:
            raw_output = pipeline(str(audio_path))
            raw_to_label: Dict[str, str] = {}
            turns: List[SpeakerTurn] = []

            for segment, _track, raw_speaker in _extract_tracks(raw_output):
                start_t = round(float(segment.start), 3)
                end_t = round(float(segment.end), 3)
                if end_t <= start_t:
                    continue
                raw_id = str(raw_speaker)
                if raw_id not in raw_to_label:
                    raw_to_label[raw_id] = f"Speaker {len(raw_to_label) + 1}"
                turns.append(
                    SpeakerTurn(
                        start_time=start_t,
                        end_time=end_t,
                        speaker_label=raw_to_label[raw_id],
                        raw_speaker_id=raw_id,
                    )
                )
        except DiarizationError:
            raise
        except Exception as exc:
            raise DiarizationError(f"Speaker diarization failed: {exc}") from exc

        overlaps = detect_overlaps(turns)
        speaker_labels = list(raw_to_label.values())
        logger.info(
            "Diarization complete: %d speakers, %d turns, %d overlaps",
            len(speaker_labels),
            len(turns),
            len(overlaps),
        )
        return DiarizationResult(
            turns=turns,
            speaker_labels=speaker_labels,
            overlaps=overlaps,
        )
