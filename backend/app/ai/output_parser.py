"""Parses and validates Groq JSON responses with safe fallback normalization."""

import json
import re
from typing import Any, Dict, List

from app.ai.prompt_templates import PROMPT_VERSION
from app.core.languages import (
    build_english_fallback_audio_prompt,
    is_english_audio_prompt,
    normalize_language,
)
from app.models.composition_schemas import (
    CompositionMetadata,
    EmotionProfile,
    MusicConcept,
    MusicalParams,
)

_ALLOWED_INTENSITIES = ("Low", "Medium-Low", "Medium", "Medium-High", "High")
_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    match = _FENCE_RE.search(text)
    if match:
        return match.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def parse_json_object(raw: str) -> Dict[str, Any]:
    """Extract and parse a JSON object from LLM text."""
    cleaned = _strip_json_fences(raw)
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("LLM output must be a JSON object.")
    return data


def _clamp_float(val: Any, default: float = 0.5, lo: float = 0.0, hi: float = 1.0) -> float:
    try:
        return round(max(lo, min(hi, float(val))), 3)
    except (TypeError, ValueError):
        return default


def _clamp_int(val: Any, default: int, lo: int, hi: int) -> int:
    try:
        return max(lo, min(hi, int(round(float(val)))))
    except (TypeError, ValueError):
        return default


def _normalize_intensity(raw_intensity: Any, score: int) -> str:
    if isinstance(raw_intensity, str):
        for option in _ALLOWED_INTENSITIES:
            if raw_intensity.strip().lower() == option.lower():
                return option
    if score <= 2:
        return "Low"
    if score <= 4:
        return "Medium-Low"
    if score <= 6:
        return "Medium"
    if score <= 8:
        return "Medium-High"
    return "High"


def _ensure_str_list(val: Any, fallback: List[str] | None = None, limit: int = 8) -> List[str]:
    if isinstance(val, list):
        items = [str(item).strip() for item in val if str(item).strip()]
        return items[:limit] if items else (fallback or [])
    if isinstance(val, str) and val.strip():
        return [val.strip()]
    return fallback or []


def normalize_concept(raw: Dict[str, Any], index: int = 1) -> MusicConcept:
    """Validate and normalize a single concept dictionary into MusicConcept."""
    mp = raw.get("musical_params") if isinstance(raw.get("musical_params"), dict) else {}
    bpm = _clamp_int(mp.get("tempo_bpm"), default=90, lo=40, hi=200)
    intensity_score = _clamp_int(mp.get("intensity_score"), default=5, lo=1, hi=10)
    intensity = _normalize_intensity(mp.get("intensity"), intensity_score)

    musical_params = MusicalParams(
        tempo_bpm=bpm,
        tempo_label=str(mp.get("tempo_label") or "Moderato").strip()[:60],
        rhythm=str(mp.get("rhythm") or "Steady balanced pulse").strip()[:180],
        intensity=intensity,  # type: ignore[arg-type]
        intensity_score=intensity_score,
        key_signature=str(mp.get("key_signature") or "A minor").strip()[:40],
        time_signature=str(mp.get("time_signature") or "4/4").strip()[:16],
    )

    concept_id = str(raw.get("concept_id") or f"c{index}").strip()[:20]
    genres = _ensure_str_list(raw.get("genres"), ["Ambient"], limit=4)
    instruments = _ensure_str_list(raw.get("instruments"), ["Piano", "Strings"], limit=6)
    audio_prompt = str(raw.get("audio_prompt") or "").strip()
    if not audio_prompt or not is_english_audio_prompt(audio_prompt):
        audio_prompt = build_english_fallback_audio_prompt(
            genres=genres,
            instruments=instruments,
            bpm=bpm,
            key_signature=musical_params.key_signature,
            rhythm=musical_params.rhythm,
        )

    negative_prompt = str(raw.get("negative_prompt") or "").strip()
    if not negative_prompt or not is_english_audio_prompt(negative_prompt):
        negative_prompt = "vocals, speech, distortion, clipping"

    raw_user_prompt = str(raw.get("user_prompt") or "").strip()
    user_prompt = raw_user_prompt[:900] if raw_user_prompt else audio_prompt[:900]

    return MusicConcept(
        concept_id=concept_id,
        title=str(raw.get("title") or f"Concept {index}").strip()[:100],
        style_label=str(raw.get("style_label") or "Cinematic").strip()[:50],
        rationale=str(raw.get("rationale") or "Matched to the emotional tone of the scene.").strip()[:400],
        genres=genres,
        instruments=instruments,
        musical_params=musical_params,
        audio_prompt=audio_prompt[:900],
        user_prompt=user_prompt,
        negative_prompt=negative_prompt[:250],
    )


def parse_composition_payload(
    raw_text: str,
    model_used: str,
    embedding_model: str,
    rag_mode: str,
    language: str = "en",
) -> tuple[EmotionProfile, List[MusicConcept], CompositionMetadata]:
    """Parse raw Groq text into validated EmotionProfile, MusicConcepts, and CompositionMetadata."""
    data = parse_json_object(raw_text)

    raw_emotions = data.get("emotions") if isinstance(data.get("emotions"), dict) else {}
    emotions = EmotionProfile(
        primary=str(raw_emotions.get("primary") or "Reflective").strip()[:50],
        secondary=_ensure_str_list(raw_emotions.get("secondary"), ["Atmospheric"], limit=5),
        sentiment=str(raw_emotions.get("sentiment") or "neutral").strip()[:40],
        valence=_clamp_float(raw_emotions.get("valence"), default=0.5),
        arousal=_clamp_float(raw_emotions.get("arousal"), default=0.5),
        confidence=_clamp_float(raw_emotions.get("confidence"), default=0.85),
    )

    raw_concepts = data.get("concepts") if isinstance(data.get("concepts"), list) else []
    concepts = [
        normalize_concept(item, index=idx)
        for idx, item in enumerate(raw_concepts, start=1)
        if isinstance(item, dict)
    ]
    if not concepts:
        raise ValueError("LLM returned no valid music concepts.")

    raw_meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    metadata = CompositionMetadata(
        suggested_title=str(raw_meta.get("suggested_title") or concepts[0].title).strip()[:100],
        tags=_ensure_str_list(raw_meta.get("tags"), ["ai-music", "scene-score"], limit=12),
        use_cases=_ensure_str_list(raw_meta.get("use_cases"), ["background score"], limit=6),
        mood_summary=str(raw_meta.get("mood_summary") or "").strip()[:240] or None,
        language=normalize_language(language),
        model_used=model_used,
        embedding_model=embedding_model,
        rag_mode=rag_mode,
        prompt_version=PROMPT_VERSION,
    )

    return emotions, concepts, metadata
