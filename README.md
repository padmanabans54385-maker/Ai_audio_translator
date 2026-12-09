# DubStudio AI

Open-source, international multilingual AI video translation and dubbing platform.

## Current Status: Phase 1 (Project Foundation)

Phase 1 establishes:
- Modular monorepo structure (`frontend/`, `backend/`, `ai_engine/`, `workers/`, `storage/`, `database/`, `tests/`)
- FastAPI backend with environment-driven configuration and `/api/health`
- SQLAlchemy 2.0 ORM models (`users`, `videos`, `dubbing_jobs`, `speakers`, `speech_segments`, `translations`, `generated_audio`, `outputs`) and Alembic migrations (PostgreSQL for production, SQLite for local dev/testing)
- Celery + RabbitMQ background worker setup (`workers/celery_app.py`, `workers/tasks.py`)
- React + TypeScript + Vite + Tailwind CSS frontend foundation
- Docker Compose service definitions for PostgreSQL, RabbitMQ, MinIO, Backend, CPU Worker, and Frontend

See [MODEL_LICENSES.md](MODEL_LICENSES.md) for AI model licenses, hardware constraints, and compliance notes.
