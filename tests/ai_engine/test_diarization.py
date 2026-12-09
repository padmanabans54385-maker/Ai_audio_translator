"""Phase 5 unit tests for PyannoteDiarizer and speaker reference sample extraction."""

from pathlib import Path
import tempfile
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from ai_engine.diarization.pyannote_diarizer import (
    DiarizationError,
    PyannoteDiarizer,
    assign_speaker_for_span,
)
from ai_engine.diarization.sample_extractor import extract_speaker_reference_audio


def test_diarizer_requires_hf_token_when_no_factory() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        wav = Path(tmpdir) / "asr.wav"
        wav.write_bytes(b"RIFF")
        diarizer = PyannoteDiarizer(hf_token="")
        with pytest.raises(DiarizationError, match="HF_TOKEN"):
            diarizer.diarize(wav)


def test_diarizer_normalizes_speakers_detects_overlaps_and_assigns_spans() -> None:
    class FakeAnnotation:
        def itertracks(self, yield_label: bool = False):
            assert yield_label is True
            yield SimpleNamespace(start=0.0, end=2.0), "t1", "SPEAKER_00"
            yield SimpleNamespace(start=1.5, end=3.5), "t2", "SPEAKER_01"
            yield SimpleNamespace(start=3.6, end=5.0), "t3", "SPEAKER_00"

    # Simulate pyannote v4 DiarizeOutput wrapper
    class FakePipeline:
        def __call__(self, _audio_path: str):
            return SimpleNamespace(speaker_diarization=FakeAnnotation())

    with tempfile.TemporaryDirectory() as tmpdir:
        wav = Path(tmpdir) / "asr.wav"
        wav.write_bytes(b"RIFF")

        diarizer = PyannoteDiarizer(
            hf_token="hf_test",
            pipeline_factory=lambda *_a, **_kw: FakePipeline(),
        )
        result = diarizer.diarize(wav)

        assert result.speaker_labels == ["Speaker 1", "Speaker 2"]
        assert len(result.turns) == 3
        assert len(result.overlaps) == 1
        assert result.overlaps[0].start_time == 1.5
        assert result.overlaps[0].end_time == 2.0

        assert assign_speaker_for_span(0.1, 1.4, result.turns) == "Speaker 1"
        assert assign_speaker_for_span(2.1, 3.4, result.turns) == "Speaker 2"
        # Nearest fallback in silence gap
        assert assign_speaker_for_span(3.52, 3.58, result.turns) in {"Speaker 1", "Speaker 2"}

        assert diarizer._pipeline is not None
        diarizer.unload()
        assert diarizer._pipeline is None


def test_extract_speaker_reference_audio_writes_valid_wav() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        sr = 16000
        t = np.linspace(0, 4.0, sr * 4, endpoint=False, dtype=np.float32)
        wave = 0.25 * np.sin(2.0 * np.pi * 440.0 * t)
        src_wav = tmp / "orig.wav"
        sf.write(str(src_wav), wave, sr, subtype="PCM_16")

        out_wav = tmp / "speaker_1.wav"
        extracted = extract_speaker_reference_audio(
            src_wav,
            intervals=[(0.2, 1.2), (2.0, 3.0)],
            output_path=out_wav,
            max_duration_seconds=5.0,
        )
        assert extracted is not None
        assert out_wav.exists()
        info = sf.info(str(out_wav))
        assert info.samplerate == sr
        assert info.duration >= 1.9
