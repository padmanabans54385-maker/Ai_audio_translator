"""Phase 3 integration tests for Celery audio extraction and extracted audio API routes."""

from pathlib import Path
import subprocess
import tempfile

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.config import get_settings
from backend.app.database import get_db
from backend.app.main import app
from workers.celery_app import celery_app


@pytest.fixture()
def phase3_client(monkeypatch):
    """Provide TestClient with eager Celery execution and isolated SQLite/storage."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        db_path = tmp_path / "phase3_test.db"
        storage_dir = tmp_path / "storage"
        storage_dir.mkdir(parents=True, exist_ok=True)

        db_url = f"sqlite:///{db_path}"
        monkeypatch.setenv("DATABASE_URL", db_url)
        monkeypatch.setenv("STORAGE_ROOT", str(storage_dir))
        monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-phase3-pipeline-123456")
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


def _make_mp4_bytes(with_audio: bool = True) -> bytes:
    with tempfile.TemporaryDirectory() as tmpdir:
        target = Path(tmpdir) / "sample.mp4"
        cmd = [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=160x120:d=2",
        ]
        if with_audio:
            cmd.extend(["-f", "lavfi", "-i", "sine=frequency=520:sample_rate=44100:duration=2"])
        cmd.extend(["-t", "2", "-c:v", "libx264"])
        if with_audio:
            cmd.extend(["-c:a", "aac"])
        else:
            cmd.append("-an")
        cmd.append(str(target))
        subprocess.run(cmd, check=True, capture_output=True)
        return target.read_bytes()


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={"name": "Creator", "email": email, "password": "strongpassword123"},
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_dubbing_start_runs_background_extraction_and_streams_wav(phase3_client) -> None:
    client, storage_dir = phase3_client
    headers_owner = _auth_headers(client, "owner3@example.com")
    headers_other = _auth_headers(client, "other3@example.com")

    mp4_bytes = _make_mp4_bytes(with_audio=True)
    upload = client.post(
        "/api/videos/upload",
        headers=headers_owner,
        files={"file": ("talk.mp4", mp4_bytes, "video/mp4")},
    )
    assert upload.status_code == 201
    video_id = upload.json()["id"]

    started = client.post(
        "/api/dubbing/start",
        headers=headers_owner,
        json={"video_id": video_id, "source_language": "auto", "target_language": "es"},
    )
    assert started.status_code == 201, started.text
    job = started.json()
    job_id = job["id"]
    assert job["status"] == "audio_ready"
    assert job["current_step"] == "audio_extracted"
    assert job["progress"] == 25

    # Extracted audio metadata endpoint
    info_res = client.get(f"/api/dubbing/{job_id}/extracted-audio", headers=headers_owner)
    assert info_res.status_code == 200
    info = info_res.json()
    assert info["available"] is True
    assert info["asr_sample_rate"] == 16000
    assert info["asr_channels"] == 1
    assert info["is_silent"] is False

    # Stream ASR WAV endpoint returns valid RIFF/WAV bytes
    stream_res = client.get(
        f"/api/dubbing/{job_id}/extracted-audio/stream",
        params={"variant": "asr"},
        headers=headers_owner,
    )
    assert stream_res.status_code == 200
    assert stream_res.content[:4] == b"RIFF"

    # Ownership enforcement
    assert (
        client.get(f"/api/dubbing/{job_id}/extracted-audio", headers=headers_other).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/dubbing/{job_id}/extracted-audio/stream", headers=headers_other
        ).status_code
        == 404
    )

    # Temp dir cleaned up
    assert not (storage_dir / "temporary" / f"job_{job_id}").exists()


def test_extraction_fails_cleanly_on_video_without_audio_stream(phase3_client) -> None:
    client, _storage_dir = phase3_client
    headers = _auth_headers(client, "mute@example.com")

    mute_bytes = _make_mp4_bytes(with_audio=False)
    upload = client.post(
        "/api/videos/upload",
        headers=headers,
        files={"file": ("silent_video.mp4", mute_bytes, "video/mp4")},
    )
    assert upload.status_code == 201
    video_id = upload.json()["id"]

    started = client.post(
        "/api/dubbing/start",
        headers=headers,
        json={"video_id": video_id, "source_language": "auto", "target_language": "fr"},
    )
    assert started.status_code == 201
    job = started.json()
    assert job["status"] == "failed"
    assert job["current_step"] == "extraction_failed"
    assert "audio stream" in (job["error_message"] or "").lower()
