"""Dubbing job, speaker, speech segment, translation, generated audio, and output ORM models."""

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base
from backend.app.models.user import utc_now

if TYPE_CHECKING:
    from backend.app.models.user import User
    from backend.app.models.video import Video


class DubbingJob(Base):
    """Tracks an end-to-end multilingual dubbing job for a video."""

    __tablename__ = "dubbing_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    video_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_language: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    target_language: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending", index=True)
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_step: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    video: Mapped["Video"] = relationship("Video", back_populates="dubbing_jobs")
    user: Mapped["User"] = relationship("User", back_populates="dubbing_jobs")
    speakers: Mapped[List["Speaker"]] = relationship(
        "Speaker", back_populates="job", cascade="all, delete-orphan"
    )
    speech_segments: Mapped[List["SpeechSegment"]] = relationship(
        "SpeechSegment", back_populates="job", cascade="all, delete-orphan"
    )
    outputs: Mapped[List["Output"]] = relationship(
        "Output", back_populates="job", cascade="all, delete-orphan"
    )


class Speaker(Base):
    """Detected or user-managed speaker profile with voice cloning authorization."""

    __tablename__ = "speakers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dubbing_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    speaker_label: Mapped[str] = mapped_column(String(64), nullable=False)
    speaker_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    reference_audio: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    consent_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    consent_declaration: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    consent_timestamp: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    job: Mapped["DubbingJob"] = relationship("DubbingJob", back_populates="speakers")
    speech_segments: Mapped[List["SpeechSegment"]] = relationship(
        "SpeechSegment", back_populates="speaker", cascade="all, delete-orphan"
    )


class SpeechSegment(Base):
    """Timestamped transcribed utterance attributed to a speaker."""

    __tablename__ = "speech_segments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    speaker_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("speakers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dubbing_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    segment_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    start_time: Mapped[float] = mapped_column(Float, nullable=False)
    end_time: Mapped[float] = mapped_column(Float, nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_edited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    speaker: Mapped["Speaker"] = relationship("Speaker", back_populates="speech_segments")
    job: Mapped["DubbingJob"] = relationship("DubbingJob", back_populates="speech_segments")
    translation: Mapped[Optional["Translation"]] = relationship(
        "Translation", back_populates="segment", uselist=False, cascade="all, delete-orphan"
    )
    generated_audios: Mapped[List["GeneratedAudio"]] = relationship(
        "GeneratedAudio", back_populates="segment", cascade="all, delete-orphan"
    )


class Translation(Base):
    """Translated text corresponding to a speech segment."""

    __tablename__ = "translations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    segment_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("speech_segments.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    translated_text: Mapped[str] = mapped_column(Text, nullable=False)
    target_language: Mapped[str] = mapped_column(String(32), nullable=False)
    is_edited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    segment: Mapped["SpeechSegment"] = relationship("SpeechSegment", back_populates="translation")


class GeneratedAudio(Base):
    """Synthesized dubbed speech audio segment."""

    __tablename__ = "generated_audio"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    segment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("speech_segments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    audio_file: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    generation_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="pending", index=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    segment: Mapped["SpeechSegment"] = relationship(
        "SpeechSegment", back_populates="generated_audios"
    )


class Output(Base):
    """Final rendered dubbed video and subtitle artifacts for a job."""

    __tablename__ = "outputs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dubbing_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    output_file: Mapped[str] = mapped_column(String(512), nullable=False)
    dubbed_audio_file: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    subtitle_file: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    vtt_subtitle_file: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    job: Mapped["DubbingJob"] = relationship("DubbingJob", back_populates="outputs")
