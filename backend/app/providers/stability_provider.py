"""Stability AI Stable Audio REST API adapter."""

import uuid
from typing import List, Optional

import httpx

from app.core.config import get_settings
from app.core.exceptions import ExternalServiceError
from app.providers.audio_base import AudioGenerationResult, AudioProviderBase


class StabilityAudioProvider(AudioProviderBase):
    """Calls Stability AI's text-to-audio endpoint."""

    name = "stability"
    ENDPOINT = "https://api.stability.ai/v2beta/audio/stable-audio/generate"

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
        if not settings.STABILITY_API_KEY:
            raise ExternalServiceError(
                message="STABILITY_API_KEY is missing in backend/.env.",
                code="AUDIO_PROVIDER_NOT_CONFIGURED",
                status_code=503,
            )

        headers = {
            "Authorization": f"Bearer {settings.STABILITY_API_KEY}",
            "Accept": "audio/*",
        }
        data = {
            "prompt": prompt,
            "duration": str(max(5, min(60, duration_sec))),
            "output_format": "mp3",
        }
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(self.ENDPOINT, headers=headers, data=data)
            if resp.status_code >= 400:
                raise ExternalServiceError(
                    message=f"Stability Audio API error ({resp.status_code}): {resp.text[:250]}",
                    code="STABILITY_ERROR",
                )
            return AudioGenerationResult(
                audio_bytes=resp.content,
                mime_type="audio/mpeg",
                extension="mp3",
                provider_name=self.name,
                provider_job_id=f"stb_{uuid.uuid4().hex[:12]}",
                duration_sec=duration_sec,
            )
