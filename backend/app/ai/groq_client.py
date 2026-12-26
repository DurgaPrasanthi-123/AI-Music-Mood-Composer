"""Groq Cloud API client wrapper with retries, timeouts, and structured JSON mode."""

import asyncio
import logging
from typing import Tuple

from groq import AsyncGroq

from app.core.config import get_settings
from app.core.exceptions import ExternalServiceError

logger = logging.getLogger(__name__)


class GroqLLMClient:
    """Thin async wrapper around the official Groq Python SDK."""

    def __init__(self) -> None:
        self._client: AsyncGroq | None = None
        self._api_key_used: str = ""

    def _get_client(self) -> AsyncGroq:
        settings = get_settings()
        if not settings.GROQ_API_KEY or settings.GROQ_API_KEY.startswith("your_"):
            raise ExternalServiceError(
                message="GROQ_API_KEY is not configured. Add your Groq key to backend/.env to run live LLM analysis.",
                code="GROQ_NOT_CONFIGURED",
                status_code=503,
            )
        if self._client is None or self._api_key_used != settings.GROQ_API_KEY:
            self._api_key_used = settings.GROQ_API_KEY
            self._client = AsyncGroq(
                api_key=settings.GROQ_API_KEY,
                timeout=settings.GROQ_TIMEOUT_SECONDS,
            )
        return self._client

    @property
    def is_configured(self) -> bool:
        key = get_settings().GROQ_API_KEY
        return bool(key and not key.startswith("your_"))

    async def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 2200,
        use_fast_model: bool = False,
    ) -> Tuple[str, str]:
        """Request a JSON completion from Groq. Returns (content_text, model_used)."""
        settings = get_settings()
        client = self._get_client()
        model = settings.GROQ_MODEL_FAST if use_fast_model else settings.GROQ_MODEL_PRIMARY

        last_err: Exception | None = None
        for attempt in range(2):
            try:
                response = await client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=temperature,
                    max_tokens=max_tokens,
                    response_format={"type": "json_object"},
                )
                content = response.choices[0].message.content or ""
                if not content.strip():
                    raise ValueError("Empty response from Groq LLM.")
                return content, model
            except Exception as exc:
                last_err = exc
                logger.warning("Groq call attempt %d failed (%s): %s", attempt + 1, model, exc.__class__.__name__)
                if attempt == 0:
                    await asyncio.sleep(1.0)
                    # Fallback to fast model on second attempt if primary rate-limited/failed
                    if not use_fast_model and settings.GROQ_MODEL_FAST:
                        model = settings.GROQ_MODEL_FAST

        raise ExternalServiceError(
            message=f"Groq AI request failed: {last_err}",
            code="GROQ_REQUEST_FAILED",
            status_code=502,
        )


groq_client = GroqLLMClient()
