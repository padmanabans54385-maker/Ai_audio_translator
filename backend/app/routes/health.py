"""Health check API routes."""

import logging

from fastapi import APIRouter
from kombu import Connection

from backend.app.config import get_settings
from backend.app.database import check_database_health
from backend.app.schemas.health import HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


def check_broker_health(broker_url: str) -> bool:
    """Attempt a short non-blocking connection check to the Celery message broker."""
    try:
        with Connection(broker_url, connect_timeout=1.0) as conn:
            conn.ensure_connection(max_retries=1)
        return True
    except Exception as exc:
        logger.debug("Message broker unreachable during health check: %s", exc)
        return False


@router.get("/api/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return real-time backend, database, and broker health status."""
    settings = get_settings()
    db_ok, dialect = check_database_health()
    broker_ok = check_broker_health(settings.celery_broker_url)
    overall = "ok" if db_ok else "degraded"

    return HealthResponse(
        status=overall,
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database_connected=db_ok,
        database_dialect=dialect,
        broker_connected=broker_ok,
        ai_device=settings.ai_device,
    )
