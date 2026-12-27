"""Versioned prompt templates for Groq Cloud LLM music analysis and composition."""

from typing import List, Optional

from app.core.languages import get_language_name, get_native_language_name, normalize_language

PROMPT_VERSION = "v1.1"

COMPOSER_SYSTEM_PROMPT = """You are an award-winning film, game, and media composer and music supervisor.
Your job is to analyze a user's scene, situation, or mood description, ground your musical reasoning in the retrieved music-theory knowledge base context, and return strictly valid JSON.

Rules:
- Return ONLY a valid JSON object matching the schema below. No markdown fences, no extra prose.
- Emotions must be nuanced and realistic for the description.
- Generate the requested number of DISTINCT alternative music concepts (different genres, sonic palettes, or emotional angles — e.g. classic cinematic, modern electronic/lo-fi, organic minimalist).
- Each concept's `audio_prompt` and `negative_prompt` MUST ALWAYS be written strictly in English (even if the user description or response language is Telugu, Hindi, Tamil, Spanish, or French), concise (1-3 dense sentences, under 400 characters), ready to send directly to an AI music generation API (specify genre, mood, key instruments, BPM, rhythm, key signature, texture, and vocal mode).
- Keep technical identifiers (`tempo_bpm`, `key_signature`, `time_signature`, `intensity`, `genres`, `instruments`) standardized in English / standard musical notation.
- Ground BPM, key/mode, instruments, and intensity in the retrieved RAG knowledge base whenever relevant.
- Clamp `tempo_bpm` between 40 and 200, `intensity_score` between 1 and 10, `valence`/`arousal`/`confidence` between 0.0 and 1.0.
- Allowed `intensity` values: "Low", "Medium-Low", "Medium", "Medium-High", "High".

Required JSON schema:
{
  "emotions": {
    "primary": "string",
    "secondary": ["string", "string", "string"],
    "sentiment": "string (e.g. bittersweet, dark, uplifting, tense, serene)",
    "valence": 0.5,
    "arousal": 0.5,
    "confidence": 0.9
  },
  "concepts": [
    {
      "concept_id": "c1",
      "title": "Evocative concept title",
      "style_label": "Short style tag (e.g. Ambient Sci-Fi)",
      "rationale": "1-2 sentences explaining why this direction fits the scene.",
      "genres": ["Genre 1", "Genre 2"],
      "instruments": ["Instrument 1", "Instrument 2", "Instrument 3", "Instrument 4"],
      "musical_params": {
        "tempo_bpm": 80,
        "tempo_label": "Andante / Moderate",
        "rhythm": "Describe groove, pulse, and percussion feel",
        "intensity": "Medium",
        "intensity_score": 5,
        "key_signature": "D minor",
        "time_signature": "4/4"
      },
      "audio_prompt": "Concise AI-music-API-ready prompt...",
      "user_prompt": "User-facing music-generation prompt in the selected language (same as audio_prompt for English).",
      "negative_prompt": "elements to avoid"
    }
  ],
  "metadata": {
    "suggested_title": "Short track/composition title",
    "tags": ["tag1", "tag2", "tag3", "tag4", "tag5"],
    "use_cases": ["film", "podcast", "game"],
    "mood_summary": "One crisp sentence summarizing the emotional and sonic arc."
  }
}"""


def build_analyze_user_prompt(
    description: str,
    rag_context: str,
    num_concepts: int = 3,
    duration_sec: int = 30,
    vocal_mode: str = "instrumental",
    scene_title: Optional[str] = None,
    desired_mood_hint: Optional[str] = None,
    preferred_genre: Optional[str] = None,
    preferred_instruments: Optional[List[str]] = None,
    preferred_tempo_bpm: Optional[int] = None,
    preferred_intensity: Optional[int] = None,
    continuity_context: Optional[str] = None,
    direction_note: Optional[str] = None,
    exclude_genres: Optional[List[str]] = None,
    language: str = "en",
) -> str:
    """Build a clean, structured user prompt combining input, preferences, RAG, continuity, and language."""
    lang_code = normalize_language(language)
    lang_name = get_language_name(lang_code)
    native_name = get_native_language_name(lang_code)

    parts = [f"Scene / Mood Description:\n{description.strip()}"]

    if scene_title:
        parts.append(f"Scene Title: {scene_title.strip()}")
    if desired_mood_hint:
        parts.append(f"User Mood Hint: {desired_mood_hint.strip()}")

    pref_lines = [
        f"- Generate exactly {num_concepts} distinct alternative music concepts (concept_id: c1..c{num_concepts}).",
        f"- Target duration: {duration_sec} seconds.",
        f"- Vocal mode: {vocal_mode}.",
    ]
    if preferred_genre:
        pref_lines.append(f"- Incorporate or nod to preferred genre in at least one concept: {preferred_genre}.")
    if preferred_instruments:
        pref_lines.append(f"- Consider featuring instruments: {', '.join(preferred_instruments)}.")
    if preferred_tempo_bpm is not None:
        pref_lines.append(f"- Target tempo around {preferred_tempo_bpm} BPM (keep concepts close unless contrasting).")
    if preferred_intensity is not None:
        pref_lines.append(f"- Target emotional energy/intensity around {preferred_intensity}/10.")
    if direction_note:
        pref_lines.append(f"- Creative direction for regeneration: {direction_note}.")
    if exclude_genres:
        pref_lines.append(f"- Avoid repeating these genres: {', '.join(exclude_genres)}.")

    parts.append("Composition Requirements:\n" + "\n".join(pref_lines))

    if continuity_context:
        parts.append(f"Multi-Scene Continuity Context:\n{continuity_context}")

    if lang_code != "en":
        parts.append(
            f"Response Language Rules (CRITICAL):\n"
            f"- Selected user language: {lang_name} ({native_name}, code: {lang_code}).\n"
            f"- Write ALL user-facing descriptions in {lang_name} ({native_name}): "
            f"`emotions.primary`, `emotions.secondary`, `emotions.sentiment`, "
            f"`concepts[].title`, `concepts[].style_label`, `concepts[].rationale`, "
            f"`concepts[].musical_params.tempo_label`, `concepts[].musical_params.rhythm`, "
            f"`concepts[].user_prompt` (user-facing music-generation prompt in {lang_name}), "
            f"`metadata.suggested_title`, `metadata.tags`, `metadata.use_cases`, `metadata.mood_summary`.\n"
            f"- STRICT EXCEPTION: Write `concepts[].audio_prompt` and `concepts[].negative_prompt` "
            f"ONLY in English (never use {lang_name} script in `audio_prompt` or `negative_prompt`).\n"
            f"- Keep technical identifiers in English / standard musical notation: "
            f"`tempo_bpm`, `key_signature`, `time_signature`, `intensity`, `genres`, `instruments`."
        )

    parts.append(f"Retrieved Music Knowledge Base (RAG Context):\n{rag_context}")
    parts.append("Respond with the JSON object only.")
    return "\n\n".join(parts)


REFINE_SYSTEM_PROMPT = """You are an expert AI music prompt engineer and film composer.
Refine an existing music concept's audio generation prompt and parameters based on user feedback.
Return ONLY a valid JSON object matching:
{
  "title": "updated or preserved title",
  "style_label": "short label",
  "rationale": "brief explanation of what changed",
  "genres": ["..."],
  "instruments": ["..."],
  "musical_params": {
    "tempo_bpm": 80,
    "tempo_label": "string",
    "rhythm": "string",
    "intensity": "Low | Medium-Low | Medium | Medium-High | High",
    "intensity_score": 5,
    "key_signature": "string",
    "time_signature": "4/4"
  },
  "audio_prompt": "Concise refined AI-music-API prompt under 400 chars",
  "negative_prompt": "elements to avoid"
}"""


def build_refine_user_prompt(concept_json: str, feedback: str) -> str:
    """Build user prompt for refining a single music concept."""
    return (
        f"Existing Concept:\n{concept_json}\n\n"
        f"User Refinement Request:\n{feedback.strip()}\n\n"
        "Apply the requested changes precisely while keeping the prompt cohesive and ready for an AI music API. "
        "Return JSON only."
    )


CONTINUITY_SYSTEM_PROMPT = """You are an award-winning film and game music supervisor designing scene-to-scene musical transitions.
Given an ordered list of scenes with their moods, emotions, BPM, musical keys, instruments, energy levels, and transition notes, produce a cohesive continuity plan.

Rules:
- Return ONLY a valid JSON object matching the schema below. No markdown fences, no extra prose.
- Provide exactly one transition entry for each consecutive scene pair in order (Scene i -> Scene i+1).
- Allowed `transition_type` values: "crossfade", "smooth_fade", "tempo_ramp", "energy_shift", "harmonic_bridge", "silence_break".
- `recommended_duration_sec` must be an integer between 1 and 8.
- Keep descriptions practical for editors/composers (mention tempo shifts, key/harmonic glue, instrument handoffs, and energy pacing).
- Be honest: these are editing/scoring recommendations, not baked-in audio effects.

Required JSON schema:
{
  "overall_arc_summary": "1-2 sentences summarizing the musical arc across the full project.",
  "transitions": [
    {
      "from_scene_id": "exact id",
      "to_scene_id": "exact id",
      "transition_type": "crossfade",
      "transition_label": "Crossfade",
      "recommended_duration_sec": 3,
      "description": "1-2 practical sentences describing how music should bridge these two scenes.",
      "mixing_steps": ["Step 1", "Step 2"]
    }
  ]
}"""


def build_continuity_user_prompt(
    project_title: str,
    overall_mood: str,
    pairs_summary: str,
    language: str = "en",
) -> str:
    """Build user prompt requesting transition recommendations for consecutive scene pairs."""
    lang_code = normalize_language(language)
    lang_name = get_language_name(lang_code)
    native_name = get_native_language_name(lang_code)
    lang_block = ""
    if lang_code != "en":
        lang_block = (
            f"\n\nResponse Language Rules (CRITICAL):\n"
            f"- Selected user language: {lang_name} ({native_name}, code: {lang_code}).\n"
            f"- Write `overall_arc_summary`, `transitions[].transition_label`, "
            f"`transitions[].description`, and `transitions[].mixing_steps` in {lang_name} ({native_name}).\n"
            f"- Keep `transition_type`, `from_scene_id`, `to_scene_id`, and `recommended_duration_sec` "
            f"in their exact schema enum/ID/integer formats."
        )
    return (
        f"Project: {project_title}\n"
        f"Overall Mood: {overall_mood or 'unspecified'}\n\n"
        f"Ordered Consecutive Scene Pairs:\n{pairs_summary}{lang_block}\n\n"
        "Recommend the best musical transition for every listed pair. Return JSON only."
    )


def build_query_translation_prompt(text: str, source_language: str) -> str:
    """Build a compact prompt to translate non-English RAG queries into English keywords."""
    lang_name = get_language_name(source_language)
    return (
        f"Translate and summarize the following {lang_name} music/scene description into concise "
        "English mood, scene, emotion, genre, and instrument search keywords for vector retrieval.\n"
        'Return ONLY JSON: {"english_query": "..."}\n\n'
        f"Original text:\n{text.strip()}"
    )


def build_image_description_prompt(
    english_description: str,
    language: str,
    user_note: str = "",
) -> str:
    """Build a compact prompt to translate an objective color/lighting description without inventing objects."""
    lang_name = get_language_name(language)
    native_name = get_native_language_name(language)
    note_part = f"\nUser context note (keep its meaning): {user_note.strip()}" if user_note.strip() else ""
    return (
        f"Rewrite the following color-and-lighting mood description into natural {lang_name} ({native_name}).\n"
        "IMPORTANT: Do NOT invent or claim any specific objects, people, or activities not mentioned below.\n"
        'Return ONLY JSON: {"suggested_description": "..."}\n\n'
        f"Description:\n{english_description}{note_part}"
    )
