"""Phase 1 foundation tests for FastAPI, SQLAlchemy models, Alembic, and Celery."""

from pathlib import Path
import tempfile

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session, sessionmaker

from backend.app.config import Settings
from backend.app.database import Base
from backend.app.main import app
from backend.app.models import (
    DubbingJob,
    GeneratedAudio,
    Output,
    Speaker,
    SpeechSegment,
    Translation,
    User,
    Video,
)
from workers.celery_app import celery_app
from workers.tasks import ping


@pytest.fixture()
def temp_sqlite_db() -> tuple[str, Session]:
    """Create a fresh temporary SQLite database migrated via Alembic."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_dubstudio.db"
        db_url = f"sqlite:///{db_path}"

        alembic_cfg = Config("alembic.ini")
        alembic_cfg.set_main_option("sqlalchemy.url", db_url)
        command.upgrade(alembic_cfg, "head")

        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        SessionTesting = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        session = SessionTesting()
        try:
            yield db_url, session
        finally:
            session.close()
            engine.dispose()


def test_settings_defaults_and_cors_parsing() -> None:
    """Settings parse comma-separated CORS origins and default paths."""
    settings = Settings(
        _env_file=None,
        cors_origins="http://localhost:5173, https://app.dubstudio.local",
    )
    assert settings.app_name == "DubStudio AI"
    assert settings.cors_origin_list == [
        "http://localhost:5173",
        "https://app.dubstudio.local",
    ]


def test_health_endpoint() -> None:
    """FastAPI /api/health returns database status and application metadata."""
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["app_name"] == "DubStudio AI"
    assert payload["database_connected"] is True
    assert payload["status"] == "ok"


def test_alembic_migrations_create_all_required_tables(temp_sqlite_db) -> None:
    """Verify Alembic creates all 8 tables specified in the database design."""
    db_url, _session = temp_sqlite_db
    engine = create_engine(db_url)
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    engine.dispose()

    expected_tables = {
        "users",
        "videos",
        "dubbing_jobs",
        "speakers",
        "speech_segments",
        "translations",
        "generated_audio",
        "outputs",
        "alembic_version",
    }
    assert expected_tables.issubset(table_names)


def test_orm_relationships_across_all_models(temp_sqlite_db) -> None:
    """Verify CRUD and relational links across all 8 Phase 1 ORM models."""
    _db_url, db = temp_sqlite_db

    user = User(
        name="Test Creator",
        email="creator@example.com",
        password_hash="hashed-password-placeholder",
    )
    db.add(user)
    db.flush()

    video = Video(
        user_id=user.id,
        original_file="storage/uploads/sample.mp4",
        original_filename="sample.mp4",
        file_size=102400,
        duration=12.5,
        status="uploaded",
    )
    db.add(video)
    db.flush()

    job = DubbingJob(
        video_id=video.id,
        user_id=user.id,
        source_language="en",
        target_language="es",
        status="pending",
        progress=0,
    )
    db.add(job)
    db.flush()

    speaker = Speaker(
        job_id=job.id,
        speaker_label="Speaker 1",
        speaker_name="Host",
        consent_status="authorized",
    )
    db.add(speaker)
    db.flush()

    segment = SpeechSegment(
        speaker_id=speaker.id,
        job_id=job.id,
        segment_index=0,
        start_time=0.5,
        end_time=3.2,
        original_text="Welcome to DubStudio AI.",
    )
    db.add(segment)
    db.flush()

    translation = Translation(
        segment_id=segment.id,
        translated_text="Bienvenidos a DubStudio AI.",
        target_language="es",
        is_edited=False,
    )
    generated = GeneratedAudio(
        segment_id=segment.id,
        audio_file="storage/translated_audio/seg_0.wav",
        duration=2.6,
        generation_status="completed",
    )
    output = Output(
        job_id=job.id,
        output_file="storage/rendered_videos/final.mp4",
        subtitle_file="storage/rendered_videos/final.srt",
    )
    db.add_all([translation, generated, output])
    db.commit()

    refreshed_job = db.get(DubbingJob, job.id)
    assert refreshed_job is not None
    assert refreshed_job.video.original_filename == "sample.mp4"
    assert refreshed_job.user.email == "creator@example.com"
    assert len(refreshed_job.speakers) == 1
    assert refreshed_job.speakers[0].speech_segments[0].translation.translated_text.startswith(
        "Bienvenidos"
    )
    assert len(refreshed_job.outputs) == 1


def test_celery_app_configuration_and_eager_ping() -> None:
    """Verify Celery task routes and eager execution of the Phase 1 ping task."""
    assert celery_app.conf.task_default_queue == "default"
    assert "workers.tasks.ping" in celery_app.tasks

    previous_eager = celery_app.conf.task_always_eager
    celery_app.conf.task_always_eager = True
    try:
        result = ping.delay().get(timeout=5)
    finally:
        celery_app.conf.task_always_eager = previous_eager

    assert result["status"] == "pong"
    assert "timestamp" in result
