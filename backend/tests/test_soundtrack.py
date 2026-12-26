"""Unit tests for Phase 2 Complete Soundtrack Generation WAV processing and transitions."""

import io
import math
import struct
import wave

import numpy as np
import pytest

from app.core.exceptions import AppError
from app.models.scene_schemas import TransitionOverride
from app.services.soundtrack_service import (
    TARGET_SAMPLE_RATE,
    apply_scene_volume,
    decode_wav_to_mono_float32,
    encode_mono_wav_16bit,
    stitch_soundtrack_wav,
    validate_soundtrack_settings,
)


def _sine_wav(freq_hz: float, duration_sec: float, sr: int = TARGET_SAMPLE_RATE, channels: int = 1) -> bytes:
    n = int(round(duration_sec * sr))
    t = np.arange(n, dtype=np.float32) / sr
    sig = 0.45 * np.sin(2.0 * math.pi * freq_hz * t)
    pcm = np.clip(sig * 32767.0, -32767.0, 32767.0).astype(np.int16)
    if channels == 2:
        pcm = np.repeat(pcm[:, None], 2, axis=1).reshape(-1)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def _wav_info(wav_bytes: bytes) -> tuple[int, int, int, float, np.ndarray]:
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return ch, sw, sr, nframes / sr, samples


def test_decode_stereo_and_resample_to_mono_22050() -> None:
    stereo_44k = _sine_wav(440.0, 2.0, sr=44100, channels=2)
    decoded = decode_wav_to_mono_float32(stereo_44k, target_sr=TARGET_SAMPLE_RATE)
    assert decoded.ndim == 1
    assert decoded.dtype == np.float32
    assert abs(decoded.size / TARGET_SAMPLE_RATE - 2.0) < 0.02
    assert np.isfinite(decoded).all()


def test_decode_rejects_non_wav_audio() -> None:
    with pytest.raises(AppError) as exc:
        decode_wav_to_mono_float32(b"ID3\x03\x00\x00\x00FAKE_MP3_BYTES")
    assert exc.value.code == "UNSUPPORTED_AUDIO_FORMAT"
    assert exc.value.status_code == 400


def test_stitch_crossfade_duration_and_valid_wav() -> None:
    c1 = decode_wav_to_mono_float32(_sine_wav(220.0, 10.0))
    c2 = decode_wav_to_mono_float32(_sine_wav(330.0, 10.0))
    wav_bytes, actual_dur, applied = stitch_soundtrack_wav(
        clips=[c1, c2],
        transitions=[("crossfade", 3.0, "Crossfade")],
    )
    ch, sw, sr, measured_sec, samples = _wav_info(wav_bytes)
    assert wav_bytes[:4] == b"RIFF" and wav_bytes[8:12] == b"WAVE"
    assert (ch, sw, sr) == (1, 2, TARGET_SAMPLE_RATE)
    assert applied[0][0] == pytest.approx(3.0, abs=0.05)
    assert applied[0][1] is False
    assert measured_sec == pytest.approx(17.0, abs=0.05)
    assert actual_dur == 17
    assert np.isfinite(samples).all()
    assert float(np.max(np.abs(samples))) <= 0.99


def test_stitch_silence_break_inserts_actual_silence() -> None:
    c1 = decode_wav_to_mono_float32(_sine_wav(261.63, 6.0))
    c2 = decode_wav_to_mono_float32(_sine_wav(392.0, 6.0))
    wav_bytes, actual_dur, applied = stitch_soundtrack_wav(
        clips=[c1, c2],
        transitions=[("silence_break", 2.0, "Silence break")],
    )
    _ch, _sw, sr, measured_sec, samples = _wav_info(wav_bytes)
    assert applied[0][0] == pytest.approx(2.0, abs=0.05)
    assert applied[0][1] is False
    assert measured_sec == pytest.approx(14.0, abs=0.05)
    assert actual_dur == 14
    # Middle of the 2s gap (around 7.0s) must be virtually silent
    gap_slice = samples[int(6.5 * sr) : int(7.5 * sr)]
    assert float(np.max(np.abs(gap_slice))) < 0.002


def test_stitch_smooth_fade_and_transition_clamping() -> None:
    short_a = decode_wav_to_mono_float32(_sine_wav(220.0, 2.0))
    short_b = decode_wav_to_mono_float32(_sine_wav(330.0, 2.0))
    # Request a huge 10s crossfade on 2s clips — must safely clamp to <= 35% of clip length (0.7s)
    wav_bytes, _dur, applied = stitch_soundtrack_wav(
        clips=[short_a, short_b],
        transitions=[("crossfade", 10.0, "Crossfade")],
    )
    _ch, _sw, _sr, measured_sec, _samples = _wav_info(wav_bytes)
    assert applied[0][0] <= 0.75
    assert applied[0][1] is True
    assert measured_sec >= 3.25

    # Smooth fade inserts a short 0.2s breath between clips (2 + 0.2 + 2 = 4.2s)
    wav_smooth, _dur2, _app2 = stitch_soundtrack_wav(
        clips=[short_a, short_b],
        transitions=[("smooth_fade", 3.0, "Smooth fade")],
    )
    _ch2, _sw2, _sr2, smooth_sec, _s2 = _wav_info(wav_smooth)
    assert smooth_sec == pytest.approx(4.2, abs=0.05)


def test_encode_sanitizes_nan_inf_and_prevents_clipping() -> None:
    bad = np.array([0.0, float("nan"), float("inf"), float("-inf"), 5.0, -5.0, 0.2], dtype=np.float32)
    wav_bytes = encode_mono_wav_16bit(bad)
    _ch, _sw, _sr, _dur, samples = _wav_info(wav_bytes)
    assert np.isfinite(samples).all()
    assert float(np.max(np.abs(samples))) <= 0.99


def test_stitch_handles_all_continuity_transition_types() -> None:
    clips = [decode_wav_to_mono_float32(_sine_wav(220.0 + i * 55.0, 5.0)) for i in range(6)]
    transitions = [
        ("crossfade", 2.0, "Crossfade"),
        ("smooth_fade", 2.0, "Smooth fade"),
        ("silence_break", 1.5, "Silence break"),
        ("tempo_ramp", 2.5, "Tempo ramp"),
        ("energy_shift", 2.5, "Energy shift"),
    ]
    wav_bytes, actual_dur, applied = stitch_soundtrack_wav(clips, transitions)
    _ch, _sw, _sr, measured_sec, samples = _wav_info(wav_bytes)
    assert len(applied) == 5
    assert actual_dur == int(round(measured_sec))
    assert np.isfinite(samples).all()
    assert float(np.max(np.abs(samples))) > 0.1


def test_verify_audio_and_soundtrack_tokens_return_user_id() -> None:
    from app.api.dependencies import verify_audio_token, verify_soundtrack_token
    from app.core.security import create_audio_access_token

    audio_tok = create_audio_access_token("user_123", "track_abc", token_type="audio")
    soundtrack_tok = create_audio_access_token("user_123", "proj_xyz", token_type="soundtrack")
    assert verify_audio_token(track_id="track_abc", token=audio_tok) == "user_123"
    assert verify_soundtrack_token(project_id="proj_xyz", token=soundtrack_tok) == "user_123"


def test_parse_object_id_rejects_none_and_empty() -> None:
    from app.core.database import parse_object_id

    for bad in (None, "", "not-an-object-id"):
        with pytest.raises(AppError) as exc:
            parse_object_id(bad, "user_id")  # type: ignore[arg-type]
        assert exc.value.code == "INVALID_ID"


def test_scene_volume_scaling_0_50_100_150_no_clipping() -> None:
    base = decode_wav_to_mono_float32(_sine_wav(330.0, 2.0))
    rms = lambda arr: float(np.sqrt(np.mean(arr * arr)))

    v0 = apply_scene_volume(base, 0)
    v50 = apply_scene_volume(base, 50)
    v100 = apply_scene_volume(base, 100)
    v150 = apply_scene_volume(base, 150)

    assert float(np.max(np.abs(v0))) == 0.0
    assert rms(v50) == pytest.approx(rms(v100) * 0.5, rel=0.02)
    assert rms(v150) == pytest.approx(rms(v100) * 1.5, rel=0.02)

    # Confirm stitched 0% muted first clip is silent and 150% second clip does not clip
    wav_bytes, _dur, _meta = stitch_soundtrack_wav(
        clips=[base, base],
        transitions=[("silence_break", 1.0, "Silence break")],
        scene_volumes=[0, 150],
    )
    _ch, _sw, sr, _sec, samples = _wav_info(wav_bytes)
    assert float(np.max(np.abs(samples[: int(1.5 * sr)]))) < 0.001
    assert float(np.max(np.abs(samples[int(3.5 * sr) : int(4.5 * sr)]))) > 0.3
    assert float(np.max(np.abs(samples))) <= 0.99
    assert np.isfinite(samples).all()


def test_validate_soundtrack_settings_bounds_and_normalization() -> None:
    valid = validate_soundtrack_settings(
        scene_volumes={"s1": 0, "s2": 100, "s3": 150},
        transition_overrides={
            "s1:s2": TransitionOverride(transition_type="silence_break", duration_sec=5.5),
            "s2:s3": TransitionOverride(transition_type="crossfade", duration_sec=3.5),
        },
    )
    assert valid.scene_volumes == {"s1": 0, "s2": 100, "s3": 150}
    # silence_break max is capped cleanly at 5.0s
    assert valid.transition_overrides["s1:s2"].duration_sec == 5.0
    assert valid.transition_overrides["s2:s3"].duration_sec == 3.5

    with pytest.raises(AppError) as exc:
        validate_soundtrack_settings({"s1": 180}, None)
    assert exc.value.code == "INVALID_VOLUME"

    with pytest.raises(AppError) as exc2:
        validate_soundtrack_settings({"s1": -5}, None)
    assert exc2.value.code == "INVALID_VOLUME"


def test_manual_transition_override_all_types_in_stitch() -> None:
    clips = [decode_wav_to_mono_float32(_sine_wav(220.0 + i * 40.0, 6.0)) for i in range(4)]
    wav_bytes, actual_dur, meta = stitch_soundtrack_wav(
        clips=clips,
        transitions=[
            ("crossfade", 2.0, "Crossfade"),
            ("smooth_fade", 3.0, "Smooth fade"),
            ("silence_break", 2.5, "Silence break"),
        ],
        scene_volumes=[80, 120, 100, 150],
    )
    _ch, _sw, _sr, measured_sec, samples = _wav_info(wav_bytes)
    assert actual_dur == int(round(measured_sec))
    assert meta[0][0] == pytest.approx(2.0, abs=0.05)
    assert meta[2][0] == pytest.approx(2.5, abs=0.05)
    assert np.isfinite(samples).all()
    assert float(np.max(np.abs(samples))) <= 0.99
