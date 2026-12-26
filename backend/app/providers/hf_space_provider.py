"""Hugging Face Space (Gradio SDK) adapter for Meta MusicGen.

Targets the actual `multimodalart/MusicGen` Gradio API endpoint (`/run/predict_full`,
invoked via `gradio_client` with `api_name="/predict_full"`):
  - Inputs: model, model_path, decoder, text, melody, duration, topk, topp, temperature, cfg_coef
  - Outputs: two file outputs (`output`, `output_1`) — the adapter inspects both and selects
    the valid RIFF/WAVE audio file, never assuming output order blindly.

Keeps `AUDIO_PROVIDER=mock` as the safe default and NEVER labels fallback mock audio as
real MusicGen output.
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
import wave
from typing import Any, List, Optional, Tuple
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings
from app.core.exceptions import ExternalServiceError
from app.providers.audio_base import AudioGenerationResult, AudioProviderBase
from app.providers.mock_provider import MockAudioProvider

logger = logging.getLogger(__name__)

MAX_WAV_BYTES = 25 * 1024 * 1024  # 25 MB safety guard

# Actual multimodalart/MusicGen `/run/predict_full` defaults
MUSICGEN_API_NAME = "/predict_full"
DEFAULT_MUSICGEN_MODEL = "facebook/musicgen-small"
DEFAULT_MUSICGEN_MODEL_PATH = ""
DEFAULT_MUSICGEN_DECODER = "Default"
DEFAULT_MUSICGEN_TOPK = 250
DEFAULT_MUSICGEN_TOPP = 0.0
DEFAULT_MUSICGEN_TEMPERATURE = 1.0
DEFAULT_MUSICGEN_CFG_COEF = 3.0


def validate_wav_bytes(audio_bytes: bytes) -> int:
    """Validate RIFF/WAVE header & frames and return rounded duration in seconds."""
    if not audio_bytes:
        raise ExternalServiceError(
            message="Hugging Face Space returned empty audio data.",
            code="HF_SPACE_INVALID_AUDIO",
            status_code=502,
        )
    if len(audio_bytes) > MAX_WAV_BYTES:
        raise ExternalServiceError(
            message="Hugging Face Space returned an audio file exceeding the 25 MB safety limit.",
            code="HF_SPACE_AUDIO_TOO_LARGE",
            status_code=502,
        )
    if len(audio_bytes) < 44 or audio_bytes[:4] != b"RIFF" or audio_bytes[8:12] != b"WAVE":
        raise ExternalServiceError(
            message="Hugging Face Space returned invalid WAV audio data.",
            code="HF_SPACE_INVALID_AUDIO",
            status_code=502,
        )
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            if frames <= 0 or rate <= 0:
                raise ValueError("Empty WAV stream.")
            return max(1, int(round(frames / rate)))
    except (wave.Error, EOFError, ValueError) as exc:
        raise ExternalServiceError(
            message=f"Hugging Face Space returned corrupted WAV audio: {exc}",
            code="HF_SPACE_INVALID_AUDIO",
            status_code=502,
        ) from exc


def _classify_space_error(exc: Exception) -> ExternalServiceError:
    """Translate common Gradio / Hugging Face Space failures into clear domain errors."""
    if isinstance(exc, ExternalServiceError):
        return exc
    msg = str(exc)
    lower = msg.lower()
    if any(tok in lower for tok in ("unauthorized", "forbidden", "authentication", "invalid token", "401", "403")):
        return ExternalServiceError(
            message="Hugging Face Space requires valid authentication. Check HF_TOKEN in backend/.env.",
            code="HF_SPACE_AUTH_REQUIRED",
            status_code=401,
        )
    if any(tok in lower for tok in ("quota", "zerogpu", "daily limit", "rate limit", "429")):
        return ExternalServiceError(
            message="Hugging Face ZeroGPU daily quota or rate limit exceeded. Try again later or use mock audio.",
            code="HF_SPACE_QUOTA_EXCEEDED",
            status_code=429,
        )
    if any(tok in lower for tok in ("queue is full", "busy", "too many requests")):
        return ExternalServiceError(
            message="Hugging Face Space queue is currently full. Please retry shortly.",
            code="HF_SPACE_QUEUE_FULL",
            status_code=503,
        )
    if any(tok in lower for tok in ("sleeping", "paused", "unavailable", "not found", "404", "503", "connection", "connecterror")):
        return ExternalServiceError(
            message="Hugging Face Space is currently unavailable or sleeping.",
            code="HF_SPACE_UNAVAILABLE",
            status_code=503,
        )
    if any(tok in lower for tok in ("timed out", "timeout")):
        return ExternalServiceError(
            message="Hugging Face Space request timed out.",
            code="HF_SPACE_TIMEOUT",
            status_code=504,
        )
    return ExternalServiceError(
        message=f"Hugging Face Space generation failed: {msg[:240]}",
        code="HF_SPACE_ERROR",
        status_code=502,
    )


def _download_remote_file(url: str) -> bytes:
    """Safely download a Gradio file output URL with strict scheme and size checks."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ExternalServiceError(
            message="Unsupported audio URL scheme returned by Hugging Face Space.",
            code="HF_SPACE_INVALID_AUDIO",
            status_code=502,
        )
    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        with client.stream("GET", url) as resp:
            if resp.status_code >= 400:
                raise ExternalServiceError(
                    message=f"Failed to download generated audio from Space (HTTP {resp.status_code}).",
                    code="HF_SPACE_DOWNLOAD_FAILED",
                    status_code=502,
                )
            chunks: List[bytes] = []
            total = 0
            for chunk in resp.iter_bytes():
                total += len(chunk)
                if total > MAX_WAV_BYTES:
                    raise ExternalServiceError(
                        message="Downloaded audio exceeds the 25 MB safety limit.",
                        code="HF_SPACE_AUDIO_TOO_LARGE",
                        status_code=502,
                    )
                chunks.append(chunk)
            return b"".join(chunks)


def _read_single_output_bytes(item: Any) -> Optional[bytes]:
    """Resolve one Gradio output item (bytes, file path, file dict, or HTTP URL) into bytes."""
    if item is None:
        return None
    if isinstance(item, (bytes, bytearray)):
        return bytes(item)
    if isinstance(item, dict):
        if item.get("path"):
            return _read_single_output_bytes(item["path"])
        if item.get("url"):
            return _read_single_output_bytes(item["url"])
        return None
    if isinstance(item, str):
        stripped = item.strip()
        if not stripped:
            return None
        if stripped.startswith(("http://", "https://")):
            return _download_remote_file(stripped)
        if os.path.isfile(stripped):
            size = os.path.getsize(stripped)
            if size > MAX_WAV_BYTES:
                raise ExternalServiceError(
                    message="Hugging Face Space returned an audio file exceeding the 25 MB safety limit.",
                    code="HF_SPACE_AUDIO_TOO_LARGE",
                    status_code=502,
                )
            with open(stripped, "rb") as f:
                return f.read()
    return None


def _extract_wav_from_outputs(result: Any) -> Tuple[bytes, int]:
    """Inspect both MusicGen outputs (`output`, `output_1`) and return the valid WAV bytes & duration."""
    candidates: List[Any]
    if isinstance(result, dict) and ("output" in result or "output_1" in result):
        candidates = [result.get("output_1"), result.get("output")]
    elif isinstance(result, (tuple, list)):
        candidates = list(result)
    else:
        candidates = [result]

    last_error: Optional[ExternalServiceError] = None
    for item in candidates:
        raw_bytes = _read_single_output_bytes(item)
        if raw_bytes is None:
            continue
        try:
            duration = validate_wav_bytes(raw_bytes)
            return raw_bytes, duration
        except ExternalServiceError as exc:
            last_error = exc

    if last_error is not None:
        raise last_error
    raise ExternalServiceError(
        message="Hugging Face Space did not return a valid WAV audio output in `output` or `output_1`.",
        code="HF_SPACE_INVALID_AUDIO",
        status_code=502,
    )


class HFSpaceMusicGenProvider(AudioProviderBase):
    """Calls a Gradio-based Hugging Face Space running Meta MusicGen (`/run/predict_full`)."""

    name = "hf_space_musicgen"

    def _invoke_gradio_sync(
        self,
        space_id: str,
        token: str,
        prompt: str,
        duration_sec: int,
    ) -> Any:
        """Lazy-imports gradio_client and calls `/predict_full` with actual MusicGen parameters."""
        try:
            from gradio_client import Client
        except ImportError as exc:
            raise ExternalServiceError(
                message=(
                    "The optional 'gradio_client' package is not installed. "
                    "Install it when you are ready to connect a live Hugging Face Space."
                ),
                code="HF_SPACE_CLIENT_MISSING",
                status_code=503,
            ) from exc

        client_kwargs = {"token": token} if token else {}
        client = Client(space_id, **client_kwargs)
        return client.predict(
            DEFAULT_MUSICGEN_MODEL,      # model
            DEFAULT_MUSICGEN_MODEL_PATH, # model_path
            DEFAULT_MUSICGEN_DECODER,    # decoder
            prompt,                      # text
            None,                        # melody (optional file input)
            float(duration_sec),         # duration
            DEFAULT_MUSICGEN_TOPK,       # topk
            DEFAULT_MUSICGEN_TOPP,       # topp
            DEFAULT_MUSICGEN_TEMPERATURE,# temperature
            DEFAULT_MUSICGEN_CFG_COEF,   # cfg_coef
            api_name=MUSICGEN_API_NAME,
        )

    async def _fallback_to_mock(
        self,
        reason: str,
        prompt: str,
        duration_sec: int,
        bpm: int,
        key_signature: str,
        negative_prompt: str,
        genres: Optional[List[str]],
        instruments: Optional[List[str]],
        intensity_score: int,
        rhythm: str,
        seed_key: str,
    ) -> AudioGenerationResult:
        """Run MockAudioProvider explicitly preserving `provider_name='mock'`."""
        logger.warning("Falling back from hf_space_musicgen to MockAudioProvider: %s", reason)
        mock_result = await MockAudioProvider().generate_audio(
            prompt=prompt,
            duration_sec=duration_sec,
            bpm=bpm,
            key_signature=key_signature,
            negative_prompt=negative_prompt,
            genres=genres,
            instruments=instruments,
            intensity_score=intensity_score,
            rhythm=rhythm,
            seed_key=seed_key,
        )
        # Never disguise mock fallback as real MusicGen output
        mock_result.provider_name = "mock"
        return mock_result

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
        space_id = (settings.HF_SPACE_ID or "").strip()
        token = (settings.HF_TOKEN or "").strip()
        max_dur = max(5, min(60, int(settings.HF_SPACE_MAX_DURATION_SEC)))
        clamped_duration = max(5, min(max_dur, int(duration_sec)))
        fallback_duration = max(5, min(60, int(duration_sec)))
        timeout_sec = max(5.0, float(settings.HF_SPACE_TIMEOUT_SECONDS))

        fallback_args = dict(
            prompt=prompt,
            duration_sec=fallback_duration,
            bpm=bpm,
            key_signature=key_signature,
            negative_prompt=negative_prompt,
            genres=genres,
            instruments=instruments,
            intensity_score=intensity_score,
            rhythm=rhythm,
            seed_key=seed_key,
        )

        if not space_id:
            err = ExternalServiceError(
                message="HF_SPACE_ID is not configured in backend/.env.",
                code="HF_SPACE_NOT_CONFIGURED",
                status_code=503,
            )
            if settings.HF_SPACE_FALLBACK_TO_MOCK:
                return await self._fallback_to_mock(err.message, **fallback_args)
            raise err

        try:
            raw_result = await asyncio.wait_for(
                asyncio.to_thread(
                    self._invoke_gradio_sync,
                    space_id,
                    token,
                    prompt.strip(),
                    clamped_duration,
                ),
                timeout=timeout_sec,
            )
            audio_bytes, actual_duration = await asyncio.to_thread(
                _extract_wav_from_outputs, raw_result
            )
            return AudioGenerationResult(
                audio_bytes=audio_bytes,
                mime_type="audio/wav",
                extension="wav",
                provider_name=self.name,
                provider_job_id=f"hf:{space_id}:{MUSICGEN_API_NAME}",
                duration_sec=actual_duration,
            )
        except asyncio.TimeoutError as exc:
            err = ExternalServiceError(
                message=f"Hugging Face Space request timed out after {int(timeout_sec)}s.",
                code="HF_SPACE_TIMEOUT",
                status_code=504,
            )
            if settings.HF_SPACE_FALLBACK_TO_MOCK:
                return await self._fallback_to_mock(err.message, **fallback_args)
            logger.warning(
                "HF Space failed (%s) and HF_SPACE_FALLBACK_TO_MOCK is False; propagating error.",
                err.code,
            )
            raise err from exc
        except Exception as exc:
            err = _classify_space_error(exc)
            if settings.HF_SPACE_FALLBACK_TO_MOCK:
                return await self._fallback_to_mock(err.message, **fallback_args)
            logger.warning(
                "HF Space failed (%s) and HF_SPACE_FALLBACK_TO_MOCK is False; propagating error.",
                err.code,
            )
            raise err from exc
