"""Phase 4 unit tests for FasterWhisperTranscriber."""

from pathlib import Path
import tempfile
from types import SimpleNamespace

import pytest

from ai_engine.transcription.whisper_transcriber import (
    FasterWhisperTranscriber,
    TranscriptionError,
)


def test_faster_whisper_importable() -> None:
    from faster_whisper import WhisperModel

    assert WhisperModel is not None


def test_transcriber_auto_detects_language_computes_confidence_and_unloads() -> None:
    captured_calls: list[dict] = []

    class FakeWhisperModel:
        def transcribe(self, audio_path: str, **kwargs):
            captured_calls.append({"audio_path": audio_path, **kwargs})
            segments = [
                SimpleNamespace(
                    start=0.0,
                    end=2.45,
                    text=" Hello everyone, welcome to DubStudio AI. ",
                    avg_logprob=-0.12,
                    no_speech_prob=0.02,
                ),
                SimpleNamespace(
                    start=2.5,
                    end=4.1,
                    text="   ",
                    avg_logprob=-0.5,
                    no_speech_prob=0.9,
                ),
                SimpleNamespace(
                    start=4.2,
                    end=6.8,
                    text="Today we test multilingual transcription.",
                    avg_logprob=-0.25,
                    no_speech_prob=0.05,
                ),
            ]
            info = SimpleNamespace(language="en", language_probability=0.985, duration=7.0)
            return iter(segments), info

    with tempfile.TemporaryDirectory() as tmpdir:
        wav_path = Path(tmpdir) / "asr_16k_mono.wav"
        wav_path.write_bytes(b"RIFFdummy")

        transcriber = FasterWhisperTranscriber(
            model_size="small",
            device="cpu",
            compute_type="int8",
            model_factory=lambda *_args, **_kwargs: FakeWhisperModel(),
        )
        output = transcriber.transcribe(wav_path, language="auto")

        assert captured_calls[0]["language"] is None
        assert output.detected_language == "en"
        assert output.language_probability == 0.985
        assert len(output.segments) == 2
        assert output.segments[0].text == "Hello everyone, welcome to DubStudio AI."
        assert output.segments[0].confidence == pytest.approx(0.8869, rel=1e-3)
        assert output.segments[1].segment_index == 1

        assert transcriber._model is not None
        transcriber.unload()
        assert transcriber._model is None


def test_transcriber_raises_when_audio_file_missing() -> None:
    transcriber = FasterWhisperTranscriber(model_factory=lambda *_a, **_kw: None)
    with pytest.raises(TranscriptionError, match="does not exist"):
        transcriber.transcribe(Path("/tmp/nonexistent_asr_file.wav"))
