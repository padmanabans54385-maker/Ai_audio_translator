"""Pydantic schemas for dubbing jobs and dashboard summary."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DubbingStartRequest(BaseModel):
    """Payload to start/queue a dubbing job for an uploaded video."""

    video_id: int
    source_language: str = Field(default="auto", min_length=2, max_length=32)
    target_language: str = Field(..., min_length=2, max_length=32)


class DubbingJobResponse(BaseModel):
    """Dubbing job status and metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    video_id: int
    user_id: int
    source_language: Optional[str]
    target_language: str
    status: str
    progress: int
    current_step: Optional[str]
    error_message: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]
    video_filename: Optional[str] = None


class DubbingJobListResponse(BaseModel):
    """List of dubbing jobs owned by the user."""

    jobs: List[DubbingJobResponse]
    total: int


class DashboardSummaryResponse(BaseModel):
    """Dashboard metrics for the authenticated user."""

    total_videos_processed: int
    completed_dubbing_jobs: int
    processing_jobs: int
    storage_used_bytes: int
    storage_quota_bytes: int
    available_storage_bytes: int
    recent_jobs: List[DubbingJobResponse]


class ExtractedAudioInfoResponse(BaseModel):
    """Metadata for Phase 3 extracted original and 16 kHz mono ASR audio tracks."""

    job_id: int
    available: bool
    duration: Optional[float] = None
    original_sample_rate: Optional[int] = None
    original_channels: Optional[int] = None
    asr_sample_rate: Optional[int] = None
    asr_channels: Optional[int] = None
    peak_dbfs: Optional[float] = None
    rms_dbfs: Optional[float] = None
    is_silent: Optional[bool] = None


class SpeechSegmentResponse(BaseModel):
    """Timestamped original transcript segment returned to the frontend editor."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    speaker_id: int
    speaker_label: str
    segment_index: int
    start_time: float
    end_time: float
    original_text: str
    confidence: Optional[float] = None
    is_edited: bool


class SpeechSegmentUpdateRequest(BaseModel):
    """Editable transcript and speaker assignment fields for a single speech segment."""

    original_text: Optional[str] = Field(None, min_length=1, max_length=5000)
    start_time: Optional[float] = Field(None, ge=0.0)
    end_time: Optional[float] = Field(None, gt=0.0)
    speaker_id: Optional[int] = None

    @model_validator(mode="after")
    def validate_time_bounds(self) -> "SpeechSegmentUpdateRequest":
        if (
            self.start_time is not None
            and self.end_time is not None
            and self.end_time <= self.start_time
        ):
            raise ValueError("end_time must be greater than start_time.")
        return self


class TranscriptResponse(BaseModel):
    """Full editable transcript for a dubbing job."""

    job_id: int
    source_language: Optional[str] = None
    status: str
    segments: List[SpeechSegmentResponse]
    total_segments: int
