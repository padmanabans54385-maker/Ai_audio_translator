"""Dedicated international language registry with strict model-capability validation."""

from typing import Dict, List, Optional, Tuple

from backend.app.schemas.language import LanguageEntry

# International language registry derived from:
# - ASR: Faster-Whisper (Whisper multilingual coverage)
# - Translation: google/madlad400-3b-mt (Apache 2.0)
# - TTS / Voice Cloning: resemble-ai/chatterbox multilingual (~23 supported languages)
#
# Never advertise all 400+ MADLAD-400 languages as dubbing-ready automatically.
LANGUAGE_REGISTRY: List[LanguageEntry] = [
    LanguageEntry(
        code="en",
        name="English",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="es",
        name="Spanish",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="fr",
        name="French",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="de",
        name="German",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="pt",
        name="Portuguese",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="it",
        name="Italian",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="ru",
        name="Russian",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="ar",
        name="Arabic",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="zh",
        name="Chinese (Mandarin)",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="ja",
        name="Japanese",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="ko",
        name="Korean",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="nl",
        name="Dutch",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="tr",
        name="Turkish",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="pl",
        name="Polish",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="sv",
        name="Swedish",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="da",
        name="Danish",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="fi",
        name="Finnish",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="el",
        name="Greek",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="he",
        name="Hebrew",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="ms",
        name="Malay",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="no",
        name="Norwegian",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="sw",
        name="Swahili",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Supported by Faster-Whisper, MADLAD-400-3B-MT, and Chatterbox Multilingual.",
    ),
    LanguageEntry(
        code="hi",
        name="Hindi",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=True,
        voice_cloning_available=True,
        validation_status="candidate",
        notes="Uses international models (Whisper + MADLAD-400 + Chatterbox Multilingual); requires pair validation.",
    ),
    LanguageEntry(
        code="id",
        name="Indonesian",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=False,
        voice_cloning_available=False,
        validation_status="translation_only",
        notes="Supported for ASR and MADLAD-400 translation; not in Chatterbox Multilingual TTS list.",
    ),
    LanguageEntry(
        code="th",
        name="Thai",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=False,
        voice_cloning_available=False,
        validation_status="translation_only",
        notes="Supported for ASR and MADLAD-400 translation; not in Chatterbox Multilingual TTS list.",
    ),
    LanguageEntry(
        code="vi",
        name="Vietnamese",
        translation_available=True,
        speech_recognition_available=True,
        voice_generation_available=False,
        voice_cloning_available=False,
        validation_status="translation_only",
        notes="Supported for ASR and MADLAD-400 translation; not in Chatterbox Multilingual TTS list.",
    ),
]

_BY_CODE: Dict[str, LanguageEntry] = {entry.code: entry for entry in LANGUAGE_REGISTRY}


def list_languages() -> List[LanguageEntry]:
    """Return all registered international languages."""
    return list(LANGUAGE_REGISTRY)


def get_language(code: str) -> Optional[LanguageEntry]:
    """Look up a language entry by normalized ISO code."""
    return _BY_CODE.get(code.strip().lower())


def validate_language_pair(
    source_language: Optional[str], target_language: str
) -> Tuple[bool, Optional[str]]:
    """Validate whether a source -> target dubbing job can run on the international pipeline."""
    normalized_source = (source_language or "auto").strip().lower()
    normalized_target = target_language.strip().lower()

    if normalized_source != "auto":
        src_entry = get_language(normalized_source)
        if src_entry is None:
            return False, f"Source language '{source_language}' is not in the supported language registry."
        if not (src_entry.speech_recognition_available and src_entry.translation_available):
            return False, f"Source language '{src_entry.name}' does not support both ASR and translation."

    tgt_entry = get_language(normalized_target)
    if tgt_entry is None:
        return (
            False,
            f"Target language '{target_language}' is not supported by the international dubbing registry.",
        )
    if not tgt_entry.translation_available:
        return False, f"Target language '{tgt_entry.name}' is not supported by the translation model."
    if not (tgt_entry.voice_generation_available and tgt_entry.voice_cloning_available):
        return (
            False,
            f"Target language '{tgt_entry.name}' ({tgt_entry.code}) is not supported by the Chatterbox Multilingual voice generation model.",
        )

    if normalized_source != "auto" and normalized_source == normalized_target:
        return False, "Source language and target language must be different."

    return True, None
