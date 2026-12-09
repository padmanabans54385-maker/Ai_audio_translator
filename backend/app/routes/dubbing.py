"""Dubbing job management, audio extraction status, and dashboard summary routes."""

import logging
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
import soundfile as sf

from ai_engine.extraction.audio_extractor import analyze_wav_levels
from backend.app.config import get_settings
from backend.app.database import get_db
from backend.app.models.dubbing import DubbingJob, Speaker, SpeechSegment
from backend.app.models.user import User
from backend.app.models.video import Video
from backend.app.schemas.dubbing import (
    DashboardSummaryResponse,
    DubbingJobListResponse,
    DubbingJobResponse,
    DubbingStartRequest,
    ExtractedAudioInfoResponse,
    SpeechSegmentResponse,
    SpeechSegmentUpdateRequest,
    TranscriptResponse,
)
from backend.app.security.auth import get_current_user
from backend.app.services.job_dispatcher import (
    dispatch_audio_extraction,
    dispatch_transcription,
    revoke_celery_task,
)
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
        1
        for j in jobs
        if j.status
        in {"queued", "processing", "pending", "audio_ready", "transcribed", "diarized"}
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
    """Validate video ownership and language pair, create a job, and dispatch audio extraction."""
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
        current_step="queued_for_extraction",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    dispatch_audio_extraction(job, db)
    job = _get_owned_job(job.id, current_user.id, db)

    logger.info(
        "Created dubbing job id=%s video_id=%s %s->%s status=%s",
        job.id,
        video.id,
        job.source_language,
        job.target_language,
        job.status,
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
    revoke_celery_task(job.celery_task_id)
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
    """Re-queue a failed, cancelled, or offline-queued dubbing job for extraction."""
    job = _get_owned_job(job_id, current_user.id, db)
    if job.status not in {"failed", "cancelled", "queued"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only failed, cancelled, or offline-queued jobs can be retried.",
        )
    job.status = "queued"
    job.progress = 0
    job.current_step = "queued_for_extraction"
    job.error_message = None
    db.add(job)
    db.commit()
    db.refresh(job)

    dispatch_audio_extraction(job, db)
    job = _get_owned_job(job.id, current_user.id, db)
    return _serialize_job(job)


def _extracted_audio_paths(job_id: int) -> tuple[Path, Path]:
    settings = get_settings()
    job_dir = settings.storage_path / "extracted_audio" / f"job_{job_id}"
    return job_dir / "original_audio.wav", job_dir / "asr_16k_mono.wav"


@router.get("/api/dubbing/{job_id}/extracted-audio", response_model=ExtractedAudioInfoResponse)
def get_extracted_audio_info(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExtractedAudioInfoResponse:
    """Return Phase 3 extracted audio metadata for an owned dubbing job."""
    _get_owned_job(job_id, current_user.id, db)
    orig_path, asr_path = _extracted_audio_paths(job_id)

    if not (orig_path.exists() and asr_path.exists()):
        return ExtractedAudioInfoResponse(job_id=job_id, available=False)

    duration, orig_sr, orig_ch, peak_dbfs, rms_dbfs, is_silent = analyze_wav_levels(orig_path)
    asr_info = sf.info(str(asr_path))
    return ExtractedAudioInfoResponse(
        job_id=job_id,
        available=True,
        duration=duration,
        original_sample_rate=orig_sr,
        original_channels=orig_ch,
        asr_sample_rate=asr_info.samplerate,
        asr_channels=asr_info.channels,
        peak_dbfs=peak_dbfs,
        rms_dbfs=rms_dbfs,
        is_silent=is_silent,
    )


@router.get("/api/dubbing/{job_id}/extracted-audio/stream")
def stream_extracted_audio(
    job_id: int,
    variant: str = Query(default="original", pattern="^(original|asr)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Stream extracted original or 16 kHz mono ASR audio WAV for an owned job."""
    _get_owned_job(job_id, current_user.id, db)
    orig_path, asr_path = _extracted_audio_paths(job_id)
    target = orig_path if variant == "original" else asr_path
    if not target.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Extracted audio file is not available yet.",
        )
    return FileResponse(path=target, media_type="audio/wav", filename=target.name)


@router.post("/api/dubbing/{job_id}/transcribe", response_model=DubbingJobResponse)
def transcribe_dubbing_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DubbingJobResponse:
    """Trigger Faster-Whisper speech recognition for an audio-ready dubbing job."""
    job = _get_owned_job(job_id, current_user.id, db)
    if job.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cancelled jobs cannot be transcribed. Retry the job first.",
        )

    _orig_path, asr_path = _extracted_audio_paths(job_id)
    if not asr_path.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Extracted ASR audio is not available yet. Run audio extraction first.",
        )

    job.status = "queued"
    job.current_step = "queued_for_transcription"
    job.error_message = None
    db.add(job)
    db.commit()
    db.refresh(job)

    dispatch_transcription(job, db)
    job = _get_owned_job(job.id, current_user.id, db)
    return _serialize_job(job)


def _serialize_segment(segment: SpeechSegment) -> SpeechSegmentResponse:
    speaker_label = (
        segment.speaker.speaker_name or segment.speaker.speaker_label
        if segment.speaker
        else "Speaker 1"
    )
    return SpeechSegmentResponse(
        id=segment.id,
        job_id=segment.job_id,
        speaker_id=segment.speaker_id,
        speaker_label=speaker_label,
        segment_index=segment.segment_index,
        start_time=segment.start_time,
        end_time=segment.end_time,
        original_text=segment.original_text,
        confidence=segment.confidence,
        is_edited=segment.is_edited,
    )


@router.get("/api/dubbing/{job_id}/transcript", response_model=TranscriptResponse)
def get_dubbing_transcript(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TranscriptResponse:
    """Return ordered timestamped original transcript segments for an owned dubbing job."""
    job = _get_owned_job(job_id, current_user.id, db)
    segments = list(
        db.scalars(
            select(SpeechSegment)
            .options(joinedload(SpeechSegment.speaker))
            .where(SpeechSegment.job_id == job_id)
            .order_by(SpeechSegment.segment_index.asc(), SpeechSegment.start_time.asc())
        ).all()
    )
    return TranscriptResponse(
        job_id=job.id,
        source_language=job.source_language,
        status=job.status,
        segments=[_serialize_segment(seg) for seg in segments],
        total_segments=len(segments),
    )


@router.patch("/api/segments/{segment_id}", response_model=SpeechSegmentResponse)
def update_speech_segment(
    segment_id: int,
    payload: SpeechSegmentUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SpeechSegmentResponse:
    """Edit original transcript text or timestamps for an owned speech segment."""
    segment = db.scalar(
        select(SpeechSegment)
        .options(joinedload(SpeechSegment.job), joinedload(SpeechSegment.speaker))
        .where(SpeechSegment.id == segment_id)
    )
    if segment is None or segment.job.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Speech segment not found.",
        )

    new_start = payload.start_time if payload.start_time is not None else segment.start_time
    new_end = payload.end_time if payload.end_time is not None else segment.end_time
    if new_end <= new_start:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_time must be greater than start_time.",
        )

    if payload.original_text is not None:
        cleaned_text = payload.original_text.strip()
        if not cleaned_text:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Transcript text cannot be empty.",
            )
        segment.original_text = cleaned_text

    if payload.speaker_id is not None:
        target_speaker = db.get(Speaker, payload.speaker_id)
        if target_speaker is None or target_speaker.job_id != segment.job_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected speaker does not belong to this dubbing job.",
            )
        segment.speaker_id = target_speaker.id
        segment.speaker = target_speaker

    segment.start_time = round(new_start, 3)
    segment.end_time = round(new_end, 3)
    segment.is_edited = True
    db.add(segment)
    db.commit()
    db.refresh(segment)

    return _serialize_segment(segment)
