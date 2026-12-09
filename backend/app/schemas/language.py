"""Pydantic schemas for the international language registry."""

from typing import List, Optional

from pydantic import BaseModel


class LanguageEntry(BaseModel):
    """Capability and validation metadata for a single language."""

    code: str
    name: str
    translation_available: bool
    speech_recognition_available: bool
    voice_generation_available: bool
    voice_cloning_available: bool
    validation_status: str
    notes: Optional[str] = None


class LanguagePairValidationResponse(BaseModel):
    """Result of checking a source -> target language pair against model capabilities."""

    source_language: str
    target_language: str
    is_supported: bool
    reason: Optional[str] = None


class LanguagesListResponse(BaseModel):
    """List of registered languages with pipeline capability metadata."""

    languages: List[LanguageEntry]
    total: int


class SupportedPairsResponse(BaseModel):
    """Available source options and supported dubbing target languages."""

    allow_auto_detect_source: bool
    source_languages: List[LanguageEntry]
    target_languages: List[LanguageEntry]
    translation_only_languages: List[LanguageEntry]
