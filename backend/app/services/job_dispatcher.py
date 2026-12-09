"""Dispatch and revoke Celery background tasks cleanly with offline-broker resilience."""

import logging
from typing import Any, Optional

from kombu import Connection
from kombu.exceptions import KombuError
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models.dubbing import DubbingJob
from workers.celery_app import celery_app
from workers.tasks import (
    diarize_speakers_task,
    extract_audio_task,
    transcribe_audio_task,
)

logger = logging.getLogger("dubstudio.dispatcher")


def _dispatch_job_task(
    job: DubbingJob,
    task: Any,
    queued_step: str,
    db: Session,
) -> bool:
    """Dispatch a Celery task for a DubbingJob, falling back cleanly if RabbitMQ is offline."""
    if celery_app.conf.task_always_eager:
        async_result = task.apply_async(args=[job.id])
        db.expire_all()
        refreshed = db.get(DubbingJob, job.id)
        if refreshed is not None:
            refreshed.celery_task_id = async_result.id
            db.add(refreshed)
            db.commit()
        return True

    settings = get_settings()
    try:
        with Connection(settings.celery_broker_url, connect_timeout=1.0) as conn:
            conn.ensure_connection(max_retries=1)
        async_result = task.apply_async(args=[job.id])
        job.celery_task_id = async_result.id
        job.current_step = queued_step
        db.add(job)
        db.commit()
        db.refresh(job)
        return True
    except (KombuError, OSError) as exc:
        logger.warning(
            "RabbitMQ broker unreachable when dispatching %s for job id=%s (%s).",
            task.name,
            job.id,
            exc,
        )
        job.current_step = "queued_broker_offline"
        db.add(job)
        db.commit()
        db.refresh(job)
        return False


def dispatch_audio_extraction(job: DubbingJob, db: Session) -> bool:
    """Queue Phase 3 audio extraction on Celery/RabbitMQ."""
    return _dispatch_job_task(job, extract_audio_task, "queued_for_extraction", db)


def dispatch_transcription(job: DubbingJob, db: Session) -> bool:
    """Queue Phase 4 Faster-Whisper transcription on Celery/RabbitMQ."""
    return _dispatch_job_task(job, transcribe_audio_task, "queued_for_transcription", db)


def dispatch_diarization(job: DubbingJob, db: Session) -> bool:
    """Queue Phase 5 pyannote.audio speaker diarization on Celery/RabbitMQ."""
    return _dispatch_job_task(job, diarize_speakers_task, "queued_for_diarization", db)


def revoke_celery_task(task_id: Optional[str]) -> None:
    """Attempt best-effort revocation of an active Celery task."""
    if not task_id:
        return
    try:
        celery_app.control.revoke(task_id, terminate=False)
    except Exception as exc:
        logger.debug("Could not revoke Celery task %s: %s", task_id, exc)
