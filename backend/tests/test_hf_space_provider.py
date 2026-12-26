"""Unit tests for Phase 5A: HFSpaceMusicGenProvider adapted for multimodalart/MusicGen."""

import asyncio
import io
import sys
import types
import wave
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.core.exceptions import ExternalServiceError
from app.providers.hf_space_provider import (
    DEFAULT_MUSICGEN_CFG_COEF,
    DEFAULT_MUSICGEN_DECODER,
    DEFAULT_MUSICGEN_MODEL,
    DEFAULT_MUSICGEN_MODEL_PATH,
    DEFAULT_MUSICGEN_TEMPERATURE,
    DEFAULT_MUSICGEN_TOPK,
    DEFAULT_MUSICGEN_TOPP,
    MUSICGEN_API_NAME,
    HFSpaceMusicGenProvider,
    _extract_wav_from_outputs,
    validate_wav_bytes,
)
from app.providers.provider_factory import get_audio_provider


def _make_wav(duration_sec: int = 10, sample_rate: int = 32000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * (duration_sec * sample_rate))
    return buf.getvalue()


def _fake_settings(**overrides):
    defaults = dict(
        AUDIO_PROVIDER="hf_space_musicgen",
        HF_SPACE_ID="multimodalart/MusicGen",
        HF_TOKEN="hf_secret_never_exposed",
        HF_SPACE_MAX_DURATION_SEC=15,
        HF_SPACE_TIMEOUT_SECONDS=10.0,
        HF_SPACE_FALLBACK_TO_MOCK=False,
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_provider_factory_returns_hf_space_provider() -> None:
    with patch("app.providers.provider_factory.get_settings", return_value=_fake_settings()):
        provider = get_audio_provider()
        assert isinstance(provider, HFSpaceMusicGenProvider)
        assert provider.name == "hf_space_musicgen"


def test_invoke_gradio_sync_uses_predict_full_parameters() -> None:
    captured = {}

    class FakeClient:
        def __init__(self, space_id, **kwargs):
            captured["space_id"] = space_id
            captured["client_kwargs"] = kwargs

        def predict(self, *args, **kwargs):
            captured["args"] = args
            captured["kwargs"] = kwargs
            return (b"\x00\x00\x00\x18ftypmp42", _make_wav(duration_sec=10))

    fake_mod = types.ModuleType("gradio_client")
    fake_mod.Client = FakeClient

    provider = HFSpaceMusicGenProvider()
    with patch.dict(sys.modules, {"gradio_client": fake_mod}):
        out = provider._invoke_gradio_sync(
            space_id="multimodalart/MusicGen",
            token="hf_secret_never_exposed",
            prompt="Calm lo-fi Rhodes piano at 78 BPM",
            duration_sec=12,
        )

    assert captured["space_id"] == "multimodalart/MusicGen"
    assert captured["client_kwargs"] == {"token": "hf_secret_never_exposed"}
    assert captured["kwargs"] == {"api_name": MUSICGEN_API_NAME}
    assert captured["kwargs"]["api_name"] == "/predict_full"
    assert captured["args"] == (
        DEFAULT_MUSICGEN_MODEL,
        DEFAULT_MUSICGEN_MODEL_PATH,
        DEFAULT_MUSICGEN_DECODER,
        "Calm lo-fi Rhodes piano at 78 BPM",
        None,
        12.0,
        DEFAULT_MUSICGEN_TOPK,
        DEFAULT_MUSICGEN_TOPP,
        DEFAULT_MUSICGEN_TEMPERATURE,
        DEFAULT_MUSICGEN_CFG_COEF,
    )
    assert isinstance(out, tuple) and len(out) == 2


def test_extract_wav_picks_valid_output_from_both_fields(tmp_path) -> None:
    mp4_bytes = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64
    wav_bytes = _make_wav(duration_sec=7)

    mp4_file = tmp_path / "visual.mp4"
    wav_file = tmp_path / "music.wav"
    mp4_file.write_bytes(mp4_bytes)
    wav_file.write_bytes(wav_bytes)

    # Tuple where output=video, output_1=wav
    extracted, dur = _extract_wav_from_outputs((str(mp4_file), str(wav_file)))
    assert extracted[:4] == b"RIFF"
    assert dur == 7

    # Tuple where output=wav, output_1=video (order-independent)
    extracted2, dur2 = _extract_wav_from_outputs((str(wav_file), str(mp4_file)))
    assert extracted2[:4] == b"RIFF"
    assert dur2 == 7

    # Dict format with output & output_1 keys
    extracted3, dur3 = _extract_wav_from_outputs(
        {"output": {"path": str(mp4_file)}, "output_1": {"path": str(wav_file)}}
    )
    assert extracted3[:4] == b"RIFF"
    assert dur3 == 7


@pytest.mark.asyncio
async def test_successful_wav_response_and_duration_clamping() -> None:
    wav_15 = _make_wav(duration_sec=15)
    mp4_stub = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64

    def _fake_invoke(space_id, token, prompt, duration_sec):
        assert space_id == "multimodalart/MusicGen"
        assert duration_sec == 15
        return (mp4_stub, wav_15)

    provider = HFSpaceMusicGenProvider()
    with patch(
        "app.providers.hf_space_provider.get_settings",
        return_value=_fake_settings(HF_SPACE_MAX_DURATION_SEC=15),
    ), patch.object(provider, "_invoke_gradio_sync", side_effect=_fake_invoke):
        result = await provider.generate_audio(
            prompt="Calm lo-fi Rhodes piano at 78 BPM in A minor.",
            duration_sec=45,
        )

    assert result.provider_name == "hf_space_musicgen"
    assert result.provider_job_id == "hf:multimodalart/MusicGen:/predict_full"
    assert result.mime_type == "audio/wav"
    assert result.extension == "wav"
    assert result.duration_sec == 15
    assert result.audio_bytes[:4] == b"RIFF"


@pytest.mark.asyncio
async def test_remote_wav_url_download_safe_path() -> None:
    wav_bytes = _make_wav(duration_sec=6)

    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.iter_bytes.return_value = [wav_bytes]
    fake_resp.__enter__.return_value = fake_resp
    fake_resp.__exit__.return_value = False

    fake_client = MagicMock()
    fake_client.stream.return_value = fake_resp
    fake_client.__enter__.return_value = fake_client
    fake_client.__exit__.return_value = False

    provider = HFSpaceMusicGenProvider()
    with patch(
        "app.providers.hf_space_provider.get_settings",
        return_value=_fake_settings(),
    ), patch.object(
        provider,
        "_invoke_gradio_sync",
        return_value=(None, {"url": "https://example.hf.space/file/music.wav"}),
    ), patch("app.providers.hf_space_provider.httpx.Client", return_value=fake_client):
        result = await provider.generate_audio(prompt="Soft ambient pad", duration_sec=6)

    assert result.duration_sec == 6
    assert result.audio_bytes[:4] == b"RIFF"


@pytest.mark.asyncio
async def test_invalid_wav_response_raises_clear_error() -> None:
    provider = HFSpaceMusicGenProvider()
    with patch(
        "app.providers.hf_space_provider.get_settings",
        return_value=_fake_settings(HF_SPACE_FALLBACK_TO_MOCK=False),
    ), patch.object(provider, "_invoke_gradio_sync", return_value=(b"not wav", b"still not wav")):
        with pytest.raises(ExternalServiceError) as exc_info:
            await provider.generate_audio(prompt="Test prompt", duration_sec=10)
    assert exc_info.value.code == "HF_SPACE_INVALID_AUDIO"


def test_validate_wav_rejects_empty_and_non_wav() -> None:
    with pytest.raises(ExternalServiceError):
        validate_wav_bytes(b"")
    with pytest.raises(ExternalServiceError):
        validate_wav_bytes(b"ID3\x03\x00" + b"\x00" * 64)


@pytest.mark.asyncio
async def test_auth_quota_queue_and_unavailable_errors_classified_clearly() -> None:
    provider = HFSpaceMusicGenProvider()
    cases = [
        ("401 Unauthorized: invalid token", "HF_SPACE_AUTH_REQUIRED", 401),
        ("ZeroGPU daily quota exceeded", "HF_SPACE_QUOTA_EXCEEDED", 429),
        ("Queue is full, try again", "HF_SPACE_QUEUE_FULL", 503),
        ("Space is currently sleeping", "HF_SPACE_UNAVAILABLE", 503),
    ]
    for err_msg, expected_code, expected_status in cases:
        with patch(
            "app.providers.hf_space_provider.get_settings",
            return_value=_fake_settings(HF_SPACE_FALLBACK_TO_MOCK=False),
        ), patch.object(
            provider,
            "_invoke_gradio_sync",
            side_effect=RuntimeError(err_msg),
        ):
            with pytest.raises(ExternalServiceError) as exc_info:
                await provider.generate_audio(prompt="Ambient pads", duration_sec=10)
        assert exc_info.value.code == expected_code
        assert exc_info.value.status_code == expected_status


@pytest.mark.asyncio
async def test_timeout_error_handled_cleanly() -> None:
    async def _timeout_wait_for(coro, timeout=None):  # noqa: ARG001
        coro.close()
        raise asyncio.TimeoutError

    provider = HFSpaceMusicGenProvider()
    with patch(
        "app.providers.hf_space_provider.get_settings",
        return_value=_fake_settings(HF_SPACE_TIMEOUT_SECONDS=10.0, HF_SPACE_FALLBACK_TO_MOCK=False),
    ), patch("app.providers.hf_space_provider.asyncio.wait_for", side_effect=_timeout_wait_for):
        with pytest.raises(ExternalServiceError) as exc_info:
            await provider.generate_audio(prompt="Epic orchestral", duration_sec=10)
    assert exc_info.value.code == "HF_SPACE_TIMEOUT"
    assert exc_info.value.status_code == 504


@pytest.mark.asyncio
async def test_fallback_to_mock_never_labels_output_as_musicgen() -> None:
    provider = HFSpaceMusicGenProvider()
    with patch(
        "app.providers.hf_space_provider.get_settings",
        return_value=_fake_settings(HF_SPACE_ID="", HF_SPACE_FALLBACK_TO_MOCK=True),
    ):
        result = await provider.generate_audio(
            prompt="Quiet rainy jazz piano",
            duration_sec=5,
            genres=["Jazz Noir"],
            instruments=["Piano"],
        )
    assert result.provider_name == "mock"
    assert result.provider_name != "hf_space_musicgen"
    assert result.mime_type == "audio/wav"
    assert result.audio_bytes[:4] == b"RIFF"


@pytest.mark.asyncio
async def test_duration_minimum_clamped_to_5_seconds() -> None:
    seen = {}

    def _fake_invoke(_space_id, _token, _prompt, duration_sec):
        seen["duration_sec"] = duration_sec
        return (None, _make_wav(duration_sec=duration_sec))

    provider = HFSpaceMusicGenProvider()
    with patch(
        "app.providers.hf_space_provider.get_settings",
        return_value=_fake_settings(),
    ), patch.object(provider, "_invoke_gradio_sync", side_effect=_fake_invoke):
        result = await provider.generate_audio(prompt="Short cue", duration_sec=2)
    assert seen["duration_sec"] == 5
    assert result.duration_sec == 5


@pytest.mark.asyncio
async def test_quota_exceeded_falls_back_to_mock_with_requested_duration() -> None:
    provider = HFSpaceMusicGenProvider()
    with patch(
        "app.providers.hf_space_provider.get_settings",
        return_value=_fake_settings(HF_SPACE_FALLBACK_TO_MOCK=True),
    ), patch.object(
        provider,
        "_invoke_gradio_sync",
        side_effect=RuntimeError("ZeroGPU daily quota exceeded"),
    ):
        result = await provider.generate_audio(
            prompt="Morning dew ambient felt piano",
            duration_sec=10,
            genres=["Ambient"],
            instruments=["Felt Piano"],
        )
    assert result.provider_name == "mock"
    assert result.mime_type == "audio/wav"
    assert result.audio_bytes[:4] == b"RIFF"
    assert result.duration_sec == 10


@pytest.mark.asyncio
async def test_timeout_falls_back_to_mock_when_enabled() -> None:
    async def _timeout_wait_for(coro, timeout=None):  # noqa: ARG001
        coro.close()
        raise asyncio.TimeoutError

    provider = HFSpaceMusicGenProvider()
    with patch(
        "app.providers.hf_space_provider.get_settings",
        return_value=_fake_settings(HF_SPACE_TIMEOUT_SECONDS=10.0, HF_SPACE_FALLBACK_TO_MOCK=True),
    ), patch("app.providers.hf_space_provider.asyncio.wait_for", side_effect=_timeout_wait_for):
        result = await provider.generate_audio(prompt="Epic trailer cue", duration_sec=6)
    assert result.provider_name == "mock"
    assert result.audio_bytes[:4] == b"RIFF"
    assert result.duration_sec == 6


@pytest.mark.asyncio
async def test_unavailable_space_falls_back_to_mock_when_enabled() -> None:
    provider = HFSpaceMusicGenProvider()
    with patch(
        "app.providers.hf_space_provider.get_settings",
        return_value=_fake_settings(HF_SPACE_FALLBACK_TO_MOCK=True),
    ), patch.object(
        provider,
        "_invoke_gradio_sync",
        side_effect=RuntimeError("Space is currently sleeping"),
    ):
        result = await provider.generate_audio(prompt="Soft piano ballad", duration_sec=5)
    assert result.provider_name == "mock"
    assert result.audio_bytes[:4] == b"RIFF"


@pytest.mark.asyncio
async def test_recovery_attempts_real_musicgen_after_quota_error() -> None:
    provider = HFSpaceMusicGenProvider()
    wav_10 = _make_wav(duration_sec=10)
    calls = {"count": 0}

    def _flaky_invoke(_space_id, _token, _prompt, _duration_sec):
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("ZeroGPU daily quota exceeded")
        return (None, wav_10)

    with patch(
        "app.providers.hf_space_provider.get_settings",
        return_value=_fake_settings(HF_SPACE_FALLBACK_TO_MOCK=True),
    ), patch.object(provider, "_invoke_gradio_sync", side_effect=_flaky_invoke):
        first = await provider.generate_audio(prompt="Calm rain piano", duration_sec=10)
        second = await provider.generate_audio(prompt="Calm rain piano", duration_sec=10)

    assert calls["count"] == 2
    assert first.provider_name == "mock"
    assert second.provider_name == "hf_space_musicgen"
    assert second.duration_sec == 10
