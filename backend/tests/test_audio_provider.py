"""Verify the procedural mock audio provider and real provider interface compatibility."""

import inspect
import io
import math
import struct
import wave

import pytest

from app.providers.elevenlabs_provider import ElevenLabsAudioProvider
from app.providers.mock_provider import (
    MockAudioProvider,
    parse_key_signature,
    select_sound_profile,
    synthesize_procedural_wav,
)
from app.providers.replicate_provider import ReplicateAudioProvider
from app.providers.stability_provider import StabilityAudioProvider
from app.services.audio_service import measure_audio_duration_sec
from app.services.metadata_service import build_track_metadata


def _wav_duration_sec(wav_bytes: bytes) -> float:
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        return wf.getnframes() / wf.getframerate()


def _decode_pcm_stats(wav_bytes: bytes) -> tuple[float, float, float]:
    """Return (rms, peak, zero_crossing_rate) for 16-bit mono WAV bytes."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 22050
        raw = wf.readframes(wf.getnframes())
    samples = [s[0] / 32768.0 for s in struct.iter_unpack("<h", raw)]
    rms = math.sqrt(sum(x * x for x in samples) / len(samples))
    peak = max(abs(x) for x in samples)
    zcr = sum(1 for a, b in zip(samples, samples[1:]) if (a >= 0) != (b >= 0)) / len(samples)
    return rms, peak, zcr


@pytest.mark.asyncio
async def test_mock_provider_generates_wav_header() -> None:
    provider = MockAudioProvider()
    result = await provider.generate_audio(
        prompt="Calm ambient piano",
        duration_sec=5,
        bpm=72,
        key_signature="D minor",
        genres=["Ambient"],
        instruments=["Felt Piano"],
        intensity_score=3,
        seed_key="test:c1",
    )
    assert result.provider_name == "mock"
    assert result.mime_type == "audio/wav"
    assert result.extension == "wav"
    assert result.audio_bytes[:4] == b"RIFF"
    assert result.audio_bytes[8:12] == b"WAVE"
    assert len(result.audio_bytes) > 50_000


def test_profile_selection_covers_all_six_profiles() -> None:
    assert select_sound_profile(genres=["Ambient", "Sci-Fi"], prompt="Deep space drift") == "ambient"
    assert select_sound_profile(genres=["Lo-Fi Hip-Hop"], instruments=["Rhodes", "Vinyl crackle"]) == "lofi"
    assert select_sound_profile(genres=["Synthwave", "Cyberpunk"], prompt="Neon night drive") == "synthwave"
    assert select_sound_profile(genres=["Neo-Classical"], instruments=["Felt Piano", "Cello"]) == "neoclassical"
    assert select_sound_profile(genres=["Epic Orchestral"], instruments=["Taiko", "Brass"]) == "orchestral"
    assert select_sound_profile(genres=["Jazz Noir"], instruments=["Muted Trumpet", "Walking Bass"]) == "jazz_noir"


def test_all_six_profiles_render_valid_non_clipping_wav() -> None:
    cases = [
        ("ambient", "Deep space stars", ["Ambient"], ["Analog Pad"], 60, "D Lydian", 2),
        ("lofi", "Cozy rainy cafe study", ["Lo-Fi"], ["Rhodes"], 78, "F major", 3),
        ("synthwave", "Neon highway retro drive", ["Synthwave"], ["Arpeggiator"], 128, "A minor", 8),
        ("neoclassical", "Quiet farewell letter", ["Neo-Classical"], ["Felt Piano", "Cello"], 72, "E minor", 4),
        ("orchestral", "Heroic battle showdown", ["Epic Orchestral"], ["Taiko", "Brass"], 136, "D Phrygian", 9),
        ("jazz_noir", "Rainy detective alley", ["Jazz Noir"], ["Muted Trumpet", "Upright Bass"], 84, "C Dorian", 4),
    ]
    for expected_profile, prompt, genres, instruments, bpm, key, intensity in cases:
        wav_bytes, profile = synthesize_procedural_wav(
            duration_sec=5,
            bpm=bpm,
            key_signature=key,
            prompt=prompt,
            genres=genres,
            instruments=instruments,
            intensity_score=intensity,
            seed_key=f"profile-test:{expected_profile}",
        )
        assert profile == expected_profile
        assert wav_bytes[:4] == b"RIFF" and wav_bytes[8:12] == b"WAVE"
        rms, peak, _zcr = _decode_pcm_stats(wav_bytes)
        assert rms > 0.04, f"{profile} output is unexpectedly quiet"
        assert peak <= 0.95, f"{profile} output is too close to clipping"


def test_ambient_60_vs_synthwave_128_are_measurably_different() -> None:
    amb_bytes, amb_profile = synthesize_procedural_wav(
        duration_sec=5,
        bpm=60,
        key_signature="D Lydian",
        prompt="Silent drifting astronaut in deep space",
        genres=["Ambient", "Sci-Fi"],
        instruments=["Synth Pad", "Glass Harmonica"],
        intensity_score=2,
        seed_key="cmp:ambient",
    )
    syn_bytes, syn_profile = synthesize_procedural_wav(
        duration_sec=5,
        bpm=128,
        key_signature="A minor",
        prompt="High-energy neon cyberpunk highway chase",
        genres=["Synthwave", "Cyberpunk"],
        instruments=["Analog Arpeggiator", "Synth Bass"],
        intensity_score=9,
        seed_key="cmp:synth",
    )
    assert amb_profile == "ambient"
    assert syn_profile == "synthwave"
    assert amb_bytes != syn_bytes

    amb_rms, _ap, amb_zcr = _decode_pcm_stats(amb_bytes)
    syn_rms, _sp, syn_zcr = _decode_pcm_stats(syn_bytes)
    assert abs(syn_zcr - amb_zcr) > 0.015, "Expected distinct frequency/percussion content"
    assert abs(syn_rms - amb_rms) > 0.01 or abs(syn_zcr - amb_zcr) > 0.03


def test_modal_key_parsing_and_distinct_output() -> None:
    assert parse_key_signature("D Dorian")[1] == "dorian"
    assert parse_key_signature("E Phrygian")[1] == "phrygian"
    assert parse_key_signature("F Lydian")[1] == "lydian"
    assert parse_key_signature("A Aeolian")[1] == "aeolian"
    assert parse_key_signature("C Locrian")[1] == "locrian"
    assert parse_key_signature("Cm")[1] == "minor"
    assert parse_key_signature("G major")[1] == "major"

    w_dorian, _ = synthesize_procedural_wav(5, 88, "D Dorian", genres=["Jazz Noir"], seed_key="mode:1")
    w_phrygian, _ = synthesize_procedural_wav(5, 88, "D Phrygian", genres=["Jazz Noir"], seed_key="mode:1")
    w_major, _ = synthesize_procedural_wav(5, 88, "D major", genres=["Jazz Noir"], seed_key="mode:1")
    assert w_dorian != w_phrygian
    assert w_dorian != w_major


def test_seed_key_is_deterministic_and_varies_concepts() -> None:
    a1, _ = synthesize_procedural_wav(5, 92, "A minor", genres=["Lo-Fi"], seed_key="comp1:c1")
    a2, _ = synthesize_procedural_wav(5, 92, "A minor", genres=["Lo-Fi"], seed_key="comp1:c1")
    b1, _ = synthesize_procedural_wav(5, 92, "A minor", genres=["Lo-Fi"], seed_key="comp1:c2")
    assert a1 == a2
    assert a1 != b1


def test_real_audio_providers_accept_extended_signature() -> None:
    expected = {"genres", "instruments", "intensity_score", "rhythm", "seed_key"}
    for cls in (ReplicateAudioProvider, ElevenLabsAudioProvider, StabilityAudioProvider):
        params = set(inspect.signature(cls.generate_audio).parameters.keys())
        assert expected <= params, f"{cls.__name__} missing optional params: {expected - params}"


@pytest.mark.parametrize("requested_sec", [10, 15, 20, 30, 45, 60])
def test_mock_provider_generates_exact_requested_durations(requested_sec: int) -> None:
    wav_bytes, _profile = synthesize_procedural_wav(
        duration_sec=requested_sec,
        bpm=96,
        key_signature="A minor",
        prompt="Ambient space preview",
        genres=["Ambient"],
        seed_key=f"dur:{requested_sec}",
    )
    assert wav_bytes[:4] == b"RIFF" and wav_bytes[8:12] == b"WAVE"
    actual_sec = _wav_duration_sec(wav_bytes)
    assert actual_sec == pytest.approx(requested_sec, abs=0.01)
    assert measure_audio_duration_sec(wav_bytes, "audio/wav", fallback_sec=999) == requested_sec


def test_mock_duration_clamping_and_metadata_recording() -> None:
    low_bytes, _ = synthesize_procedural_wav(2, 90, "C major", genres=["Lo-Fi"], seed_key="clamp:low")
    high_bytes, _ = synthesize_procedural_wav(95, 90, "C major", genres=["Ambient"], seed_key="clamp:high")
    assert _wav_duration_sec(low_bytes) == pytest.approx(5.0, abs=0.01)
    assert _wav_duration_sec(high_bytes) == pytest.approx(60.0, abs=0.01)

    measured = measure_audio_duration_sec(high_bytes, "audio/wav", fallback_sec=95)
    meta = build_track_metadata(
        composition_doc={"emotions": {"primary": "Serene", "secondary": []}},
        concept={"genres": ["Ambient"], "instruments": ["Pad"], "musical_params": {"tempo_bpm": 90}},
        duration_sec=measured,
        provider_name="mock",
    )
    assert meta["duration_sec"] == 60


@pytest.mark.asyncio
async def test_replicate_clamps_request_and_returned_duration(monkeypatch: pytest.MonkeyPatch) -> None:
    captured_payloads = []

    class FakeResponse:
        def __init__(self, status_code: int, json_data=None, content: bytes = b"", headers=None):
            self.status_code = status_code
            self._json = json_data or {}
            self.content = content
            self.headers = headers or {}
            self.text = ""

        def json(self):
            return self._json

        def raise_for_status(self):
            return None

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url, headers=None, json=None):
            captured_payloads.append(json)
            return FakeResponse(
                201,
                json_data={
                    "id": "pred_test",
                    "status": "succeeded",
                    "output": "https://example.com/out.mp3",
                    "urls": {"get": "https://example.com/poll"},
                },
            )

        async def get(self, url, headers=None):
            return FakeResponse(200, content=b"ID3FAKE", headers={"content-type": "audio/mpeg"})

    from app.core.config import get_settings
    from app.providers import replicate_provider

    monkeypatch.setattr(replicate_provider.httpx, "AsyncClient", FakeAsyncClient)
    monkeypatch.setattr(get_settings(), "REPLICATE_API_TOKEN", "r8_test_dummy_token")

    provider = ReplicateAudioProvider()
    res = await provider.generate_audio(
        prompt="Test prompt",
        duration_sec=60,
        bpm=120,
        key_signature="A minor",
    )
    assert captured_payloads[0]["input"]["duration"] == 30
    assert res.duration_sec == 30
    assert res.provider_name == "replicate"
