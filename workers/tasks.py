"""Background Celery tasks for DubStudio AI."""

from datetime import datetime, timezone
import logging

from workers.celery_app import celery_app

logger = logging.getLogger("dubstudio.workers")


@celery_app.task(name="workers.tasks.ping")
def ping() -> dict[str, str]:
    """Verify worker execution path without running AI inference."""
    timestamp = datetime.now(timezone.utc).isoformat()
    logger.info("Worker ping executed at %s", timestamp)
    return {"status": "pong", "timestamp": timestamp}
