"""Phase 4 integration tests for transcription task, transcript retrieval, and editing."""

from pathlib import Path
import subprocess
import tempfile

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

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
def phase4_client(monkeypatch):
    """Provide TestClient with eager Celery execution and isolated SQLite/storage."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        db_path = tmp_path / "phase4_test.db"
        storage_dir = tmp_path / "storage"
        storage_dir.mkdir(parents=True, exist_ok=True)

        db_url = f"sqlite:///{db_path}"
        monkeypatch.setenv("DATABASE_URL", db_url)
        monkeypatch.setenv("STORAGE_ROOT", str(storage_dir))
        monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-phase4-transcription-1234")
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
                yield client
        finally:
            celery_app.conf.task_always_eager = prev_eager
            app.dependency_overrides.clear()
            engine.dispose()
            get_settings.cache_clear()


def _make_sample_mp4_bytes() -> bytes:
    with tempfile.TemporaryDirectory() as tmpdir:
        target = Path(tmpdir) / "speech.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=160x120:d=2",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:sample_rate=44100:duration=2",
                "-t",
                "2",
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


def _register_headers(client: TestClient, email: str) -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={"name": "Speaker User", "email": email, "password": "strongpassword123"},
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_transcription_workflow_and_editable_segments(phase4_client, monkeypatch) -> None:
    client = phase4_client
    headers_owner = _register_headers(client, "owner4@example.com")
    headers_other = _register_headers(client, "other4@example.com")

    class StubTranscriber:
        def __init__(self, **_kwargs) -> None:
            self.unloaded = False

        def transcribe(self, audio_path: Path, language=None, vad_filter=True) -> TranscriptionOutput:
            assert audio_path.exists()
            return TranscriptionOutput(
                detected_language="en",
                language_probability=0.97,
                duration=2.0,
                segments=[
                    TranscriptSegmentResult(
                        segment_index=0,
                        start_time=0.1,
                        end_time=1.0,
                        text="First original line.",
                        confidence=0.91,
                        avg_logprob=-0.09,
                        no_speech_prob=0.01,
                    ),
                    TranscriptSegmentResult(
                        segment_index=1,
                        start_time=1.05,
                        end_time=1.95,
                        text="Second original line.",
                        confidence=0.87,
                        avg_logprob=-0.14,
                        no_speech_prob=0.02,
                    ),
                ],
            )

        def unload(self) -> None:
            self.unloaded = True

    monkeypatch.setattr(worker_tasks, "FasterWhisperTranscriber", StubTranscriber)

    upload = client.post(
        "/api/videos/upload",
        headers=headers_owner,
        files={"file": ("talk.mp4", _make_sample_mp4_bytes(), "video/mp4")},
    )
    assert upload.status_code == 201
    video_id = upload.json()["id"]

    job_res = client.post(
        "/api/dubbing/start",
        headers=headers_owner,
        json={"video_id": video_id, "source_language": "auto", "target_language": "es"},
    )
    assert job_res.status_code == 201
    job_id = job_res.json()["id"]
    assert job_res.json()["status"] == "audio_ready"

    transcribe_res = client.post(f"/api/dubbing/{job_id}/transcribe", headers=headers_owner)
    assert transcribe_res.status_code == 200, transcribe_res.text
    transcribed_job = transcribe_res.json()
    assert transcribed_job["status"] == "transcribed"
    assert transcribed_job["current_step"] == "transcription_complete"
    assert transcribed_job["progress"] == 45
    assert transcribed_job["source_language"] == "en"

    transcript_res = client.get(f"/api/dubbing/{job_id}/transcript", headers=headers_owner)
    assert transcript_res.status_code == 200
    transcript_data = transcript_res.json()
    assert transcript_data["total_segments"] == 2
    seg_0 = transcript_data["segments"][0]
    assert seg_0["original_text"] == "First original line."
    assert seg_0["is_edited"] is False

    # Edit segment text & timestamps
    patch_res = client.patch(
        f"/api/segments/{seg_0['id']}",
        headers=headers_owner,
        json={"original_text": "Edited first line.", "start_time": 0.15, "end_time": 1.02},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["original_text"] == "Edited first line."
    assert patch_res.json()["is_edited"] is True

    # Invalid timestamps rejected
    bad_time = client.patch(
        f"/api/segments/{seg_0['id']}",
        headers=headers_owner,
        json={"start_time": 2.0, "end_time": 1.0},
    )
    assert bad_time.status_code == 422

    # Ownership check: other user cannot view or edit transcript
    assert client.get(f"/api/dubbing/{job_id}/transcript", headers=headers_other).status_code == 404
    assert (
        client.patch(
            f"/api/segments/{seg_0['id']}",
            headers=headers_other,
            json={"original_text": "Hacked"},
        ).status_code
        == 404
    )


def test_transcription_fails_cleanly_when_no_speech_detected(phase4_client, monkeypatch) -> None:
    client = phase4_client
    headers = _register_headers(client, "nospeech@example.com")

    class EmptyTranscriber:
        def __init__(self, **_kwargs) -> None:
            pass

        def transcribe(self, audio_path: Path, language=None, vad_filter=True) -> TranscriptionOutput:
            return TranscriptionOutput(
                detected_language="en",
                language_probability=0.5,
                duration=2.0,
                segments=[],
            )

        def unload(self) -> None:
            pass

    monkeypatch.setattr(worker_tasks, "FasterWhisperTranscriber", EmptyTranscriber)

    upload = client.post(
        "/api/videos/upload",
        headers=headers,
        files={"file": ("music_only.mp4", _make_sample_mp4_bytes(), "video/mp4")},
    )
    video_id = upload.json()["id"]
    job_id = client.post(
        "/api/dubbing/start",
        headers=headers,
        json={"video_id": video_id, "source_language": "auto", "target_language": "fr"},
    ).json()["id"]

    res = client.post(f"/api/dubbing/{job_id}/transcribe", headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "failed"
    assert res.json()["current_step"] == "transcription_failed"
    assert "no speech" in (res.json()["error_message"] or "").lower()
