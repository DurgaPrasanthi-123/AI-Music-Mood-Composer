"""Schemas for multi-scene projects and scene-wise music suggestions."""

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.core.languages import normalize_language

from app.models.composition_schemas import (
    CompositionPreferences,
    CompositionResponse,
    EmotionProfile,
    MusicConcept,
)
from app.models.library_schemas import TrackResponse

ProjectType = Literal["film", "game", "podcast", "video", "general"]
SceneStatus = Literal["not_analyzed", "analyzed", "generating", "completed", "failed"]
TransitionType = Literal[
    "crossfade",
    "smooth_fade",
    "tempo_ramp",
    "energy_shift",
    "harmonic_bridge",
    "silence_break",
]


class ProjectCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = Field(default="", max_length=500)
    project_type: ProjectType = "film"
    overall_mood: Optional[str] = Field(default="", max_length=120)
    language: str = Field(default="en", description="Preferred sequence language (unsupported values fall back to 'en').")

    @field_validator("language", mode="before")
    @classmethod
    def _normalize_lang(cls, v: object) -> str:
        return normalize_language(str(v) if v is not None else None)


class ProjectUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=500)
    project_type: Optional[ProjectType] = None
    overall_mood: Optional[str] = Field(default=None, max_length=120)
    language: Optional[str] = Field(default=None, description="Preferred sequence language (unsupported values fall back to 'en').")

    @field_validator("language", mode="before")
    @classmethod
    def _normalize_lang(cls, v: object) -> Optional[str]:
        if v is None:
            return None
        return normalize_language(str(v))


class SceneCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    description: str = Field(..., min_length=8, max_length=1500)
    target_duration_sec: int = Field(default=30, ge=5, le=180)
    desired_mood_hint: Optional[str] = Field(default="", max_length=120)
    transition_note: Optional[str] = Field(default="", max_length=300)
    order_index: Optional[int] = Field(default=None, ge=1)


class SceneUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, min_length=8, max_length=1500)
    target_duration_sec: Optional[int] = Field(default=None, ge=5, le=180)
    desired_mood_hint: Optional[str] = Field(default=None, max_length=120)
    transition_note: Optional[str] = Field(default=None, max_length=300)
    order_index: Optional[int] = Field(default=None, ge=1)
    selected_track_id: Optional[str] = None


class SceneSuggestRequest(BaseModel):
    preferences: CompositionPreferences = Field(default_factory=CompositionPreferences)
    language: Optional[str] = Field(
        default=None,
        description="Optional language override for this scene (defaults to project language; unsupported values fall back to 'en').",
    )

    @field_validator("language", mode="before")
    @classmethod
    def _normalize_lang(cls, v: object) -> Optional[str]:
        if v is None:
            return None
        return normalize_language(str(v))


class SceneMoodSummary(BaseModel):
    primary_emotion: Optional[str] = None
    intensity_score: Optional[int] = None
    tempo_bpm: Optional[int] = None
    key_signature: Optional[str] = None


class SceneAnalysisSummary(BaseModel):
    composition_id: str
    emotions: EmotionProfile
    concepts: List[MusicConcept] = Field(default_factory=list)
    suggested_title: Optional[str] = None
    mood_summary: Optional[str] = None
    tags: List[str] = Field(default_factory=list)


class SceneJobSummary(BaseModel):
    id: str
    status: str
    progress_pct: int = 0
    provider: str = "mock"
    concept_id: Optional[str] = None
    duration_sec: Optional[int] = None
    error_message: Optional[str] = None
    track_id: Optional[str] = None


class SceneResponse(BaseModel):
    id: str
    project_id: str
    user_id: str
    order_index: int
    title: str
    description: str
    target_duration_sec: int
    desired_mood_hint: Optional[str] = ""
    transition_note: Optional[str] = ""
    latest_composition_id: Optional[str] = None
    selected_track_id: Optional[str] = None
    status: SceneStatus = "not_analyzed"
    mood_summary: Optional[SceneMoodSummary] = None
    analysis: Optional[SceneAnalysisSummary] = None
    latest_job: Optional[SceneJobSummary] = None
    selected_track: Optional[TrackResponse] = None
    concept_jobs: Dict[str, SceneJobSummary] = Field(default_factory=dict)
    concept_tracks: Dict[str, TrackResponse] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class ProjectResponse(BaseModel):
    id: str
    user_id: str
    title: str
    description: str = ""
    project_type: ProjectType = "film"
    overall_mood: str = ""
    language: str = "en"
    scene_count: int = 0
    created_at: datetime
    updated_at: datetime


class SceneTransitionItem(BaseModel):
    from_scene_id: str
    to_scene_id: str
    from_order_index: int
    to_order_index: int
    from_title: str
    to_title: str
    transition_type: TransitionType = "crossfade"
    transition_label: str = "Crossfade"
    recommended_duration_sec: int = Field(default=3, ge=1, le=12)
    bpm_from: Optional[int] = None
    bpm_to: Optional[int] = None
    bpm_delta: Optional[int] = None
    energy_from: Optional[int] = None
    energy_to: Optional[int] = None
    energy_delta: Optional[int] = None
    key_from: Optional[str] = None
    key_to: Optional[str] = None
    key_relationship: Optional[str] = None
    emotion_shift: str = ""
    shared_instruments: List[str] = Field(default_factory=list)
    description: str = ""
    mixing_steps: List[str] = Field(default_factory=list)


class ContinuityPlanResponse(BaseModel):
    project_id: str
    language: str = "en"
    source: Literal["groq", "fallback"] = "fallback"
    model_used: Optional[str] = None
    overall_arc_summary: str = ""
    transitions: List[SceneTransitionItem] = Field(default_factory=list)
    generated_at: datetime


class SoundtrackSceneRef(BaseModel):
    scene_id: str
    order_index: int
    title: str
    track_id: str
    concept_id: Optional[str] = None
    concept_title: Optional[str] = None
    duration_sec: int = 0
    volume_pct: int = Field(default=100, ge=0, le=150)


class AppliedTransition(BaseModel):
    from_scene_id: str
    to_scene_id: str
    from_order_index: int
    to_order_index: int
    transition_type: str
    transition_label: str
    requested_duration_sec: Optional[float] = None
    applied_duration_sec: float = 0.0
    was_clamped: bool = False
    is_custom: bool = False
    note: str = ""


class TransitionOverride(BaseModel):
    transition_type: Optional[TransitionType] = None
    duration_sec: float = Field(..., ge=0.5, le=6.0)


class SoundtrackSettings(BaseModel):
    scene_volumes: Dict[str, int] = Field(default_factory=dict)
    transition_overrides: Dict[str, TransitionOverride] = Field(default_factory=dict)
    updated_at: Optional[datetime] = None


class SoundtrackSettingsUpdateRequest(BaseModel):
    scene_volumes: Dict[str, int] = Field(default_factory=dict)
    transition_overrides: Dict[str, TransitionOverride] = Field(default_factory=dict)


class FinalSoundtrackResponse(BaseModel):
    id: str
    project_id: str
    title: str
    library_track_id: Optional[str] = None
    file_id: str
    mime_type: str = "audio/wav"
    extension: str = "wav"
    file_size_bytes: int = 0
    duration_sec: int = 0
    scene_count: int = 0
    included_scenes: List[SoundtrackSceneRef] = Field(default_factory=list)
    applied_transitions: List[AppliedTransition] = Field(default_factory=list)
    continuity_source: str = "fallback"
    stream_url: Optional[str] = None
    download_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class SoundtrackGenerateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=120)
    scene_volumes: Optional[Dict[str, int]] = None
    transition_overrides: Optional[Dict[str, TransitionOverride]] = None


class ProjectDetailResponse(ProjectResponse):
    scenes: List[SceneResponse] = Field(default_factory=list)
    continuity_plan: Optional[ContinuityPlanResponse] = None
    soundtrack_settings: Optional[SoundtrackSettings] = None
    final_soundtrack: Optional[FinalSoundtrackResponse] = None


class SceneSuggestResponse(BaseModel):
    scene: SceneResponse
    composition: CompositionResponse
