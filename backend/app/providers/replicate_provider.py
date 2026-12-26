"""Replicate API adapter for Meta MusicGen / Stable Audio cloud inference."""

import asyncio
import logging
from typing import List, Optional

import httpx

from app.core.config import get_settings
from app.core.exceptions import ExternalServiceError
from app.providers.audio_base import AudioGenerationResult, AudioProviderBase

logger = logging.getLogger(__name__)


class ReplicateAudioProvider(AudioProviderBase):
    """Calls Replicate's REST Predictions API with async polling."""

    name = "replicate"
    BASE_URL = "https://api.replicate.com/v1"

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
        if not settings.REPLICATE_API_TOKEN:
            raise ExternalServiceError(
                message="REPLICATE_API_TOKEN is missing in backend/.env.",
                code="AUDIO_PROVIDER_NOT_CONFIGURED",
                status_code=503,
            )

        headers = {
            "Authorization": f"Bearer {settings.REPLICATE_API_TOKEN}",
            "Content-Type": "application/json",
        }
        model_ref = settings.REPLICATE_MUSIC_MODEL
        version = model_ref.split(":", 1)[1] if ":" in model_ref else model_ref
        clamped_duration = max(5, min(30, int(duration_sec)))
        payload = {
            "version": version,
            "input": {
                "prompt": prompt,
                "duration": clamped_duration,
                "model_version": "stereo-melody-large",
                "output_format": "mp3",
            },
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            start_resp = await client.post(
                f"{self.BASE_URL}/predictions",
                headers=headers,
                json=payload,
            )
            if start_resp.status_code >= 400:
                raise ExternalServiceError(
                    message=f"Replicate API error ({start_resp.status_code}): {start_resp.text[:250]}",
                    code="REPLICATE_ERROR",
                )
            prediction = start_resp.json()
            pred_id = prediction.get("id")
            poll_url = prediction.get("urls", {}).get("get") or f"{self.BASE_URL}/predictions/{pred_id}"

            status = prediction.get("status")
            output_url = None
            for _ in range(45):  # up to ~135s
                if status == "succeeded":
                    output = prediction.get("output")
                    output_url = output[0] if isinstance(output, list) else output
                    break
                if status in {"failed", "canceled"}:
                    raise ExternalServiceError(
                        message=f"Replicate generation {status}: {prediction.get('error')}",
                        code="REPLICATE_GENERATION_FAILED",
                    )
                await asyncio.sleep(3.0)
                poll_resp = await client.get(poll_url, headers=headers)
                poll_resp.raise_for_status()
                prediction = poll_resp.json()
                status = prediction.get("status")

            if not output_url:
                raise ExternalServiceError(
                    message="Replicate music generation timed out.",
                    code="REPLICATE_TIMEOUT",
                )

            audio_resp = await client.get(output_url)
            audio_resp.raise_for_status()
            content_type = audio_resp.headers.get("content-type", "audio/mpeg")
            ext = "wav" if "wav" in content_type else "mp3"
            return AudioGenerationResult(
                audio_bytes=audio_resp.content,
                mime_type="audio/wav" if ext == "wav" else "audio/mpeg",
                extension=ext,
                provider_name=self.name,
                provider_job_id=pred_id,
                duration_sec=clamped_duration,
            )
