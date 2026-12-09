"""Pydantic schemas for speaker diarization and management."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class SpeakerResponse(BaseModel):
    """Speaker profile with voice sample availability and consent state."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    speaker_label: str
    speaker_name: Optional[str] = None
    has_reference_audio: bool
    segment_count: int
    consent_status: str
    consent_declaration: Optional[str] = None
    consent_timestamp: Optional[datetime] = None
    created_at: datetime


class SpeakersListResponse(BaseModel):
    """List of speakers for a dubbing job."""

    job_id: int
    speakers: List[SpeakerResponse]
    total: int


class SpeakerUpdateRequest(BaseModel):
    """Update speaker display name or voice cloning authorization status."""

    speaker_name: Optional[str] = Field(None, min_length=1, max_length=120)
    consent_status: Optional[Literal["pending", "authorized", "revoked"]] = None
    consent_declaration: Optional[str] = Field(None, max_length=1000)


class SpeakerMergeRequest(BaseModel):
    """Merge a duplicate speaker profile into a target speaker profile."""

    source_speaker_id: int
    target_speaker_id: int


class SpeakerSplitRequest(BaseModel):
    """Separate selected speech segments from a speaker into a new speaker profile."""

    source_speaker_id: int
    segment_ids: List[int] = Field(..., min_length=1)
    new_speaker_name: Optional[str] = Field(None, min_length=1, max_length=120)
