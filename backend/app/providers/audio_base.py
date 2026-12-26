"""Abstract base interface for AI music generation API providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class AudioGenerationResult:
    audio_bytes: bytes
    mime_type: str
    extension: str
    provider_name: str
    provider_job_id: Optional[str] = None
    duration_sec: Optional[int] = None


class AudioProviderBase(ABC):
    """Unified contract allowing drop-in switching between audio generation APIs."""

    name: str = "base"

    @abstractmethod
    async def generate_audio(
        self,
        prompt: str,
        duration_sec: int,
        bpm: int = 90,
        key_signature: str = "A minor",
        negative_prompt: str = "",
        genres: Optional[List[str]] = None,
        instruments: Optional[List[str]] = None,
        intensity_score: int = 5,
        rhythm: str = "",
        seed_key: str = "",
    ) -> AudioGenerationResult:
        """Generate background audio bytes from a text prompt and optional structured hints."""
