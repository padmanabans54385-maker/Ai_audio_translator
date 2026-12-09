"""International language registry API routes."""

from fastapi import APIRouter, Query

from backend.app.schemas.language import (
    LanguagePairValidationResponse,
    LanguagesListResponse,
    SupportedPairsResponse,
)
from backend.app.services.language_registry import (
    list_languages,
    validate_language_pair,
)

router = APIRouter(prefix="/api/languages", tags=["languages"])


@router.get("", response_model=LanguagesListResponse)
def get_languages() -> LanguagesListResponse:
    """List all languages in the DubStudio AI registry with capability flags."""
    languages = list_languages()
    return LanguagesListResponse(languages=languages, total=len(languages))


@router.get("/supported-pairs", response_model=SupportedPairsResponse)
def get_supported_pairs() -> SupportedPairsResponse:
    """Return source-capable and full dubbing-capable target languages."""
    all_langs = list_languages()
    source_languages = [
        lang
        for lang in all_langs
        if lang.speech_recognition_available and lang.translation_available
    ]
    target_languages = [
        lang
        for lang in all_langs
        if lang.translation_available
        and lang.voice_generation_available
        and lang.voice_cloning_available
    ]
    translation_only = [
        lang
        for lang in all_langs
        if lang.translation_available and not lang.voice_generation_available
    ]
    return SupportedPairsResponse(
        allow_auto_detect_source=True,
        source_languages=source_languages,
        target_languages=target_languages,
        translation_only_languages=translation_only,
    )


@router.get("/validate-pair", response_model=LanguagePairValidationResponse)
def check_language_pair(
    source_language: str = Query(default="auto"),
    target_language: str = Query(...),
) -> LanguagePairValidationResponse:
    """Validate whether a specific source -> target pair is supported for dubbing."""
    supported, reason = validate_language_pair(source_language, target_language)
    return LanguagePairValidationResponse(
        source_language=source_language.strip().lower(),
        target_language=target_language.strip().lower(),
        is_supported=supported,
        reason=reason,
    )
