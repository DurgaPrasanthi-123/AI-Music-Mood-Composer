"""Schemas for async AI audio generation jobs."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

JobStatus = Literal["queued", "processing", "completed", "failed"]


class AudioGenerateRequest(BaseModel):
    composition_id: str
    concept_id: str
    prompt_override: Optional[str] = Field(default=None, max_length=1000)
    duration_sec: Optional[int] = Field(default=None, ge=5, le=60)
    title: Optional[str] = Field(default=None, max_length=120)
    project_id: Optional[str] = None
    scene_id: Optional[str] = None


class GenerationJobResponse(BaseModel):
    id: str
    user_id: str
    composition_id: str
    concept_id: str
    provider: str
    provider_job_id: Optional[str] = None
    prompt_used: str
    duration_sec: int
    status: JobStatus
    progress_pct: int = 0
    error_message: Optional[str] = None
    track_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
