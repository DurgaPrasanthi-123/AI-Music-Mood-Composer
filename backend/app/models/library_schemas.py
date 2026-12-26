"""Schemas for saved tracks, collections, and prompt/generation history."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class TrackStorageInfo(BaseModel):
    backend: str = "gridfs"
    file_id: str
    mime_type: str = "audio/wav"
    file_size_bytes: int = 0
    extension: str = "wav"


class TrackMetadata(BaseModel):
    duration_sec: int
    bpm: int
    key_signature: str
    time_signature: str
    intensity: str
    intensity_score: int
    primary_emotion: str
    secondary_emotions: List[str] = Field(default_factory=list)
    genres: List[str] = Field(default_factory=list)
    instruments: List[str] = Field(default_factory=list)
    provider: str
    ai_generated: bool = True
    attribution: str = "Generated with AI Music Mood and Scene Composer"
    track_kind: str = "scene_concept"  # scene_concept | final_soundtrack
    project_title: Optional[str] = None


class TrackResponse(BaseModel):
    id: str
    user_id: str
    composition_id: str
    concept_id: str
    project_id: Optional[str] = None
    scene_id: Optional[str] = None
    title: str
    prompt_used: str
    storage: TrackStorageInfo
    is_favorite: bool = False
    collection_ids: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    metadata: TrackMetadata
    stream_url: Optional[str] = None
    download_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class TrackUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=120)
    tags: Optional[List[str]] = None
    is_favorite: Optional[bool] = None
    collection_ids: Optional[List[str]] = None


class CollectionCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    description: Optional[str] = Field(default="", max_length=240)
    color: str = Field(default="#6366f1", pattern=r"^#[0-9a-fA-F]{6}$")


class CollectionUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    description: Optional[str] = Field(default=None, max_length=240)
    color: Optional[str] = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")


class CollectionResponse(BaseModel):
    id: str
    user_id: str
    name: str
    description: str = ""
    color: str = "#6366f1"
    track_count: int = 0
    created_at: datetime
    updated_at: datetime


class HistoryItemResponse(BaseModel):
    id: str
    user_id: str
    event_type: str
    input_summary: str
    composition_id: Optional[str] = None
    track_id: Optional[str] = None
    project_id: Optional[str] = None
    scene_id: Optional[str] = None
    detected_emotions: List[str] = Field(default_factory=list)
    selected_prompt: Optional[str] = None
    created_at: datetime
