"""Celery application configured for RabbitMQ broker and separated CPU/GPU queues."""

from celery import Celery

from backend.app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "dubstudio_workers",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    task_default_queue="default",
    task_routes={
        "workers.tasks.ping": {"queue": "default"},
        "workers.tasks.extract_audio_task": {"queue": "cpu"},
        "workers.tasks.render_video_task": {"queue": "cpu"},
        "workers.tasks.transcribe_audio_task": {"queue": "gpu"},
        "workers.tasks.diarize_speakers_task": {"queue": "gpu"},
        "workers.tasks.translate_segments_task": {"queue": "gpu"},
        "workers.tasks.generate_voice_task": {"queue": "gpu"},
    },
)
