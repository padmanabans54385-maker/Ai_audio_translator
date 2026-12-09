"""Background Celery tasks for DubStudio AI."""

from datetime import datetime, timezone
import logging
from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from ai_engine.extraction.audio_extractor import (
    AudioExtractionError,
    cleanup_temp_dir,
    extract_audio_tracks,
)
from backend.app.config import get_settings
from backend.app.database import build_engine
from backend.app.models.dubbing import DubbingJob
from backend.app.models.video import Video
from workers.celery_app import celery_app

logger = logging.getLogger("dubstudio.workers")


def run_extract_audio_for_job(job_id: int, db: Session) -> dict[str, object]:
    """Execute FFmpeg audio extraction and ASR WAV conversion for a DubbingJob."""
    settings = get_settings()
    job = db.get(DubbingJob, job_id)
    if job is None:
        logger.warning("extract_audio_task: DubbingJob id=%s not found", job_id)
        return {"status": "not_found", "job_id": job_id}

    if job.status == "cancelled":
        logger.info("extract_audio_task: DubbingJob id=%s was cancelled before start", job_id)
        return {"status": "cancelled", "job_id": job_id}

    video = db.get(Video, job.video_id)
    if video is None:
        job.status = "failed"
        job.current_step = "extraction_failed"
        job.error_message = "Associated source video record is missing."
        db.add(job)
        db.commit()
        return {"status": "failed", "job_id": job_id, "error": job.error_message}

    job.status = "processing"
    job.current_step = "extracting_audio"
    job.progress = 10
    job.error_message = None
    db.add(job)
    db.commit()

    output_dir = settings.storage_path / "extracted_audio" / f"job_{job.id}"
    temp_dir = settings.storage_path / "temporary" / f"job_{job.id}"

    try:
        result = extract_audio_tracks(
            video_path=Path(video.original_file),
            output_dir=output_dir,
            temp_dir=temp_dir,
            max_duration_seconds=settings.max_video_duration_seconds,
        )
    except AudioExtractionError as exc:
        logger.error("Audio extraction failed for job id=%s: %s", job_id, exc)
        job.status = "failed"
        job.current_step = "extraction_failed"
        job.error_message = str(exc)[:500]
        db.add(job)
        db.commit()
        cleanup_temp_dir(temp_dir)
        return {"status": "failed", "job_id": job_id, "error": job.error_message}
    except Exception as exc:
        logger.exception("Unexpected error during audio extraction for job id=%s", job_id)
        job.status = "failed"
        job.current_step = "extraction_failed"
        job.error_message = f"Unexpected audio extraction error: {type(exc).__name__}"
        db.add(job)
        db.commit()
        cleanup_temp_dir(temp_dir)
        return {"status": "failed", "job_id": job_id, "error": job.error_message}
    finally:
        cleanup_temp_dir(temp_dir)

    db.refresh(job)
    if job.status == "cancelled":
        return {"status": "cancelled", "job_id": job_id}

    job.status = "audio_ready"
    job.current_step = "audio_extracted"
    job.progress = 25
    job.error_message = None
    db.add(job)
    db.commit()

    return {
        "status": "audio_ready",
        "job_id": job_id,
        "duration": result.duration,
        "asr_sample_rate": result.asr_sample_rate,
        "original_sample_rate": result.original_sample_rate,
    }


@celery_app.task(name="workers.tasks.ping")
def ping() -> dict[str, str]:
    """Verify worker execution path without running AI inference."""
    timestamp = datetime.now(timezone.utc).isoformat()
    logger.info("Worker ping executed at %s", timestamp)
    return {"status": "pong", "timestamp": timestamp}


@celery_app.task(name="workers.tasks.extract_audio_task")
def extract_audio_task(job_id: int) -> dict[str, object]:
    """Celery task entrypoint for Phase 3 FFmpeg audio extraction."""
    settings = get_settings()
    engine = build_engine(settings.database_url)
    SessionTesting = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionTesting()
    try:
        return run_extract_audio_for_job(job_id, db)
    finally:
        db.close()
        engine.dispose()
