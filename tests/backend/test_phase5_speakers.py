"""Phase 5 integration tests for speaker diarization, management, merge/split, and consent."""

from pathlib import Path
import subprocess
import tempfile

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import numpy as np
import pytest
import soundfile as sf
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from ai_engine.diarization.pyannote_diarizer import (
    DiarizationResult,
    OverlapInterval,
    SpeakerTurn,
)
from ai_engine.transcription.whisper_transcriber import (
    TranscriptSegmentResult,
    TranscriptionOutput,
)
from backend.app.config import get_settings
from backend.app.database import get_db
from backend.app.main import app
from workers.celery_app import celery_app
import workers.tasks as worker_tasks


@pytest.fixture()
def phase5_client(monkeypatch):
    """Provide TestClient with eager Celery execution and isolated SQLite/storage."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        db_path = tmp_path / "phase5_test.db"
        storage_dir = tmp_path / "storage"
        storage_dir.mkdir(parents=True, exist_ok=True)

        db_url = f"sqlite:///{db_path}"
        monkeypatch.setenv("DATABASE_URL", db_url)
        monkeypatch.setenv("STORAGE_ROOT", str(storage_dir))
        monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-phase5-diarization-1234")
        get_settings.cache_clear()

        alembic_cfg = Config("alembic.ini")
        alembic_cfg.set_main_option("sqlalchemy.url", db_url)
        command.upgrade(alembic_cfg, "head")

        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        SessionTesting = sessionmaker(autocommit=False, autoflush=False, bind=engine)

        def override_get_db():
            db = SessionTesting()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        prev_eager = celery_app.conf.task_always_eager
        celery_app.conf.task_always_eager = True

        try:
            with TestClient(app) as client:
                yield client, storage_dir
        finally:
            celery_app.conf.task_always_eager = prev_eager
            app.dependency_overrides.clear()
            engine.dispose()
            get_settings.cache_clear()


def _make_sample_mp4_bytes() -> bytes:
    with tempfile.TemporaryDirectory() as tmpdir:
        target = Path(tmpdir) / "dialogue.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=160x120:d=3",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:sample_rate=44100:duration=3",
                "-t",
                "3",
                "-c:v",
                "libx264",
                "-c:a",
                "aac",
                str(target),
            ],
            check=True,
            capture_output=True,
        )
        return target.read_bytes()


def _make_wav_bytes() -> bytes:
    with tempfile.TemporaryDirectory() as tmpdir:
        wav_path = Path(tmpdir) / "custom_ref.wav"
        sr = 16000
        t = np.linspace(0, 1.0, sr, endpoint=False, dtype=np.float32)
        sf.write(str(wav_path), 0.2 * np.sin(2 * np.pi * 330 * t), sr, subtype="PCM_16")
        return wav_path.read_bytes()


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={"name": "Producer", "email": email, "password": "strongpassword123"},
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_diarization_speaker_editing_merge_split_and_consent(phase5_client, monkeypatch) -> None:
    client, _storage_dir = phase5_client
    headers_owner = _auth_headers(client, "owner5@example.com")
    headers_other = _auth_headers(client, "other5@example.com")

    class StubTranscriber:
        def __init__(self, **_kwargs) -> None:
            pass

        def transcribe(self, audio_path: Path, language=None, vad_filter=True):
            assert audio_path.exists()
            return TranscriptionOutput(
                detected_language="en",
                language_probability=0.98,
                duration=3.0,
                segments=[
                    TranscriptSegmentResult(0, 0.0, 1.4, "Hello from speaker one.", 0.92, -0.08, 0.01),
                    TranscriptSegmentResult(1, 1.5, 2.9, "And hello from speaker two.", 0.90, -0.10, 0.01),
                ],
            )

        def unload(self) -> None:
            pass

    class StubDiarizer:
        def __init__(self, **_kwargs) -> None:
            pass

        def diarize(self, _audio_path: Path) -> DiarizationResult:
            return DiarizationResult(
                turns=[
                    SpeakerTurn(0.0, 1.45, "Speaker 1", "SPEAKER_00"),
                    SpeakerTurn(1.46, 2.95, "Speaker 2", "SPEAKER_01"),
                ],
                speaker_labels=["Speaker 1", "Speaker 2"],
                overlaps=[],
            )

        def unload(self) -> None:
            pass

    monkeypatch.setattr(worker_tasks, "FasterWhisperTranscriber", StubTranscriber)
    monkeypatch.setattr(worker_tasks, "PyannoteDiarizer", StubDiarizer)

    upload = client.post(
        "/api/videos/upload",
        headers=headers_owner,
        files={"file": ("panel.mp4", _make_sample_mp4_bytes(), "video/mp4")},
    )
    video_id = upload.json()["id"]
    job_id = client.post(
        "/api/dubbing/start",
        headers=headers_owner,
        json={"video_id": video_id, "source_language": "auto", "target_language": "es"},
    ).json()["id"]

    transcribe_res = client.post(f"/api/dubbing/{job_id}/transcribe", headers=headers_owner)
    assert transcribe_res.status_code == 200
    assert transcribe_res.json()["status"] == "transcribed"
    diarized = client.post(f"/api/dubbing/{job_id}/diarize", headers=headers_owner)
    assert diarized.status_code == 200, diarized.text
    assert diarized.json()["status"] == "diarized"
    assert diarized.json()["progress"] == 55

    speakers_res = client.get(f"/api/dubbing/{job_id}/speakers", headers=headers_owner)
    assert speakers_res.status_code == 200
    speakers = speakers_res.json()["speakers"]
    assert len(speakers) == 2
    sp1, sp2 = speakers[0], speakers[1]
    assert sp1["has_reference_audio"] is True
    assert sp2["has_reference_audio"] is True
    assert sp1["segment_count"] == 1
    assert sp2["segment_count"] == 1

    # Stream extracted speaker sample WAV
    sample_res = client.get(f"/api/speakers/{sp1['id']}/sample", headers=headers_owner)
    assert sample_res.status_code == 200
    assert sample_res.content[:4] == b"RIFF"

    # Ownership enforcement
    assert client.get(f"/api/dubbing/{job_id}/speakers", headers=headers_other).status_code == 404
    assert client.get(f"/api/speakers/{sp1['id']}/sample", headers=headers_other).status_code == 404

    # Authorization requires explicit declaration
    bad_auth = client.patch(
        f"/api/speakers/{sp1['id']}",
        headers=headers_owner,
        json={"consent_status": "authorized"},
    )
    assert bad_auth.status_code == 400

    # Rename + authorize Speaker 1
    good_auth = client.patch(
        f"/api/speakers/{sp1['id']}",
        headers=headers_owner,
        json={
            "speaker_name": "Host",
            "consent_status": "authorized",
            "consent_declaration": "Signed consent on file.",
        },
    )
    assert good_auth.status_code == 200
    assert good_auth.json()["speaker_name"] == "Host"
    assert good_auth.json()["consent_status"] == "authorized"

    # Reference upload requires consent_confirmed=true
    ref_blocked = client.post(
        f"/api/speakers/{sp2['id']}/reference-audio",
        headers=headers_owner,
        data={"consent_confirmed": "false", "consent_declaration": ""},
        files={"file": ("ref.wav", _make_wav_bytes(), "audio/wav")},
    )
    assert ref_blocked.status_code == 400

    ref_ok = client.post(
        f"/api/speakers/{sp2['id']}/reference-audio",
        headers=headers_owner,
        data={"consent_confirmed": "true", "consent_declaration": "Speaker 2 consented."},
        files={"file": ("ref.wav", _make_wav_bytes(), "audio/wav")},
    )
    assert ref_ok.status_code == 200
    assert ref_ok.json()["consent_status"] == "authorized"

    # Delete sample for privacy
    del_sample = client.delete(
        f"/api/speakers/{sp2['id']}/reference-audio", headers=headers_owner
    )
    assert del_sample.status_code == 200
    assert del_sample.json()["has_reference_audio"] is False

    # Merge sp2 into sp1 -> 1 speaker with 2 segments
    merged = client.post(
        f"/api/dubbing/{job_id}/speakers/merge",
        headers=headers_owner,
        json={"source_speaker_id": sp2["id"], "target_speaker_id": sp1["id"]},
    )
    assert merged.status_code == 200
    assert merged.json()["total"] == 1
    assert merged.json()["speakers"][0]["segment_count"] == 2

    # Split 2nd segment back out into a new speaker
    segments = client.get(f"/api/dubbing/{job_id}/transcript", headers=headers_owner).json()["segments"]
    split_res = client.post(
        f"/api/dubbing/{job_id}/speakers/split",
        headers=headers_owner,
        json={
            "source_speaker_id": sp1["id"],
            "segment_ids": [segments[1]["id"]],
            "new_speaker_name": "Guest",
        },
    )
    assert split_res.status_code == 200
    assert split_res.json()["total"] == 2
    assert any(s["speaker_name"] == "Guest" for s in split_res.json()["speakers"])
