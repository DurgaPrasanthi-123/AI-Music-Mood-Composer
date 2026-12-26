"""Factory selecting the active AI music generation provider from env settings."""

from app.core.config import get_settings
from app.providers.audio_base import AudioProviderBase
from app.providers.elevenlabs_provider import ElevenLabsAudioProvider
from app.providers.hf_space_provider import HFSpaceMusicGenProvider
from app.providers.mock_provider import MockAudioProvider
from app.providers.replicate_provider import ReplicateAudioProvider
from app.providers.stability_provider import StabilityAudioProvider


def get_audio_provider() -> AudioProviderBase:
    """Return an instance of the configured AI audio provider."""
    provider_name = get_settings().AUDIO_PROVIDER
    if provider_name == "hf_space_musicgen":
        return HFSpaceMusicGenProvider()
    if provider_name == "replicate":
        return ReplicateAudioProvider()
    if provider_name == "elevenlabs":
        return ElevenLabsAudioProvider()
    if provider_name == "stability":
        return StabilityAudioProvider()
    return MockAudioProvider()
