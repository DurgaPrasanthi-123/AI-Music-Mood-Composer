"""Supported languages, script checks, and English audio-prompt guards for Phase 4."""

from __future__ import annotations

import re
from typing import Dict, List, Literal, Optional

SupportedLanguage = Literal["en", "te", "hi", "ta", "es", "fr"]

SUPPORTED_LANGUAGES: Dict[str, str] = {
    "en": "English",
    "te": "Telugu",
    "hi": "Hindi",
    "ta": "Tamil",
    "es": "Spanish",
    "fr": "French",
}

NATIVE_LANGUAGE_NAMES: Dict[str, str] = {
    "en": "English",
    "te": "తెలుగు",
    "hi": "हिन्दी",
    "ta": "தமிழ்",
    "es": "Español",
    "fr": "Français",
}

# Unicode ranges for Indic scripts supported in Phase 4
_NON_LATIN_RE = re.compile(r"[\u0900-\u097F\u0B80-\u0BFF\u0C00-\u0C7F\u0400-\u04FF\u0600-\u06FF\u4E00-\u9FFF]")
_SPANISH_FRENCH_STOPWORDS = re.compile(
    r"\b(el|la|los|las|una|uno|con|para|pero|sobre|entre|música|suave|triste|"
    r"le|les|des|une|avec|pour|dans|sur|très|douce|musique|ambiance|scène)\b",
    re.IGNORECASE,
)


def normalize_language(value: Optional[str]) -> SupportedLanguage:
    """Normalize a language code or fallback safely to 'en'."""
    if not value:
        return "en"
    code = value.strip().lower().split("-")[0]
    if code in SUPPORTED_LANGUAGES:
        return code  # type: ignore[return-value]
    return "en"


def get_language_name(code: Optional[str]) -> str:
    """Return the English display name for a supported language code."""
    return SUPPORTED_LANGUAGES[normalize_language(code)]


def get_native_language_name(code: Optional[str]) -> str:
    """Return the native-script display name for a supported language code."""
    return NATIVE_LANGUAGE_NAMES[normalize_language(code)]


def has_non_latin_script(text: str) -> bool:
    """Return True if text contains Indic/Cyrillic/Arabic/CJK characters."""
    if not text:
        return False
    return bool(_NON_LATIN_RE.search(text))


def is_english_audio_prompt(prompt: str) -> bool:
    """Validate that an AI music-generation prompt is strictly English (no non-Latin scripts)."""
    cleaned = (prompt or "").strip()
    if not cleaned:
        return False
    if has_non_latin_script(cleaned):
        return False
    # Reject prompts dominated by common Spanish/French prose stopwords
    matches = _SPANISH_FRENCH_STOPWORDS.findall(cleaned)
    words = cleaned.split()
    if words and len(matches) >= 3 and (len(matches) / len(words)) >= 0.15:
        return False
    return True


def build_english_fallback_audio_prompt(
    genres: List[str],
    instruments: List[str],
    bpm: int,
    key_signature: str,
    rhythm: str,
    vocal_mode: str = "instrumental",
) -> str:
    """Build a deterministic, model-ready English audio prompt from structured parameters."""
    genre_str = ", ".join(genres[:3]) if genres else "Cinematic Ambient"
    inst_str = ", ".join(instruments[:4]) if instruments else "Piano, Synth Pad"
    safe_rhythm = rhythm if (rhythm and not has_non_latin_script(rhythm)) else "steady balanced pulse"
    return (
        f"{genre_str} {vocal_mode} at {bpm} BPM in {key_signature}, "
        f"featuring {inst_str}, {safe_rhythm.lower()}, studio quality mix."
    )[:400]
