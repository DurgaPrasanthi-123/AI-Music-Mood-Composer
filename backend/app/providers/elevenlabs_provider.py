"""ElevenLabs Music API adapter."""

import uuid
from typing import List, Optional

import httpx

from app.core.config import get_settings
from app.core.exceptions import ExternalServiceError
from app.providers.audio_base import AudioGenerationResult, AudioProviderBase


class ElevenLabsAudioProvider(AudioProviderBase):
    """Calls ElevenLabs' REST music composition endpoint."""

    name = "elevenlabs"
    ENDPOINT = "https://api.elevenlabs.io/v1/music/compose"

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
        settings = get_settings()
        if not settings.ELEVENLABS_API_KEY:
            raise ExternalServiceError(
                message="ELEVENLABS_API_KEY is missing in backend/.env.",
                code="AUDIO_PROVIDER_NOT_CONFIGURED",
                status_code=503,
            )

        headers = {
            "xi-api-key": settings.ELEVENLABS_API_KEY,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        }
        payload = {
            "prompt": prompt,
            "music_length_ms": max(10000, min(60000, duration_sec * 1000)),
            "model_id": settings.ELEVENLABS_MUSIC_MODEL,
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(self.ENDPOINT, headers=headers, json=payload)
            if resp.status_code >= 400:
                raise ExternalServiceError(
                    message=f"ElevenLabs Music API error ({resp.status_code}): {resp.text[:250]}",
                    code="ELEVENLABS_ERROR",
                )
            return AudioGenerationResult(
                audio_bytes=resp.content,
                mime_type="audio/mpeg",
                extension="mp3",
                provider_name=self.name,
                provider_job_id=f"el_{uuid.uuid4().hex[:12]}",
                duration_sec=duration_sec,
            )
