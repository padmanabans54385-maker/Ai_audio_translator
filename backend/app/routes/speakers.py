"""Speaker diarization trigger, speaker editor, sample preview, and consent routes."""

from datetime import datetime, timezone
import logging
from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ai_engine.diarization.sample_extractor import extract_speaker_reference_audio
from ai_engine.extraction.audio_extractor import (
    AudioExtractionError,
    convert_audio_format,
)
from backend.app.config import get_settings
from backend.app.database import get_db
from backend.app.models.dubbing import DubbingJob, Speaker, SpeechSegment
from backend.app.models.user import User
from backend.app.schemas.auth import MessageResponse
from backend.app.schemas.dubbing import DubbingJobResponse
from backend.app.schemas.speaker import (
    SpeakerMergeRequest,
    SpeakerResponse,
    SpeakersListResponse,
    SpeakerSplitRequest,
    SpeakerUpdateRequest,
)
from backend.app.security.auth import get_current_user
from backend.app.services.job_dispatcher import dispatch_diarization
from backend.app.services.video_service import delete_stored_file

logger = logging.getLogger("dubstudio.speakers")
router = APIRouter(tags=["speakers"])

ALLOWED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".ogg", ".flac", ".m4a", ".webm"}
MAX_REFERENCE_AUDIO_BYTES = 25 * 1024 * 1024  # 25 MiB


def _get_owned_job(job_id: int, user_id: int, db: Session) -> DubbingJob:
    job = db.scalar(
        select(DubbingJob)
        .options(joinedload(DubbingJob.video))
        .where(DubbingJob.id == job_id)
    )
    if job is None or job.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dubbing job not found.",
        )
    return job


def _get_owned_speaker(speaker_id: int, user_id: int, db: Session) -> Speaker:
    speaker = db.scalar(
        select(Speaker)
        .options(joinedload(Speaker.job), joinedload(Speaker.speech_segments))
        .where(Speaker.id == speaker_id)
    )
    if speaker is None or speaker.job.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Speaker not found.",
        )
    return speaker


def _serialize_speaker(speaker: Speaker) -> SpeakerResponse:
    ref_exists = bool(speaker.reference_audio and Path(speaker.reference_audio).exists())
    return SpeakerResponse(
        id=speaker.id,
        job_id=speaker.job_id,
        speaker_label=speaker.speaker_label,
        speaker_name=speaker.speaker_name,
        has_reference_audio=ref_exists,
        segment_count=len(speaker.speech_segments),
        consent_status=speaker.consent_status,
        consent_declaration=speaker.consent_declaration,
        consent_timestamp=speaker.consent_timestamp,
        created_at=speaker.created_at,
    )


def _refresh_speaker_sample_from_segments(speaker: Speaker, db: Session) -> None:
    """Re-extract a speaker's reference WAV from its assigned speech segments."""
    settings = get_settings()
    extracted_dir = settings.storage_path / "extracted_audio" / f"job_{speaker.job_id}"
    orig_wav = extracted_dir / "original_audio.wav"
    asr_wav = extracted_dir / "asr_16k_mono.wav"
    source_wav = orig_wav if orig_wav.exists() else asr_wav
    if not source_wav.exists():
        return

    segments = list(
        db.scalars(
            select(SpeechSegment)
            .where(SpeechSegment.speaker_id == speaker.id)
            .order_by(SpeechSegment.start_time.asc())
        ).all()
    )
    intervals = [(seg.start_time, seg.end_time) for seg in segments]
    out_path = (
        settings.storage_path
        / "speaker_samples"
        / f"job_{speaker.job_id}"
        / f"speaker_{speaker.id}.wav"
    )
    extracted = extract_speaker_reference_audio(source_wav, intervals, out_path)
    if extracted is not None:
        speaker.reference_audio = str(extracted)
        db.add(speaker)


@router.post("/api/dubbing/{job_id}/diarize", response_model=DubbingJobResponse)
def diarize_dubbing_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DubbingJobResponse:
    """Trigger pyannote.audio speaker diarization for an owned dubbing job."""
    job = _get_owned_job(job_id, current_user.id, db)
    if job.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cancelled jobs cannot be diarized. Retry the job first.",
        )

    settings = get_settings()
    asr_path = settings.storage_path / "extracted_audio" / f"job_{job_id}" / "asr_16k_mono.wav"
    if not asr_path.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Extracted ASR audio is not available yet. Run audio extraction first.",
        )

    job.status = "queued"
    job.current_step = "queued_for_diarization"
    job.error_message = None
    db.add(job)
    db.commit()
    db.refresh(job)

    dispatch_diarization(job, db)
    job = _get_owned_job(job.id, current_user.id, db)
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


@router.get("/api/dubbing/{job_id}/speakers", response_model=SpeakersListResponse)
def list_job_speakers(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SpeakersListResponse:
    """List all speaker profiles detected or managed for an owned dubbing job."""
    _get_owned_job(job_id, current_user.id, db)
    speakers = list(
        db.scalars(
            select(Speaker)
            .options(joinedload(Speaker.speech_segments))
            .where(Speaker.job_id == job_id)
            .order_by(Speaker.id.asc())
        ).unique().all()
    )
    return SpeakersListResponse(
        job_id=job_id,
        speakers=[_serialize_speaker(sp) for sp in speakers],
        total=len(speakers),
    )


@router.patch("/api/speakers/{speaker_id}", response_model=SpeakerResponse)
def update_speaker(
    speaker_id: int,
    payload: SpeakerUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SpeakerResponse:
    """Rename a speaker or update explicit voice cloning authorization consent."""
    speaker = _get_owned_speaker(speaker_id, current_user.id, db)

    if payload.speaker_name is not None:
        speaker.speaker_name = payload.speaker_name.strip()

    if payload.consent_declaration is not None:
        speaker.consent_declaration = payload.consent_declaration.strip()

    if payload.consent_status is not None:
        if payload.consent_status == "authorized" and not (
            speaker.consent_declaration or payload.consent_declaration
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Explicit consent declaration text is required to authorize voice cloning.",
            )
        speaker.consent_status = payload.consent_status
        speaker.consent_timestamp = (
            datetime.now(timezone.utc) if payload.consent_status == "authorized" else None
        )

    db.add(speaker)
    db.commit()
    db.refresh(speaker)
    return _serialize_speaker(speaker)


@router.post("/api/speakers/{speaker_id}/reference-audio", response_model=SpeakerResponse)
async def upload_speaker_reference_audio(
    speaker_id: int,
    file: UploadFile = File(...),
    consent_confirmed: bool = Form(default=False),
    consent_declaration: str = Form(default=""),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SpeakerResponse:
    """Upload an explicitly authorized reference voice sample for a speaker."""
    speaker = _get_owned_speaker(speaker_id, current_user.id, db)

    if not consent_confirmed or not consent_declaration.strip():
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Explicit voice cloning authorization and declaration are required before "
                "uploading a reference voice sample."
            ),
        )

    ext = Path(file.filename or "sample.wav").suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}.",
        )

    settings = get_settings()
    temp_dir = settings.storage_path / "temporary" / f"speaker_{speaker.id}"
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_upload = temp_dir / f"{uuid.uuid4().hex}{ext}"

    raw_bytes = await file.read(MAX_REFERENCE_AUDIO_BYTES + 1)
    await file.close()
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded reference audio file is empty.",
        )
    if len(raw_bytes) > MAX_REFERENCE_AUDIO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Reference audio file exceeds 25 MB limit.",
        )

    samples_dir = settings.storage_path / "speaker_samples" / f"job_{speaker.job_id}"
    target_wav = samples_dir / f"speaker_{speaker.id}_custom.wav"
    try:
        temp_upload.write_bytes(raw_bytes)
        convert_audio_format(
            temp_upload,
            target_wav,
            target_format="wav",
            sample_rate=24000,
            channels=1,
        )
    except (AudioExtractionError, Exception) as exc:
        if target_wav.exists():
            target_wav.unlink()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid or unreadable reference audio file: {exc}",
        ) from exc
    finally:
        if temp_upload.exists():
            temp_upload.unlink()

    if speaker.reference_audio and speaker.reference_audio != str(target_wav):
        delete_stored_file(speaker.reference_audio)

    speaker.reference_audio = str(target_wav)
    speaker.consent_status = "authorized"
    speaker.consent_declaration = consent_declaration.strip()
    speaker.consent_timestamp = datetime.now(timezone.utc)
    db.add(speaker)
    db.commit()
    db.refresh(speaker)
    return _serialize_speaker(speaker)


@router.delete("/api/speakers/{speaker_id}/reference-audio", response_model=SpeakerResponse)
def delete_speaker_reference_audio(
    speaker_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SpeakerResponse:
    """Delete stored reference voice sample and revoke authorization for privacy."""
    speaker = _get_owned_speaker(speaker_id, current_user.id, db)
    if speaker.reference_audio:
        delete_stored_file(speaker.reference_audio)
    speaker.reference_audio = None
    speaker.consent_status = "pending"
    speaker.consent_timestamp = None
    db.add(speaker)
    db.commit()
    db.refresh(speaker)
    return _serialize_speaker(speaker)


@router.get("/api/speakers/{speaker_id}/sample")
def stream_speaker_sample(
    speaker_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Stream extracted or uploaded reference voice sample for an owned speaker."""
    speaker = _get_owned_speaker(speaker_id, current_user.id, db)
    if not speaker.reference_audio or not Path(speaker.reference_audio).exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Speaker voice sample is not available.",
        )
    sample_path = Path(speaker.reference_audio)
    return FileResponse(path=sample_path, media_type="audio/wav", filename=sample_path.name)


@router.post("/api/dubbing/{job_id}/speakers/merge", response_model=SpeakersListResponse)
def merge_speakers(
    job_id: int,
    payload: SpeakerMergeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SpeakersListResponse:
    """Merge duplicate source_speaker_id into target_speaker_id within the same job."""
    _get_owned_job(job_id, current_user.id, db)
    if payload.source_speaker_id == payload.target_speaker_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Source and target speakers must be different.",
        )

    source = db.get(Speaker, payload.source_speaker_id)
    target = db.get(Speaker, payload.target_speaker_id)
    if (
        source is None
        or target is None
        or source.job_id != job_id
        or target.job_id != job_id
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Both speakers must belong to this dubbing job.",
        )

    segments = list(
        db.scalars(select(SpeechSegment).where(SpeechSegment.speaker_id == source.id)).all()
    )
    for seg in segments:
        seg.speaker_id = target.id
        db.add(seg)

    if source.reference_audio:
        delete_stored_file(source.reference_audio)

    db.flush()
    db.delete(source)
    db.flush()

    if not target.reference_audio or not target.reference_audio.endswith("_custom.wav"):
        _refresh_speaker_sample_from_segments(target, db)

    db.commit()
    return list_job_speakers(job_id, current_user, db)


@router.post("/api/dubbing/{job_id}/speakers/split", response_model=SpeakersListResponse)
def split_speaker(
    job_id: int,
    payload: SpeakerSplitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SpeakersListResponse:
    """Separate selected speech segments from a speaker into a new speaker profile."""
    _get_owned_job(job_id, current_user.id, db)
    source = db.get(Speaker, payload.source_speaker_id)
    if source is None or source.job_id != job_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source speaker not found in this job.",
        )

    all_source_segments = list(
        db.scalars(select(SpeechSegment).where(SpeechSegment.speaker_id == source.id)).all()
    )
    selected_ids = set(payload.segment_ids)
    matching_segments = [seg for seg in all_source_segments if seg.id in selected_ids]
    if not matching_segments:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="None of the selected segments belong to the source speaker.",
        )
    if len(matching_segments) == len(all_source_segments):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot split all segments away from a speaker; leave at least one segment.",
        )

    existing_count = len(
        list(db.scalars(select(Speaker.id).where(Speaker.job_id == job_id)).all())
    )
    new_speaker = Speaker(
        job_id=job_id,
        speaker_label=f"Speaker {existing_count + 1}",
        speaker_name=payload.new_speaker_name.strip() if payload.new_speaker_name else None,
        consent_status="pending",
    )
    db.add(new_speaker)
    db.flush()

    for seg in matching_segments:
        seg.speaker_id = new_speaker.id
        db.add(seg)
    db.flush()

    if not source.reference_audio or not source.reference_audio.endswith("_custom.wav"):
        _refresh_speaker_sample_from_segments(source, db)
    _refresh_speaker_sample_from_segments(new_speaker, db)

    db.commit()
    return list_job_speakers(job_id, current_user, db)
