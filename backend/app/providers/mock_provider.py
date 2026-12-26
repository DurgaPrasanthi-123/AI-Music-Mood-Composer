"""Zero-cost procedural mock audio provider (demo previews, NOT real AI-generated music).

Synthesizes six distinct style profiles using only Python's standard library so different
genres, instruments, moods, BPM values, keys/modes, rhythms, intensities, and concept seeds
produce clearly distinguishable playable WAV previews.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import math
import random
import re
import struct
import uuid
import wave
from typing import Dict, List, Optional, Tuple

from app.providers.audio_base import AudioGenerationResult, AudioProviderBase

SAMPLE_RATE = 22050
TWO_PI = math.tau

# Base octave-3/4 frequencies (Hz) for parsing key signatures cleanly.
_KEY_ROOTS: Dict[str, float] = {
    "c": 261.63,
    "c#": 277.18,
    "db": 277.18,
    "d": 293.66,
    "d#": 311.13,
    "eb": 311.13,
    "e": 329.63,
    "f": 349.23,
    "f#": 369.99,
    "gb": 369.99,
    "g": 392.00,
    "g#": 415.30,
    "ab": 415.30,
    "a": 220.00,
    "a#": 233.08,
    "bb": 233.08,
    "b": 246.94,
}

# Scale semitone intervals relative to root for accurate major, minor, and modal harmony.
_MODES: Dict[str, List[int]] = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "ionian": [0, 2, 4, 5, 7, 9, 11],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "aeolian": [0, 2, 3, 5, 7, 8, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "locrian": [0, 1, 3, 5, 6, 8, 10],
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11],
}

# Diatonic 4-bar chord degree progressions (0-indexed into _MODES[mode]).
_PROGRESSIONS: Dict[str, List[List[int]]] = {
    "major": [[0, 4, 5, 3], [0, 3, 1, 4], [0, 5, 3, 4]],
    "ionian": [[0, 4, 5, 3], [0, 3, 4, 0]],
    "lydian": [[0, 1, 6, 0], [0, 1, 3, 4]],
    "mixolydian": [[0, 6, 3, 0], [0, 3, 6, 4]],
    "minor": [[0, 5, 2, 6], [0, 3, 5, 4], [0, 6, 5, 3]],
    "aeolian": [[0, 5, 2, 6], [0, 3, 6, 5]],
    "dorian": [[0, 3, 0, 6], [0, 1, 3, 0]],
    "phrygian": [[0, 1, 0, 6], [0, 1, 3, 1]],
    "locrian": [[0, 1, 2, 1], [0, 4, 1, 0]],
    "harmonic_minor": [[0, 3, 4, 0], [0, 5, 3, 4]],
}

# Keyword rules for routing prompts/genres/instruments into one of 6 distinct sound profiles.
_PROFILE_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "jazz_noir": (
        "jazz", "noir", "detective", "lounge", "blues", "swing", "walking bass",
        "muted trumpet", "trumpet", "saxophone", "sax", "brushed", "brush", "upright bass",
        "midnight", "mystery", "smoky",
    ),
    "synthwave": (
        "synthwave", "retrowave", "cyberpunk", "industrial", "techno", "edm",
        "electronic", "80s", "neon", "arpeggiator", "sawtooth", "retro", "club",
        "house", "trance", "dnb", "drum and bass", "electro", "synth lead", "reese",
    ),
    "lofi": (
        "lo-fi", "lofi", "chillhop", "hip-hop", "hip hop", "boom-bap", "boom bap",
        "rhodes", "vinyl", "study", "cafe", "coffee", "chill", "cozy", "dusty", "tape",
        "beats", "crackle",
    ),
    "orchestral": (
        "orchestral", "epic", "trailer", "battle", "boss", "action", "chase", "heroic",
        "taiko", "timpani", "brass", "french horn", "horn", "choir", "staccato",
        "cinematic action", "hybrid", "war", "showdown", "triumph", "percussion", "march",
    ),
    "neoclassical": (
        "neo-classical", "neoclassical", "classical", "piano", "felt piano", "upright piano",
        "acoustic", "folk", "guitar", "fingerpick", "mandolin", "harp", "cello", "violin",
        "chamber", "string quartet", "minimalist", "intimate", "farewell", "ballad", "waltz",
    ),
    "ambient": (
        "ambient", "sci-fi", "scifi", "space", "cosmic", "drone", "atmospheric",
        "ethereal", "meditative", "serene", "tranquil", "soundscape", "pad", "glass",
        "void", "horizon", "orbit", "mist", "float", "beatless", "dark ambient", "horror",
    ),
}

_ROOT_RE = re.compile(r"^\s*([a-gA-G][#b]?)\b")


def parse_key_signature(key_signature: str) -> Tuple[float, str]:
    """Parse root frequency and musical mode (major/minor/dorian/phrygian/lydian/etc.)."""
    raw = (key_signature or "A minor").strip()
    lower = raw.lower()

    root_match = _ROOT_RE.match(raw)
    note_token = root_match.group(1).lower() if root_match else "a"
    root_hz = _KEY_ROOTS.get(note_token, 220.0)

    if "harmonic" in lower and "min" in lower:
        mode = "harmonic_minor"
    elif "dorian" in lower:
        mode = "dorian"
    elif "phrygian" in lower:
        mode = "phrygian"
    elif "lydian" in lower:
        mode = "lydian"
    elif "mixolydian" in lower:
        mode = "mixolydian"
    elif "locrian" in lower:
        mode = "locrian"
    elif "aeolian" in lower:
        mode = "aeolian"
    elif "ionian" in lower:
        mode = "ionian"
    elif "minor" in lower or re.search(r"\bmin\b", lower) or re.match(r"^[a-g][#b]?m(\b|$)", lower):
        mode = "minor"
    elif "major" in lower or re.search(r"\bmaj\b", lower):
        mode = "major"
    else:
        # Handle concise forms like "Cm" or "F#m"
        mode = "minor" if re.match(r"^[a-gA-G][#b]?m$", raw) else "major"

    return root_hz, mode


def select_sound_profile(
    prompt: str = "",
    genres: Optional[List[str]] = None,
    instruments: Optional[List[str]] = None,
    rhythm: str = "",
    bpm: int = 90,
) -> str:
    """Choose one of the 6 procedural profiles using weighted genre/instrument/prompt cues."""
    genre_text = " ".join(genres or []).lower()
    inst_text = " ".join(instruments or []).lower()
    context_text = f"{prompt or ''} {rhythm or ''}".lower()

    scores: Dict[str, float] = {name: 0.0 for name in _PROFILE_KEYWORDS}
    for profile, keywords in _PROFILE_KEYWORDS.items():
        for kw in keywords:
            if kw in genre_text:
                scores[profile] += 4.0
            if kw in inst_text:
                scores[profile] += 2.2
            if kw in context_text:
                scores[profile] += 1.0

    # Gentle tempo tie-breakers when keywords are sparse
    if max(scores.values()) == 0.0:
        if bpm < 72:
            return "ambient"
        if bpm >= 122:
            return "synthwave"
        if bpm <= 88:
            return "lofi"
        return "neoclassical"

    # Prefer more specific profiles on ties over generic "ambient"
    tie_priority = {"jazz_noir": 5, "synthwave": 4, "lofi": 3, "orchestral": 2, "neoclassical": 1, "ambient": 0}
    return max(scores, key=lambda name: (scores[name], tie_priority[name]))


def _make_rng(seed_key: str, prompt: str, bpm: int, key_signature: str, profile: str) -> random.Random:
    material = seed_key.strip() or f"{profile}|{bpm}|{key_signature}|{prompt.strip()}"
    digest = hashlib.sha256(material.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _midi_hz(root_hz: float, semitone_offset: int) -> float:
    return root_hz * (2.0 ** (semitone_offset / 12.0))


def _chord_semitones(mode: str, degree: int, seventh: bool = False) -> List[int]:
    scale = _MODES[mode]
    n = len(scale)
    steps = (0, 2, 4, 6) if seventh else (0, 2, 4)
    tones: List[int] = []
    for step in steps:
        idx = degree + step
        octave = idx // n
        tones.append(scale[idx % n] + octave * 12)
    return tones


def _scale_degree_semitone(mode: str, degree: int) -> int:
    scale = _MODES[mode]
    n = len(scale)
    octave = degree // n
    return scale[degree % n] + octave * 12


def _mix_into(buf: List[float], start_sec: float, samples: List[float], gain: float = 1.0) -> None:
    total = len(buf)
    start = int(start_sec * SAMPLE_RATE)
    if start >= total or not samples:
        return
    if start < 0:
        samples = samples[-start:]
        start = 0
    end = min(total, start + len(samples))
    count = end - start
    for i in range(count):
        buf[start + i] += samples[i] * gain


def _render_tone(
    freq: float,
    duration_sec: float,
    harmonics: List[Tuple[float, float]],
    attack_sec: float = 0.015,
    release_sec: float = 0.08,
    exp_decay: float = 0.0,
    vibrato_hz: float = 0.0,
    vibrato_depth: float = 0.0,
    detune_ratio: float = 0.0,
) -> List[float]:
    count = max(1, int(duration_sec * SAMPLE_RATE))
    att = max(1, int(min(attack_sec, duration_sec * 0.45) * SAMPLE_RATE))
    rel = max(1, int(min(release_sec, duration_sec * 0.5) * SAMPLE_RATE))
    out = [0.0] * count
    inv_sr = 1.0 / SAMPLE_RATE
    # Guard against harsh aliasing above Nyquist
    active_harmonics = [(ratio, amp) for ratio, amp in harmonics if freq * ratio < SAMPLE_RATE * 0.44]
    if not active_harmonics:
        active_harmonics = [(1.0, 1.0)]

    for i in range(count):
        t = i * inv_sr
        if i < att:
            env = 0.5 - 0.5 * math.cos(math.pi * i / att)  # raised cosine click-free attack
        elif i >= count - rel:
            env = 0.5 - 0.5 * math.cos(math.pi * (count - i) / rel)
        else:
            env = 1.0
        if exp_decay > 0.0:
            env *= math.exp(-exp_decay * t)

        vib = 1.0
        if vibrato_depth > 0.0 and vibrato_hz > 0.0:
            vib += vibrato_depth * math.sin(TWO_PI * vibrato_hz * t)

        phase_base = TWO_PI * freq * vib * t
        val = 0.0
        for ratio, amp in active_harmonics:
            val += amp * math.sin(phase_base * ratio)
        if detune_ratio > 0.0:
            val = 0.68 * val + 0.32 * math.sin(phase_base * (1.0 + detune_ratio))
        out[i] = val * env
    return out


def _render_rhodes(freq: float, duration_sec: float) -> List[float]:
    count = max(1, int(duration_sec * SAMPLE_RATE))
    att = max(1, int(0.008 * SAMPLE_RATE))
    rel = max(1, int(min(0.18, duration_sec * 0.3) * SAMPLE_RATE))
    out = [0.0] * count
    inv_sr = 1.0 / SAMPLE_RATE
    for i in range(count):
        t = i * inv_sr
        if i < att:
            env = i / att
        elif i >= count - rel:
            env = (count - i) / rel
        else:
            env = 1.0
        env *= math.exp(-1.15 * t)
        mod_index = 1.4 * math.exp(-7.5 * t)
        fm = math.sin(TWO_PI * freq * t + mod_index * math.sin(TWO_PI * freq * 7.0 * t))
        warm = 0.3 * math.sin(TWO_PI * freq * 0.5 * t)
        out[i] = (0.78 * fm + warm) * env
    return out


def _render_bell(freq: float, duration_sec: float) -> List[float]:
    count = max(1, int(duration_sec * SAMPLE_RATE))
    att = max(1, int(0.006 * SAMPLE_RATE))
    out = [0.0] * count
    inv_sr = 1.0 / SAMPLE_RATE
    for i in range(count):
        t = i * inv_sr
        env = (i / att if i < att else 1.0) * math.exp(-2.1 * t)
        mod = 1.9 * math.exp(-3.6 * t) * math.sin(TWO_PI * freq * 2.756 * t)
        out[i] = (0.72 * math.sin(TWO_PI * freq * t + mod) + 0.28 * math.sin(TWO_PI * freq * 2.0 * t)) * env
    return out


def _render_kick(f_start: float = 135.0, f_end: float = 42.0, duration_sec: float = 0.26, decay: float = 12.0) -> List[float]:
    count = max(1, int(duration_sec * SAMPLE_RATE))
    out = [0.0] * count
    inv_sr = 1.0 / SAMPLE_RATE
    phase = 0.0
    for i in range(count):
        t = i * inv_sr
        freq = f_end + (f_start - f_end) * math.exp(-22.0 * t)
        phase += TWO_PI * freq * inv_sr
        env = min(1.0, i / 45.0) * math.exp(-decay * t)
        out[i] = math.sin(phase) * env
    return out


def _render_snare(rng: random.Random, duration_sec: float = 0.16, brushed: bool = False, gated: bool = False) -> List[float]:
    count = max(1, int(duration_sec * SAMPLE_RATE))
    out = [0.0] * count
    inv_sr = 1.0 / SAMPLE_RATE
    prev = 0.0
    for i in range(count):
        t = i * inv_sr
        noise = rng.uniform(-1.0, 1.0)
        hp = noise - 0.65 * prev
        prev = noise
        if brushed:
            env = math.sin(min(1.0, t / duration_sec) * math.pi) * math.exp(-5.0 * t)
            out[i] = hp * env * 0.52
        elif gated:
            env = (i / 40.0 if i < 40 else 1.0) * (1.0 if t < duration_sec * 0.72 else math.exp(-38.0 * (t - duration_sec * 0.72)))
            body = math.sin(TWO_PI * 190.0 * t) * math.exp(-18.0 * t)
            out[i] = (0.7 * hp + 0.35 * body) * env * 0.65
        else:
            env = (i / 35.0 if i < 35 else 1.0) * math.exp(-16.0 * t)
            body = math.sin(TWO_PI * 175.0 * t) * math.exp(-22.0 * t)
            out[i] = (0.62 * hp + 0.42 * body) * env
    return out


def _render_hat(rng: random.Random, duration_sec: float = 0.055, decay: float = 55.0) -> List[float]:
    count = max(1, int(duration_sec * SAMPLE_RATE))
    out = [0.0] * count
    inv_sr = 1.0 / SAMPLE_RATE
    prev = 0.0
    for i in range(count):
        t = i * inv_sr
        raw = rng.uniform(-1.0, 1.0)
        hp = raw - 0.85 * prev
        prev = raw
        env = min(1.0, i / 20.0) * math.exp(-decay * t)
        out[i] = hp * env * 0.5
    return out


# ---------------- Profile Arrangement Builders ----------------


def _arrange_ambient(
    buf: List[float],
    duration: float,
    beat_sec: float,
    bar_sec: float,
    root_hz: float,
    mode: str,
    progression: List[int],
    intensity: int,
    rng: random.Random,
) -> None:
    # Beatless slow evolving pads + shimmering harmonic overtone + sparse bell chimes
    pad_len = max(bar_sec, 3.2)
    t = 0.0
    bar = 0
    while t < duration:
        deg = progression[bar % len(progression)]
        chord = _chord_semitones(mode, deg, seventh=True)
        overlap = pad_len * 1.25
        # Low warm sub drone
        sub = _render_tone(_midi_hz(root_hz, chord[0] - 12), overlap, [(1.0, 0.9), (2.0, 0.15)], attack_sec=0.85, release_sec=1.1, detune_ratio=0.002)
        _mix_into(buf, t, sub, 0.24)
        # Wide evolving chord pad
        for idx, semi in enumerate(chord):
            hz = _midi_hz(root_hz, semi)
            pad = _render_tone(
                hz,
                overlap,
                [(1.0, 0.65), (2.0, 0.22), (3.0, 0.08)],
                attack_sec=0.9 + idx * 0.15,
                release_sec=1.2,
                vibrato_hz=0.22 + idx * 0.05,
                vibrato_depth=0.0025,
                detune_ratio=0.0035,
            )
            _mix_into(buf, t, pad, 0.14 if idx < 3 else 0.09)

        # Sparse bell-like stars/harmonics
        bell_hits = 1 + (1 if intensity >= 5 else 0)
        for _ in range(bell_hits):
            bt = t + rng.uniform(0.15, max(0.3, pad_len - 0.35))
            if bt < duration:
                mel_deg = rng.choice([0, 2, 4, 5, 6, 7, 9])
                bell_hz = _midi_hz(root_hz, _scale_degree_semitone(mode, mel_deg) + 12)
                _mix_into(buf, bt, _render_bell(bell_hz, 2.2), 0.11 + 0.008 * intensity)

        t += pad_len
        bar += 1


def _arrange_lofi(
    buf: List[float],
    duration: float,
    beat_sec: float,
    bar_sec: float,
    root_hz: float,
    mode: str,
    progression: List[int],
    intensity: int,
    rng: random.Random,
) -> None:
    kick = _render_kick(f_start=110.0, f_end=48.0, duration_sec=0.22, decay=15.0)
    snare = _render_snare(rng, duration_sec=0.14, brushed=False)
    hat = _render_hat(rng, duration_sec=0.045, decay=68.0)

    swing = beat_sec * 0.12
    bar = 0
    while bar * bar_sec < duration:
        t0 = bar * bar_sec
        deg = progression[bar % len(progression)]
        chord = _chord_semitones(mode, deg, seventh=True)

        # Warm Rhodes chords (hit on beat 1 and gentle re-attack on beat 3.5)
        for idx, semi in enumerate(chord):
            tone = _render_rhodes(_midi_hz(root_hz, semi), min(bar_sec * 0.95, 2.6))
            _mix_into(buf, t0 + idx * 0.014, tone, 0.14)
        rehit_deg = rng.choice([0, 2])
        _mix_into(buf, t0 + 2.5 * beat_sec + swing, _render_rhodes(_midi_hz(root_hz, chord[rehit_deg]), beat_sec * 1.3), 0.09)

        # Warm sub-bass root pulse
        bass_hz = _midi_hz(root_hz, chord[0] - 12)
        _mix_into(buf, t0, _render_tone(bass_hz, beat_sec * 1.9, [(1.0, 0.9), (2.0, 0.25)], attack_sec=0.02, release_sec=0.12, exp_decay=0.8), 0.26)
        _mix_into(buf, t0 + 2.0 * beat_sec, _render_tone(bass_hz, beat_sec * 1.7, [(1.0, 0.9), (2.0, 0.25)], attack_sec=0.02, release_sec=0.12, exp_decay=0.9), 0.2)

        # Soft relaxed boom-bap groove
        _mix_into(buf, t0, kick, 0.42)
        if rng.random() < 0.75:
            _mix_into(buf, t0 + 2.5 * beat_sec + swing, kick, 0.28)
        _mix_into(buf, t0 + beat_sec, snare, 0.22)
        _mix_into(buf, t0 + 3.0 * beat_sec, snare, 0.24)
        for step in range(8):
            ht = t0 + step * (beat_sec * 0.5) + (swing if step % 2 == 1 else 0.0)
            _mix_into(buf, ht, hat, 0.10 if step % 2 == 0 else 0.07)

        # Gentle lazy top melody
        if bar % 2 == 0 or rng.random() < 0.6:
            mel_step = rng.choice([0, 1, 2])
            for m in range(2):
                mt = t0 + (mel_step + m * 1.5) * beat_sec + (swing if m == 1 else 0.0)
                if mt < duration:
                    m_semi = _scale_degree_semitone(mode, deg + rng.choice([2, 4, 6, 7])) + 12
                    _mix_into(buf, mt, _render_rhodes(_midi_hz(root_hz, m_semi), beat_sec * 1.2), 0.09)
        bar += 1

    # Subtle vinyl crackle & warm hiss floor
    total = len(buf)
    for i in range(total):
        buf[i] += rng.uniform(-0.004, 0.004)
        if rng.random() < 0.00055:
            pop = rng.uniform(0.03, 0.085) * rng.choice([-1.0, 1.0])
            buf[i] += pop
            if i + 1 < total:
                buf[i + 1] += pop * 0.45


def _arrange_synthwave(
    buf: List[float],
    duration: float,
    beat_sec: float,
    bar_sec: float,
    root_hz: float,
    mode: str,
    progression: List[int],
    intensity: int,
    rng: random.Random,
) -> None:
    kick = _render_kick(f_start=155.0, f_end=44.0, duration_sec=0.22, decay=13.0)
    snare = _render_snare(rng, duration_sec=0.19, gated=True)
    hat = _render_hat(rng, duration_sec=0.05, decay=52.0)

    saw_harmonics = [(1.0, 0.55), (2.0, 0.28), (3.0, 0.18), (4.0, 0.12), (5.0, 0.08)]
    lead_harmonics = [(1.0, 0.58), (2.0, 0.24), (3.0, 0.14), (4.0, 0.06)]
    arp_pattern = rng.choice([[0, 1, 2, 1], [0, 2, 1, 2], [0, 1, 2, 3]])
    lead_motif = [rng.choice([0, 2, 4, 5, 6, 7]) for _ in range(4)]

    bar = 0
    while bar * bar_sec < duration:
        t0 = bar * bar_sec
        deg = progression[bar % len(progression)]
        chord = _chord_semitones(mode, deg, seventh=True)

        # Rolling 8th-note analog bassline
        bass_root = _midi_hz(root_hz, chord[0] - 12)
        eighth = beat_sec * 0.5
        for s in range(8):
            st = t0 + s * eighth
            if st >= duration:
                break
            b_tone = _render_tone(bass_root, eighth * 0.88, saw_harmonics, attack_sec=0.005, release_sec=0.035, exp_decay=3.6, detune_ratio=0.004)
            _mix_into(buf, st, b_tone, 0.28 if s % 2 == 0 else 0.21)

        # Rhythmic 16th-note shimmering synth arpeggio
        sixteenth = beat_sec * 0.25
        arp_gain = 0.09 + 0.006 * intensity
        for s in range(16):
            st = t0 + s * sixteenth
            if st >= duration:
                break
            tone_idx = arp_pattern[s % len(arp_pattern)] % len(chord)
            hz = _midi_hz(root_hz, chord[tone_idx] + 12)
            _mix_into(buf, st, _render_tone(hz, sixteenth * 0.92, lead_harmonics, attack_sec=0.004, release_sec=0.03, exp_decay=7.5), arp_gain)

        # Punchy 4-on-the-floor kick + gated reverb snare + offbeat hats
        for beat in range(4):
            bt = t0 + beat * beat_sec
            _mix_into(buf, bt, kick, 0.44)
            if beat in (1, 3):
                _mix_into(buf, bt, snare, 0.30)
            _mix_into(buf, bt + beat_sec * 0.5, hat, 0.14)

        # Bright synth lead hook
        for idx, m_deg in enumerate(lead_motif):
            lt = t0 + idx * beat_sec + (0.0 if idx % 2 == 0 else beat_sec * 0.5)
            if lt < duration and (idx != 2 or intensity >= 5):
                l_hz = _midi_hz(root_hz, _scale_degree_semitone(mode, deg + m_deg) + 12)
                lead = _render_tone(l_hz, beat_sec * 0.85, lead_harmonics, attack_sec=0.015, release_sec=0.09, vibrato_hz=5.2, vibrato_depth=0.004, detune_ratio=0.0045)
                _mix_into(buf, lt, lead, 0.14)
        bar += 1


def _arrange_neoclassical(
    buf: List[float],
    duration: float,
    beat_sec: float,
    bar_sec: float,
    root_hz: float,
    mode: str,
    progression: List[int],
    intensity: int,
    rng: random.Random,
) -> None:
    piano_harmonics = [(1.0, 0.72), (2.003, 0.24), (3.008, 0.11), (4.012, 0.05)]
    cello_harmonics = [(1.0, 0.62), (2.0, 0.24), (3.0, 0.12)]
    arp_order = rng.choice([[0, 1, 2, 1, 0, 2, 1, 2], [0, 2, 1, 2, 3, 2, 1, 2]])
    motif_offsets = [rng.choice([0, 2, 4, 5, 7]) for _ in range(4)]

    bar = 0
    while bar * bar_sec < duration:
        t0 = bar * bar_sec
        deg = progression[bar % len(progression)]
        chord = _chord_semitones(mode, deg, seventh=True)

        # Warm bowed cello undertone sustaining each bar
        cello_hz = _midi_hz(root_hz, chord[0] - 12)
        cello = _render_tone(cello_hz, bar_sec * 1.08, cello_harmonics, attack_sec=0.32, release_sec=0.38, vibrato_hz=4.5, vibrato_depth=0.003)
        _mix_into(buf, t0, cello, 0.15 + 0.008 * intensity)

        # Flowing felt-piano broken chord arpeggio
        eighth = beat_sec * 0.5
        for s in range(8):
            st = t0 + s * eighth
            if st >= duration:
                break
            c_idx = arp_order[s % len(arp_order)] % len(chord)
            hz = _midi_hz(root_hz, chord[c_idx])
            vel = 0.20 if s % 4 == 0 else 0.14
            note = _render_tone(hz, beat_sec * 1.85, piano_harmonics, attack_sec=0.006, release_sec=0.14, exp_decay=1.9)
            _mix_into(buf, st, note, vel)

        # Delicate upper-register piano melody
        for idx in range(2):
            mt = t0 + (idx * 2 + rng.choice([0, 0.5])) * beat_sec
            if mt < duration:
                m_semi = _scale_degree_semitone(mode, deg + motif_offsets[(bar + idx) % len(motif_offsets)]) + 12
                mel = _render_tone(_midi_hz(root_hz, m_semi), beat_sec * 2.1, piano_harmonics, attack_sec=0.008, release_sec=0.18, exp_decay=1.45)
                _mix_into(buf, mt, mel, 0.18)
        bar += 1


def _arrange_orchestral(
    buf: List[float],
    duration: float,
    beat_sec: float,
    bar_sec: float,
    root_hz: float,
    mode: str,
    progression: List[int],
    intensity: int,
    rng: random.Random,
) -> None:
    taiko = _render_kick(f_start=92.0, f_end=34.0, duration_sec=0.45, decay=5.8)
    tom = _render_kick(f_start=150.0, f_end=68.0, duration_sec=0.28, decay=9.0)
    string_harmonics = [(1.0, 0.55), (2.0, 0.28), (3.0, 0.18), (4.0, 0.10)]
    brass_harmonics = [(1.0, 0.45), (2.0, 0.32), (3.0, 0.24), (4.0, 0.16), (5.0, 0.11)]

    perc_scale = 0.25 + (intensity / 10.0) * 0.42
    bar = 0
    while bar * bar_sec < duration:
        t0 = bar * bar_sec
        deg = progression[bar % len(progression)]
        chord = _chord_semitones(mode, deg, seventh=False)

        # Wide cinematic string bed
        for idx, semi in enumerate(chord):
            hz = _midi_hz(root_hz, semi)
            s_pad = _render_tone(hz, bar_sec * 1.1, string_harmonics, attack_sec=0.24, release_sec=0.35, vibrato_hz=4.8, vibrato_depth=0.003, detune_ratio=0.005)
            _mix_into(buf, t0, s_pad, 0.13)

        # Driving staccato low-string ostinato (faster when intensity >= 7)
        sub_div = 0.5 if intensity >= 7 else 1.0
        step_sec = beat_sec * sub_div
        steps = int(round(bar_sec / step_sec))
        ost_hz = _midi_hz(root_hz, chord[0] - 12)
        for s in range(steps):
            st = t0 + s * step_sec
            if st >= duration:
                break
            accent = 0.26 if s % 4 == 0 else 0.17
            ost = _render_tone(ost_hz, step_sec * 0.72, string_harmonics, attack_sec=0.008, release_sec=0.05, exp_decay=6.0)
            _mix_into(buf, st, ost, accent)

        # Powerful brass-like harmonic swells
        if intensity >= 5 or bar % 2 == 1:
            brass_hz = _midi_hz(root_hz, chord[0] if bar % 2 == 0 else chord[2])
            brass = _render_tone(brass_hz, beat_sec * 2.2, brass_harmonics, attack_sec=0.14, release_sec=0.28, detune_ratio=0.004)
            _mix_into(buf, t0 + (0.0 if bar % 2 == 0 else beat_sec), brass, 0.12 + 0.01 * intensity)

        # Taiko/timpani hits scaled by intensity
        _mix_into(buf, t0, taiko, perc_scale)
        if intensity >= 4:
            _mix_into(buf, t0 + 2.0 * beat_sec, tom, perc_scale * 0.72)
        if intensity >= 7:
            _mix_into(buf, t0 + 1.5 * beat_sec, tom, perc_scale * 0.55)
            _mix_into(buf, t0 + 3.0 * beat_sec, taiko, perc_scale * 0.85)
            _mix_into(buf, t0 + 3.5 * beat_sec, tom, perc_scale * 0.65)
        bar += 1


def _arrange_jazz_noir(
    buf: List[float],
    duration: float,
    beat_sec: float,
    bar_sec: float,
    root_hz: float,
    mode: str,
    progression: List[int],
    intensity: int,
    rng: random.Random,
) -> None:
    brush = _render_snare(rng, duration_sec=0.18, brushed=True)
    bass_harmonics = [(1.0, 0.82), (2.0, 0.24), (3.0, 0.08)]
    trumpet_harmonics = [(1.0, 0.28), (2.0, 0.52), (3.0, 0.44), (4.0, 0.22)]  # nasal muted timbre
    swing = beat_sec * 0.18

    bar = 0
    while bar * bar_sec < duration:
        t0 = bar * bar_sec
        deg = progression[bar % len(progression)]
        next_deg = progression[(bar + 1) % len(progression)]
        chord = _chord_semitones(mode, deg, seventh=True)

        # Swung walking upright bass (4 quarter notes leading toward next root)
        walk = [
            chord[0] - 12,
            chord[1] - 12,
            chord[2] - 12,
            _scale_degree_semitone(mode, next_deg) - 12 + rng.choice([-1, 1, 2]),
        ]
        for beat, w_semi in enumerate(walk):
            bt = t0 + beat * beat_sec
            if bt < duration:
                note = _render_tone(_midi_hz(root_hz, w_semi), beat_sec * 0.92, bass_harmonics, attack_sec=0.012, release_sec=0.08, exp_decay=2.8)
                _mix_into(buf, bt, note, 0.30)

        # Smoky sparse Rhodes/piano chord comping
        comp_beat = rng.choice([0.0, 1.5, 2.0])
        comp_t = t0 + comp_beat * beat_sec + (swing if comp_beat % 1 else 0.0)
        for semi in chord[1:]:
            _mix_into(buf, comp_t, _render_rhodes(_midi_hz(root_hz, semi), beat_sec * 1.5), 0.10)

        # Brushed jazz ride/snare swing pattern
        for beat in range(4):
            bt = t0 + beat * beat_sec
            _mix_into(buf, bt, brush, 0.24 if beat in (1, 3) else 0.13)
            if beat in (1, 3):
                _mix_into(buf, bt + beat_sec * 0.5 + swing, brush, 0.11)

        # Muted trumpet expressive sparse melody
        phrase_len = rng.choice([2, 3])
        cursor = t0 + rng.choice([0.5, 1.0]) * beat_sec
        for _ in range(phrase_len):
            if cursor >= min(duration, t0 + bar_sec):
                break
            m_semi = _scale_degree_semitone(mode, deg + rng.choice([0, 2, 3, 4, 6, 7]))
            m_dur = beat_sec * rng.choice([0.9, 1.35, 1.75])
            trp = _render_tone(
                _midi_hz(root_hz, m_semi),
                m_dur,
                trumpet_harmonics,
                attack_sec=0.055,
                release_sec=0.14,
                vibrato_hz=5.0,
                vibrato_depth=0.0055,
            )
            _mix_into(buf, cursor, trp, 0.16 + 0.005 * intensity)
            cursor += m_dur + rng.uniform(0.1, 0.35) * beat_sec
        bar += 1


_ARRANGERS = {
    "ambient": _arrange_ambient,
    "lofi": _arrange_lofi,
    "synthwave": _arrange_synthwave,
    "neoclassical": _arrange_neoclassical,
    "orchestral": _arrange_orchestral,
    "jazz_noir": _arrange_jazz_noir,
}


def synthesize_procedural_wav(
    duration_sec: int,
    bpm: int,
    key_signature: str,
    prompt: str = "",
    genres: Optional[List[str]] = None,
    instruments: Optional[List[str]] = None,
    intensity_score: int = 5,
    rhythm: str = "",
    seed_key: str = "",
) -> Tuple[bytes, str]:
    """Synthesize a click-free, soft-limited procedural WAV preview. Returns (wav_bytes, profile_name)."""
    clamped_duration = max(5, min(60, int(duration_sec)))
    clamped_bpm = max(40, min(200, int(bpm)))
    clamped_intensity = max(1, min(10, int(intensity_score)))

    root_hz, mode = parse_key_signature(key_signature)
    profile = select_sound_profile(
        prompt=prompt,
        genres=genres,
        instruments=instruments,
        rhythm=rhythm,
        bpm=clamped_bpm,
    )
    rng = _make_rng(seed_key, prompt, clamped_bpm, key_signature, profile)
    progression = rng.choice(_PROGRESSIONS[mode])

    # Accurate BPM-driven timing (no 2-second minimum bar clamp)
    beat_sec = 60.0 / clamped_bpm
    bar_sec = 4.0 * beat_sec

    total_samples = SAMPLE_RATE * clamped_duration
    buf = [0.0] * total_samples

    arranger = _ARRANGERS[profile]
    arranger(
        buf=buf,
        duration=float(clamped_duration),
        beat_sec=beat_sec,
        bar_sec=bar_sec,
        root_hz=root_hz,
        mode=mode,
        progression=progression,
        intensity=clamped_intensity,
        rng=rng,
    )

    # Smooth master fade-in/out + soft tanh limiting to guarantee zero clicks or clipping
    fade_samples = min(int(SAMPLE_RATE * 0.45), total_samples // 4)
    peak = max((abs(x) for x in buf), default=0.0)
    norm_gain = (0.85 / peak) if peak > 0.85 else 1.0

    pcm_bytes = bytearray(total_samples * 2)
    pack_into = struct.pack_into
    for i in range(total_samples):
        sample = buf[i] * norm_gain
        if i < fade_samples:
            sample *= 0.5 - 0.5 * math.cos(math.pi * i / fade_samples)
        elif i >= total_samples - fade_samples:
            sample *= 0.5 - 0.5 * math.cos(math.pi * (total_samples - i) / fade_samples)
        limited = math.tanh(sample * 1.15) * 0.88
        pack_into("<h", pcm_bytes, i * 2, int(max(-1.0, min(1.0, limited)) * 32767))

    out = io.BytesIO()
    with wave.open(out, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(SAMPLE_RATE)
        wav_file.writeframes(pcm_bytes)

    return out.getvalue(), profile


class MockAudioProvider(AudioProviderBase):
    """Demo-only procedural WAV synthesizer (NOT real AI-generated music)."""

    name = "mock"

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
        # Short delay keeps frontend async polling UX realistic during local testing
        await asyncio.sleep(0.8)
        wav_bytes, profile = await asyncio.to_thread(
            synthesize_procedural_wav,
            duration_sec=duration_sec,
            bpm=bpm,
            key_signature=key_signature,
            prompt=prompt,
            genres=genres,
            instruments=instruments,
            intensity_score=intensity_score,
            rhythm=rhythm,
            seed_key=seed_key,
        )
        return AudioGenerationResult(
            audio_bytes=wav_bytes,
            mime_type="audio/wav",
            extension="wav",
            provider_name=self.name,
            provider_job_id=f"mock_{profile}_{uuid.uuid4().hex[:10]}",
            duration_sec=max(5, min(60, int(duration_sec))),
        )
