"""Background Celery tasks for DubStudio AI."""

from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from ai_engine.diarization.pyannote_diarizer import (
    DiarizationError,
    PyannoteDiarizer,
    assign_speaker_for_span,
)
from ai_engine.diarization.sample_extractor import extract_speaker_reference_audio
from ai_engine.extraction.audio_extractor import (
    AudioExtractionError,
    cleanup_temp_dir,
    extract_audio_tracks,
)
from ai_engine.transcription.whisper_transcriber import (
    FasterWhisperTranscriber,
    TranscriptionError,
)
from backend.app.config import get_settings
from backend.app.database import build_engine
from backend.app.models.dubbing import DubbingJob, Speaker, SpeechSegment
from backend.app.models.video import Video
from workers.celery_app import celery_app

logger = logging.getLogger("dubstudio.workers")


def run_extract_audio_for_job(job_id: int, db: Session) -> dict[str, object]:
    """Execute FFmpeg audio extraction and ASR WAV conversion for a DubbingJob."""
    settings = get_settings()
    job = db.get(DubbingJob, job_id)
    if job is None:
        logger.warning("extract_audio_task: DubbingJob id=%s not found", job_id)
        return {"status": "not_found", "job_id": job_id}

    if job.status == "cancelled":
        logger.info("extract_audio_task: DubbingJob id=%s was cancelled before start", job_id)
        return {"status": "cancelled", "job_id": job_id}

    video = db.get(Video, job.video_id)
    if video is None:
        job.status = "failed"
        job.current_step = "extraction_failed"
        job.error_message = "Associated source video record is missing."
        db.add(job)
        db.commit()
        return {"status": "failed", "job_id": job_id, "error": job.error_message}

    job.status = "processing"
    job.current_step = "extracting_audio"
    job.progress = 10
    job.error_message = None
    db.add(job)
    db.commit()

    output_dir = settings.storage_path / "extracted_audio" / f"job_{job.id}"
    temp_dir = settings.storage_path / "temporary" / f"job_{job.id}"

    try:
        result = extract_audio_tracks(
            video_path=Path(video.original_file),
            output_dir=output_dir,
            temp_dir=temp_dir,
            max_duration_seconds=settings.max_video_duration_seconds,
        )
    except AudioExtractionError as exc:
        logger.error("Audio extraction failed for job id=%s: %s", job_id, exc)
        job.status = "failed"
        job.current_step = "extraction_failed"
        job.error_message = str(exc)[:500]
        db.add(job)
        db.commit()
        return {"status": "failed", "job_id": job_id, "error": job.error_message}
    except Exception as exc:
        logger.exception("Unexpected error during audio extraction for job id=%s", job_id)
        job.status = "failed"
        job.current_step = "extraction_failed"
        job.error_message = f"Unexpected audio extraction error: {type(exc).__name__}"
        db.add(job)
        db.commit()
        return {"status": "failed", "job_id": job_id, "error": job.error_message}
    finally:
        cleanup_temp_dir(temp_dir)

    db.refresh(job)
    if job.status == "cancelled":
        return {"status": "cancelled", "job_id": job_id}

    job.status = "audio_ready"
    job.current_step = "audio_extracted"
    job.progress = 25
    job.error_message = None
    db.add(job)
    db.commit()

    return {
        "status": "audio_ready",
        "job_id": job_id,
        "duration": result.duration,
        "asr_sample_rate": result.asr_sample_rate,
        "original_sample_rate": result.original_sample_rate,
    }


def run_transcribe_audio_for_job(
    job_id: int,
    db: Session,
    transcriber: Optional[FasterWhisperTranscriber] = None,
) -> dict[str, object]:
    """Run Faster-Whisper speech recognition and persist timestamped segments."""
    settings = get_settings()
    job = db.get(DubbingJob, job_id)
    if job is None:
        return {"status": "not_found", "job_id": job_id}

    if job.status == "cancelled":
        return {"status": "cancelled", "job_id": job_id}

    asr_audio_path = settings.storage_path / "extracted_audio" / f"job_{job.id}" / "asr_16k_mono.wav"
    if not asr_audio_path.exists():
        job.status = "failed"
        job.current_step = "transcription_failed"
        job.error_message = "Extracted 16 kHz ASR audio file was not found. Run audio extraction first."
        db.add(job)
        db.commit()
        return {"status": "failed", "job_id": job_id, "error": job.error_message}

    job.status = "processing"
    job.current_step = "transcribing_audio"
    job.progress = 35
    job.error_message = None
    db.add(job)
    db.commit()

    active_transcriber = transcriber or FasterWhisperTranscriber(
        model_size=settings.whisper_model_size,
        device=settings.ai_device,
        compute_type=settings.whisper_compute_type,
    )

    try:
        output = active_transcriber.transcribe(
            audio_path=asr_audio_path,
            language=job.source_language,
        )
    except TranscriptionError as exc:
        logger.error("Transcription failed for job id=%s: %s", job_id, exc)
        job.status = "failed"
        job.current_step = "transcription_failed"
        job.error_message = str(exc)[:500]
        db.add(job)
        db.commit()
        return {"status": "failed", "job_id": job_id, "error": job.error_message}
    except Exception as exc:
        logger.exception("Unexpected error during transcription for job id=%s", job_id)
        job.status = "failed"
        job.current_step = "transcription_failed"
        job.error_message = f"Unexpected transcription error: {type(exc).__name__}"
        db.add(job)
        db.commit()
        return {"status": "failed", "job_id": job_id, "error": job.error_message}
    finally:
        active_transcriber.unload()

    db.refresh(job)
    if job.status == "cancelled":
        return {"status": "cancelled", "job_id": job_id}

    if not output.segments:
        job.status = "failed"
        job.current_step = "transcription_failed"
        job.error_message = "No speech segments were detected in the extracted audio."
        db.add(job)
        db.commit()
        return {"status": "failed", "job_id": job_id, "error": job.error_message}

    # Replace previous segments if re-running transcription
    db.execute(delete(SpeechSegment).where(SpeechSegment.job_id == job.id))

    default_speaker = db.scalar(
        select(Speaker).where(Speaker.job_id == job.id).order_by(Speaker.id.asc())
    )
    if default_speaker is None:
        default_speaker = Speaker(
            job_id=job.id,
            speaker_label="Speaker 1",
            consent_status="pending",
        )
        db.add(default_speaker)
        db.flush()

    for seg in output.segments:
        db.add(
            SpeechSegment(
                speaker_id=default_speaker.id,
                job_id=job.id,
                segment_index=seg.segment_index,
                start_time=seg.start_time,
                end_time=seg.end_time,
                original_text=seg.text,
                confidence=seg.confidence,
                is_edited=False,
            )
        )

    if not job.source_language or job.source_language.strip().lower() == "auto":
        job.source_language = output.detected_language

    job.status = "transcribed"
    job.current_step = "transcription_complete"
    job.progress = 45
    job.error_message = None
    db.add(job)
    db.commit()

    return {
        "status": "transcribed",
        "job_id": job_id,
        "detected_language": output.detected_language,
        "language_probability": output.language_probability,
        "segment_count": len(output.segments),
    }


def run_diarize_speakers_for_job(
    job_id: int,
    db: Session,
    diarizer: Optional[PyannoteDiarizer] = None,
) -> dict[str, object]:
    """Run pyannote.audio speaker diarization, assign segments, and extract speaker samples."""
    settings = get_settings()
    job = db.get(DubbingJob, job_id)
    if job is None:
        return {"status": "not_found", "job_id": job_id}

    if job.status == "cancelled":
        return {"status": "cancelled", "job_id": job_id}

    extracted_dir = settings.storage_path / "extracted_audio" / f"job_{job.id}"
    asr_audio_path = extracted_dir / "asr_16k_mono.wav"
    orig_audio_path = extracted_dir / "original_audio.wav"
    if not asr_audio_path.exists():
        job.status = "failed"
        job.current_step = "diarization_failed"
        job.error_message = "Extracted 16 kHz ASR audio file was not found."
        db.add(job)
        db.commit()
        return {"status": "failed", "job_id": job_id, "error": job.error_message}

    job.status = "processing"
    job.current_step = "diarizing_speakers"
    job.progress = 50
    job.error_message = None
    db.add(job)
    db.commit()

    active_diarizer = diarizer or PyannoteDiarizer(
        model_id=settings.pyannote_model,
        hf_token=settings.hf_token,
        device=settings.ai_device,
    )

    try:
        diarization = active_diarizer.diarize(asr_audio_path)
    except DiarizationError as exc:
        logger.error("Diarization failed for job id=%s: %s", job_id, exc)
        job.status = "failed"
        job.current_step = "diarization_failed"
        job.error_message = str(exc)[:500]
        db.add(job)
        db.commit()
        return {"status": "failed", "job_id": job_id, "error": job.error_message}
    except Exception as exc:
        logger.exception("Unexpected error during diarization for job id=%s", job_id)
        job.status = "failed"
        job.current_step = "diarization_failed"
        job.error_message = f"Unexpected diarization error: {type(exc).__name__}"
        db.add(job)
        db.commit()
        return {"status": "failed", "job_id": job_id, "error": job.error_message}
    finally:
        active_diarizer.unload()

    db.refresh(job)
    if job.status == "cancelled":
        return {"status": "cancelled", "job_id": job_id}

    if not diarization.speaker_labels:
        job.status = "failed"
        job.current_step = "diarization_failed"
        job.error_message = "No speakers could be identified in the audio."
        db.add(job)
        db.commit()
        return {"status": "failed", "job_id": job_id, "error": job.error_message}

    existing_speakers = list(
        db.scalars(select(Speaker).where(Speaker.job_id == job.id).order_by(Speaker.id.asc())).all()
    )
    existing_by_label = {sp.speaker_label: sp for sp in existing_speakers}

    label_to_speaker: dict[str, Speaker] = {}
    for label in diarization.speaker_labels:
        sp = existing_by_label.get(label)
        if sp is None:
            sp = Speaker(job_id=job.id, speaker_label=label, consent_status="pending")
            db.add(sp)
            db.flush()
        label_to_speaker[label] = sp

    segments = list(
        db.scalars(
            select(SpeechSegment)
            .where(SpeechSegment.job_id == job.id)
            .order_by(SpeechSegment.segment_index.asc())
        ).all()
    )
    fallback_label = diarization.speaker_labels[0]
    for seg in segments:
        matched_label = assign_speaker_for_span(
            seg.start_time,
            seg.end_time,
            diarization.turns,
            fallback_label=fallback_label,
        )
        seg.speaker_id = label_to_speaker[matched_label].id
        db.add(seg)

    # Remove stale placeholder speakers with no segments left and not in detected labels
    for sp in existing_speakers:
        if sp.speaker_label not in label_to_speaker:
            db.delete(sp)

    db.flush()

    sample_source_wav = orig_audio_path if orig_audio_path.exists() else asr_audio_path
    samples_dir = settings.storage_path / "speaker_samples" / f"job_{job.id}"
    for label, speaker in label_to_speaker.items():
        intervals = [
            (turn.start_time, turn.end_time)
            for turn in diarization.turns
            if turn.speaker_label == label
        ]
        sample_path = samples_dir / f"speaker_{speaker.id}.wav"
        extracted = extract_speaker_reference_audio(sample_source_wav, intervals, sample_path)
        if extracted is not None:
            speaker.reference_audio = str(extracted)
            db.add(speaker)

    job.status = "diarized"
    job.current_step = "diarization_complete"
    job.progress = 55
    job.error_message = None
    db.add(job)
    db.commit()

    return {
        "status": "diarized",
        "job_id": job_id,
        "speaker_count": len(label_to_speaker),
        "overlap_count": len(diarization.overlaps),
    }


@celery_app.task(name="workers.tasks.diarize_speakers_task")
def diarize_speakers_task(job_id: int) -> dict[str, object]:
    """Celery task entrypoint for Phase 5 pyannote.audio speaker diarization."""
    return _run_with_session(run_diarize_speakers_for_job, job_id)


@celery_app.task(name="workers.tasks.ping")
def ping() -> dict[str, str]:
    """Verify worker execution path without running AI inference."""
    timestamp = datetime.now(timezone.utc).isoformat()
    logger.info("Worker ping executed at %s", timestamp)
    return {"status": "pong", "timestamp": timestamp}


def _run_with_session(fn, job_id: int) -> dict[str, object]:
    settings = get_settings()
    engine = build_engine(settings.database_url)
    SessionLocalTask = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocalTask()
    try:
        return fn(job_id, db)
    finally:
        db.close()
        engine.dispose()


@celery_app.task(name="workers.tasks.extract_audio_task")
def extract_audio_task(job_id: int) -> dict[str, object]:
    """Celery task entrypoint for Phase 3 FFmpeg audio extraction."""
    return _run_with_session(run_extract_audio_for_job, job_id)


@celery_app.task(name="workers.tasks.transcribe_audio_task")
def transcribe_audio_task(job_id: int) -> dict[str, object]:
    """Celery task entrypoint for Phase 4 Faster-Whisper transcription."""
    return _run_with_session(run_transcribe_audio_for_job, job_id)
