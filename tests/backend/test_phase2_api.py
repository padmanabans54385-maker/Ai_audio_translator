"""Phase 2 integration tests for auth, language registry, video upload, and dubbing jobs."""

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


@pytest.fixture()
def api_client(monkeypatch):
    """Provide a FastAPI TestClient backed by an isolated migrated SQLite DB and storage dir."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        db_path = tmp_path / "phase2_test.db"
        storage_dir = tmp_path / "storage"
        storage_dir.mkdir(parents=True, exist_ok=True)

        db_url = f"sqlite:///{db_path}"
        monkeypatch.setenv("DATABASE_URL", db_url)
        monkeypatch.setenv("STORAGE_ROOT", str(storage_dir))
        monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-phase2-jwt-signing-123456")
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
        try:
            with TestClient(app) as client:
                yield client, storage_dir
        finally:
            app.dependency_overrides.clear()
            engine.dispose()
            get_settings.cache_clear()


def _create_sample_mp4(target: Path) -> bytes:
    """Generate a tiny real 1-second MP4 video file using ffmpeg for upload tests."""
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=160x120:d=1",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=16000:cl=mono",
            "-t",
            "1",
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


def _register_and_headers(client: TestClient, name: str, email: str) -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "strongpassword123"},
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_auth_register_login_me_and_delete_flow(api_client) -> None:
    client, _storage = api_client

    reg = client.post(
        "/api/auth/register",
        json={"name": "Alice Creator", "email": "alice@example.com", "password": "password123"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={"name": "Alice 2", "email": "alice@example.com", "password": "password123"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # Valid login + /me
    good_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "password123"},
    )
    assert good_login.status_code == 200

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Unauthenticated /me rejected
    assert client.get("/api/auth/me").status_code == 401

    # Update & delete user account
    patched = client.patch("/api/auth/me", headers=headers, json={"name": "Alice Updated"})
    assert patched.status_code == 200
    assert patched.json()["name"] == "Alice Updated"

    deleted = client.delete("/api/auth/me", headers=headers)
    assert deleted.status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_language_registry_and_pair_validation(api_client) -> None:
    client, _storage = api_client

    langs = client.get("/api/languages")
    assert langs.status_code == 200
    codes = {item["code"] for item in langs.json()["languages"]}
    assert {"en", "es", "fr", "de", "ja", "th"}.issubset(codes)

    pairs = client.get("/api/languages/supported-pairs")
    assert pairs.status_code == 200
    target_codes = {item["code"] for item in pairs.json()["target_languages"]}
    translation_only_codes = {
        item["code"] for item in pairs.json()["translation_only_languages"]
    }
    assert "es" in target_codes
    assert "th" in translation_only_codes
    assert "th" not in target_codes

    valid_pair = client.get(
        "/api/languages/validate-pair",
        params={"source_language": "auto", "target_language": "es"},
    )
    assert valid_pair.status_code == 200
    assert valid_pair.json()["is_supported"] is True

    unsupported_tts = client.get(
        "/api/languages/validate-pair",
        params={"source_language": "en", "target_language": "th"},
    )
    assert unsupported_tts.status_code == 200
    assert unsupported_tts.json()["is_supported"] is False
    assert "Chatterbox" in unsupported_tts.json()["reason"]


def test_video_upload_validation_ownership_and_dubbing_lifecycle(api_client) -> None:
    client, storage_dir = api_client
    headers_a = _register_and_headers(client, "User A", "usera@example.com")
    headers_b = _register_and_headers(client, "User B", "userb@example.com")

    # Reject unsupported file extension
    bad_ext = client.post(
        "/api/videos/upload",
        headers=headers_a,
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert bad_ext.status_code == 400

    # Reject corrupt/fake mp4 via ffprobe check
    fake_mp4 = client.post(
        "/api/videos/upload",
        headers=headers_a,
        files={"file": ("fake.mp4", b"not-a-real-mp4-container", "video/mp4")},
    )
    assert fake_mp4.status_code == 400

    # Upload real ffmpeg-generated MP4
    with tempfile.TemporaryDirectory() as media_tmp:
        mp4_bytes = _create_sample_mp4(Path(media_tmp) / "clip.mp4")

    upload_res = client.post(
        "/api/videos/upload",
        headers=headers_a,
        files={"file": ("demo.mp4", mp4_bytes, "video/mp4")},
    )
    assert upload_res.status_code == 201, upload_res.text
    video_data = upload_res.json()
    video_id = video_data["id"]
    assert video_data["duration"] > 0.5
    assert video_data["file_size"] == len(mp4_bytes)

    # Ownership check: User B cannot access or delete User A's video
    assert client.get(f"/api/videos/{video_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/videos/{video_id}", headers=headers_b).status_code == 404

    # Reject dubbing job with unsupported TTS target language
    bad_job = client.post(
        "/api/dubbing/start",
        headers=headers_a,
        json={"video_id": video_id, "source_language": "auto", "target_language": "vi"},
    )
    assert bad_job.status_code == 400

    # Start valid dubbing job
    good_job = client.post(
        "/api/dubbing/start",
        headers=headers_a,
        json={"video_id": video_id, "source_language": "auto", "target_language": "fr"},
    )
    assert good_job.status_code == 201
    job_id = good_job.json()["id"]
    assert good_job.json()["status"] == "queued"

    # Dashboard reflects uploaded video and queued job
    summary = client.get("/api/dashboard/summary", headers=headers_a)
    assert summary.status_code == 200
    assert summary.json()["total_videos_processed"] == 1
    assert summary.json()["processing_jobs"] == 1
    assert summary.json()["storage_used_bytes"] == len(mp4_bytes)

    # Cancel and retry dubbing job
    cancelled = client.post(f"/api/dubbing/{job_id}/cancel", headers=headers_a)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    retried = client.post(f"/api/dubbing/{job_id}/retry", headers=headers_a)
    assert retried.status_code == 200
    assert retried.json()["status"] == "queued"

    # Delete video and verify storage reclamation & file removal
    deleted = client.delete(f"/api/videos/{video_id}", headers=headers_a)
    assert deleted.status_code == 200
    me_after = client.get("/api/auth/me", headers=headers_a).json()
    assert me_after["storage_used_bytes"] == 0
    uploaded_files = list((storage_dir / "uploads").rglob("*.mp4"))
    assert len(uploaded_files) == 0
