"""Dubbing job management and dashboard summary routes."""

import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.app.database import get_db
from backend.app.models.dubbing import DubbingJob
from backend.app.models.user import User
from backend.app.models.video import Video
from backend.app.schemas.dubbing import (
    DashboardSummaryResponse,
    DubbingJobListResponse,
    DubbingJobResponse,
    DubbingStartRequest,
)
from backend.app.security.auth import get_current_user
from backend.app.services.language_registry import validate_language_pair

logger = logging.getLogger("dubstudio.dubbing")
router = APIRouter(tags=["dubbing"])


def _serialize_job(job: DubbingJob) -> DubbingJobResponse:
    """Convert a DubbingJob ORM model into its API response."""
    return DubbingJobResponse(
        id=job.id,
        video_id=job.video_id,
        user_id=job.user_id,
        source_language=job.source_language,
        target_language=job.target_language,
        status=job.status,
        progress=job.progress,
        current_step=job.current_step,
        error_message=job.error_message,
        created_at=job.created_at,
        completed_at=job.completed_at,
        video_filename=job.video.original_filename if job.video else None,
    )


def _get_owned_job(job_id: int, user_id: int, db: Session) -> DubbingJob:
    """Fetch a dubbing job by ID and enforce ownership."""
    stmt = (
        select(DubbingJob)
        .options(joinedload(DubbingJob.video))
        .where(DubbingJob.id == job_id)
    )
    job = db.scalar(stmt)
    if job is None or job.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dubbing job not found.",
        )
    return job


@router.get("/api/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardSummaryResponse:
    """Return real aggregated job and storage metrics for the user dashboard."""
    videos_count = len(
        list(db.scalars(select(Video.id).where(Video.user_id == current_user.id)).all())
    )
    jobs: List[DubbingJob] = list(
        db.scalars(
            select(DubbingJob)
            .options(joinedload(DubbingJob.video))
            .where(DubbingJob.user_id == current_user.id)
            .order_by(DubbingJob.created_at.desc())
        ).all()
    )

    completed_count = sum(1 for j in jobs if j.status == "completed")
    processing_count = sum(
        1 for j in jobs if j.status in {"queued", "processing", "pending"}
    )
    available_bytes = max(
        0, current_user.storage_quota_bytes - current_user.storage_used_bytes
    )

    return DashboardSummaryResponse(
        total_videos_processed=videos_count,
        completed_dubbing_jobs=completed_count,
        processing_jobs=processing_count,
        storage_used_bytes=current_user.storage_used_bytes,
        storage_quota_bytes=current_user.storage_quota_bytes,
        available_storage_bytes=available_bytes,
        recent_jobs=[_serialize_job(job) for job in jobs[:5]],
    )


@router.get("/api/dubbing", response_model=DubbingJobListResponse)
def list_dubbing_jobs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DubbingJobListResponse:
    """List all dubbing jobs created by the authenticated user."""
    jobs = list(
        db.scalars(
            select(DubbingJob)
            .options(joinedload(DubbingJob.video))
            .where(DubbingJob.user_id == current_user.id)
            .order_by(DubbingJob.created_at.desc())
        ).all()
    )
    return DubbingJobListResponse(
        jobs=[_serialize_job(job) for job in jobs],
        total=len(jobs),
    )


@router.post(
    "/api/dubbing/start",
    response_model=DubbingJobResponse,
    status_code=status.HTTP_201_CREATED,
)
def start_dubbing_job(
    payload: DubbingStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DubbingJobResponse:
    """Validate video ownership and language pair, then create a dubbing job."""
    video = db.get(Video, payload.video_id)
    if video is None or video.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected video was not found.",
        )

    is_supported, reason = validate_language_pair(
        payload.source_language, payload.target_language
    )
    if not is_supported:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=reason or "Requested language pair is not supported.",
        )

    job = DubbingJob(
        video_id=video.id,
        user_id=current_user.id,
        source_language=payload.source_language.strip().lower(),
        target_language=payload.target_language.strip().lower(),
        status="queued",
        progress=0,
        current_step="awaiting_pipeline",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    job.video = video

    logger.info(
        "Created dubbing job id=%s video_id=%s %s->%s",
        job.id,
        video.id,
        job.source_language,
        job.target_language,
    )
    return _serialize_job(job)


@router.get("/api/dubbing/{job_id}/status", response_model=DubbingJobResponse)
def get_dubbing_status(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DubbingJobResponse:
    """Return status and progress for an owned dubbing job."""
    job = _get_owned_job(job_id, current_user.id, db)
    return _serialize_job(job)


@router.post("/api/dubbing/{job_id}/cancel", response_model=DubbingJobResponse)
def cancel_dubbing_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DubbingJobResponse:
    """Cancel an owned pending/queued/processing dubbing job."""
    job = _get_owned_job(job_id, current_user.id, db)
    if job.status in {"completed", "cancelled"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel a job that is already '{job.status}'.",
        )
    job.status = "cancelled"
    job.current_step = "cancelled"
    db.add(job)
    db.commit()
    db.refresh(job)
    return _serialize_job(job)


@router.post("/api/dubbing/{job_id}/retry", response_model=DubbingJobResponse)
def retry_dubbing_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DubbingJobResponse:
    """Re-queue a failed or cancelled dubbing job."""
    job = _get_owned_job(job_id, current_user.id, db)
    if job.status not in {"failed", "cancelled"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only failed or cancelled jobs can be retried.",
        )
    job.status = "queued"
    job.progress = 0
    job.current_step = "awaiting_pipeline"
    job.error_message = None
    db.add(job)
    db.commit()
    db.refresh(job)
    return _serialize_job(job)
