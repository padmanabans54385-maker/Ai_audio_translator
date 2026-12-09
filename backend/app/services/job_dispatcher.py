"""Dispatch and revoke Celery background tasks cleanly with offline-broker resilience."""

import logging
from typing import Optional

from kombu import Connection
from kombu.exceptions import KombuError
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models.dubbing import DubbingJob
from workers.celery_app import celery_app
from workers.tasks import extract_audio_task

logger = logging.getLogger("dubstudio.dispatcher")


def dispatch_audio_extraction(job: DubbingJob, db: Session) -> bool:
    """Queue Phase 3 audio extraction on Celery/RabbitMQ, or keep queued if broker is offline."""
    if celery_app.conf.task_always_eager:
        async_result = extract_audio_task.apply_async(args=[job.id])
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
        async_result = extract_audio_task.apply_async(args=[job.id])
        job.celery_task_id = async_result.id
        job.current_step = "queued_for_extraction"
        db.add(job)
        db.commit()
        db.refresh(job)
        return True
    except (KombuError, OSError) as exc:
        logger.warning(
            "RabbitMQ broker unreachable when dispatching job id=%s (%s); keeping job queued.",
            job.id,
            exc,
        )
        job.current_step = "queued_broker_offline"
        db.add(job)
        db.commit()
        db.refresh(job)
        return False


def revoke_celery_task(task_id: Optional[str]) -> None:
    """Attempt best-effort revocation of an active Celery task."""
    if not task_id:
        return
    try:
        celery_app.control.revoke(task_id, terminate=False)
    except Exception as exc:
        logger.debug("Could not revoke Celery task %s: %s", task_id, exc)
