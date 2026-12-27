"""Schemas for mood analysis, musical recommendations, concepts, and prompts."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.core.languages import normalize_language


class CompositionPreferences(BaseModel):
    duration_sec: int = Field(default=30, ge=5, le=120)
    vocal_mode: Literal["instrumental", "vocal", "hybrid"] = "instrumental"
    preferred_genre: Optional[str] = Field(default=None, max_length=60)
    preferred_instruments: Optional[List[str]] = None
    preferred_tempo_bpm: Optional[int] = Field(default=None, ge=40, le=200)
    preferred_intensity: Optional[int] = Field(default=None, ge=1, le=10)
    num_concepts: int = Field(default=3, ge=1, le=4)


class AnalyzeRequest(BaseModel):
    description: str = Field(
        ...,
        min_length=8,
        max_length=2000,
        description="Describe the scene, situation, mood, or atmosphere.",
    )
    scene_title: Optional[str] = Field(default=None, max_length=120)
    desired_mood_hint: Optional[str] = Field(default=None, max_length=120)
    input_source: Optional[Literal["text", "mood", "guided"]] = Field(default="text")
    language: str = Field(
        default="en",
        description="Preferred language for user-facing analysis (audio_prompt stays English). Unsupported values fall back to 'en'.",
    )

    @field_validator("language", mode="before")
    @classmethod
    def _normalize_lang(cls, v: object) -> str:
        return normalize_language(str(v) if v is not None else None)
    preferences: CompositionPreferences = Field(default_factory=CompositionPreferences)
    project_id: Optional[str] = None
    scene_id: Optional[str] = None


class RegenerateConceptsRequest(BaseModel):
    num_concepts: int = Field(default=3, ge=1, le=4)
    direction_note: Optional[str] = Field(
        default=None,
        max_length=300,
        description="Optional steering note, e.g., 'more electronic and energetic'.",
    )
    exclude_genres: List[str] = Field(default_factory=list)


class RefinePromptRequest(BaseModel):
    concept_id: str
    feedback: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="Natural-language tweak, e.g., 'darker, add cello, 15 BPM slower'.",
    )


class EmotionProfile(BaseModel):
    primary: str
    secondary: List[str] = Field(default_factory=list)
    sentiment: str = "neutral"
    valence: float = Field(default=0.5, ge=0.0, le=1.0)
    arousal: float = Field(default=0.5, ge=0.0, le=1.0)
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)


class MusicalParams(BaseModel):
    tempo_bpm: int = Field(default=90, ge=40, le=200)
    tempo_label: str = "Moderato"
    rhythm: str = "Steady pulse"
    intensity: Literal["Low", "Medium-Low", "Medium", "Medium-High", "High"] = "Medium"
    intensity_score: int = Field(default=5, ge=1, le=10)
    key_signature: str = "A minor"
    time_signature: str = "4/4"


class MusicConcept(BaseModel):
    concept_id: str
    title: str
    style_label: str
    rationale: str
    genres: List[str] = Field(default_factory=list)
    instruments: List[str] = Field(default_factory=list)
    musical_params: MusicalParams
    audio_prompt: str
    user_prompt: Optional[str] = None
    negative_prompt: str = "vocals, speech, distortion, clipping"


class RagContextRef(BaseModel):
    kb_id: str
    category: str
    title: str
    score: float


class CompositionMetadata(BaseModel):
    suggested_title: str
    tags: List[str] = Field(default_factory=list)
    use_cases: List[str] = Field(default_factory=list)
    mood_summary: Optional[str] = None
    language: str = "en"
    model_used: str = "openai/gpt-oss-120b"
    embedding_model: str = "all-MiniLM-L6-v2"
    rag_mode: str = "faiss"
    prompt_version: str = "v1.0"


class CompositionResponse(BaseModel):
    id: str
    user_id: str
    project_id: Optional[str] = None
    scene_id: Optional[str] = None
    input_text: str
    scene_title: Optional[str] = None
    language: str = "en"
    input_preferences: CompositionPreferences
    emotions: EmotionProfile
    rag_context_refs: List[RagContextRef] = Field(default_factory=list)
    concepts: List[MusicConcept]
    metadata: CompositionMetadata
    created_at: datetime
