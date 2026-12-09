"""FastAPI application entrypoint for DubStudio AI."""

from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.config import get_settings
from backend.app.routes.auth import router as auth_router
from backend.app.routes.dubbing import router as dubbing_router
from backend.app.routes.health import router as health_router
from backend.app.routes.languages import router as languages_router
from backend.app.routes.speakers import router as speakers_router
from backend.app.routes.videos import router as videos_router

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("dubstudio.api")


def ensure_storage_directories(storage_root: Path) -> None:
    """Ensure local storage subdirectories exist at startup."""
    subdirs = [
        "uploads",
        "extracted_audio",
        "speaker_samples",
        "translated_audio",
        "rendered_videos",
        "temporary",
    ]
    for subdir in subdirs:
        (storage_root / subdir).mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize local storage paths and log startup state."""
    ensure_storage_directories(settings.storage_path)
    logger.info(
        "Starting %s v%s (env=%s, ai_device=%s)",
        settings.app_name,
        settings.app_version,
        settings.environment,
        settings.ai_device,
    )
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Open-source international multilingual AI video dubbing platform.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(languages_router)
app.include_router(videos_router)
app.include_router(dubbing_router)
app.include_router(speakers_router)


@app.get("/", tags=["root"])
def read_root() -> dict[str, str]:
    """Basic API discovery endpoint."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs_url": "/docs",
        "health_url": "/api/health",
    }
