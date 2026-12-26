"""Complete Soundtrack Generation service using NumPy + Python stdlib WAV processing.

Combines each scene's selected WAV track in scene order, applies actual audio transitions
guided by the project's continuity plan (or local fallback), stores the merged WAV in the
existing GridFS `audio_files` bucket, links it on `projects.final_soundtrack`, and mirrors
one non-duplicated `tracks` document into Music Library.
"""

from __future__ import annotations

import io
import logging
import math
import uuid
import wave
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import numpy as np
from bson import ObjectId

from app.core.config import get_settings
from app.core.database import db_manager, parse_object_id, serialize_doc
from app.core.exceptions import AppError, NotFoundError
from app.core.security import create_audio_access_token, sanitize_filename
from app.models.scene_schemas import (
    AppliedTransition,
    ContinuityPlanResponse,
    FinalSoundtrackResponse,
    SceneResponse,
    SoundtrackSceneRef,
    SoundtrackSettings,
    TransitionOverride,
)
from app.providers.storage_provider import storage_provider
from app.services.scene_service import _TRANSITION_LABELS, _hydrate_scenes, build_fallback_continuity_plan

logger = logging.getLogger(__name__)

TARGET_SAMPLE_RATE = 22050
TARGET_CHANNELS = 1
TARGET_SAMPLE_WIDTH = 2  # 16-bit PCM

_TRANSITION_NOTES = {
    "crossfade": "Equal-power cosine/sine crossfade applied.",
    "smooth_fade": "Raised-cosine fade-out, brief breath, and fade-in applied.",
    "silence_break": "Fade-out, silence gap, and clean fade-in applied.",
    "tempo_ramp": "Smooth crossfade blend applied (no BPM time-stretching).",
    "energy_shift": "Gradual volume shaping and crossfade applied.",
    "harmonic_bridge": "Smooth crossfade blend applied (no harmonic rewriting).",
}


def attach_soundtrack_urls(plan_doc: dict, project_id: str, user_id: str) -> FinalSoundtrackResponse:
    """Serialize stored final_soundtrack subdocument with signed stream & download URLs."""
    s = dict(plan_doc)
    prefix = get_settings().API_V1_PREFIX
    token = create_audio_access_token(user_id=user_id, track_id=project_id, token_type="soundtrack")
    s["stream_url"] = f"{prefix}/projects/{project_id}/soundtrack/stream?token={token}"
    s["download_url"] = f"{prefix}/projects/{project_id}/soundtrack/download?token={token}"
    return FinalSoundtrackResponse(**s)


def decode_wav_to_mono_float32(wav_bytes: bytes, target_sr: int = TARGET_SAMPLE_RATE) -> np.ndarray:
    """Validate and decode WAV bytes into mono float32 samples at target_sr."""
    if not wav_bytes or len(wav_bytes) < 44 or wav_bytes[:4] != b"RIFF" or wav_bytes[8:12] != b"WAVE":
        raise AppError(
            message="One of the selected tracks is not a valid WAV file. Soundtrack combining currently supports WAV clips.",
            code="UNSUPPORTED_AUDIO_FORMAT",
            status_code=400,
        )
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            framerate = wf.getframerate()
            nframes = wf.getnframes()
            raw = wf.readframes(nframes)
    except (wave.Error, EOFError) as exc:
        raise AppError(
            message="Could not decode a selected WAV file.",
            code="INVALID_WAV_FILE",
            status_code=400,
        ) from exc

    if channels < 1 or framerate <= 0 or nframes <= 0:
        raise AppError(
            message="Selected WAV file contains no playable audio frames.",
            code="EMPTY_AUDIO_FILE",
            status_code=400,
        )

    if sampwidth == 1:
        samples = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 2:
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 4:
        samples = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise AppError(
            message=f"Unsupported WAV bit depth ({sampwidth * 8}-bit).",
            code="UNSUPPORTED_AUDIO_FORMAT",
            status_code=400,
        )

    if channels > 1:
        usable = (samples.size // channels) * channels
        samples = samples[:usable].reshape(-1, channels).mean(axis=1)

    if framerate != target_sr and samples.size > 1:
        out_len = max(1, int(round(samples.size * target_sr / framerate)))
        src_x = np.linspace(0.0, 1.0, num=samples.size, endpoint=False)
        dst_x = np.linspace(0.0, 1.0, num=out_len, endpoint=False)
        samples = np.interp(dst_x, src_x, samples).astype(np.float32)

    return np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)


def encode_mono_wav_16bit(samples: np.ndarray, sample_rate: int = TARGET_SAMPLE_RATE) -> bytes:
    """Sanitize, soft-limit, and encode mono float32 samples to 16-bit PCM WAV bytes."""
    clean = np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    peak = float(np.max(np.abs(clean))) if clean.size else 0.0
    if peak > 0.90:
        clean = clean * (0.90 / peak)
    clean = np.tanh(clean * 1.08) * 0.90
    pcm = np.clip(clean * 32767.0, -32767.0, 32767.0).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(TARGET_CHANNELS)
        wf.setsampwidth(TARGET_SAMPLE_WIDTH)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def _fade_curve(length: int, fade_in: bool) -> np.ndarray:
    if length <= 0:
        return np.empty(0, dtype=np.float32)
    t = np.linspace(0.0, math.pi, length, dtype=np.float32)
    curve = 0.5 - 0.5 * np.cos(t)  # raised cosine
    return curve if fade_in else curve[::-1]


def validate_soundtrack_settings(
    scene_volumes: Optional[Dict[str, int]],
    transition_overrides: Optional[Dict[str, TransitionOverride]],
) -> SoundtrackSettings:
    """Validate and normalize per-scene volumes (0-150%) and manual transition overrides."""
    clean_volumes: Dict[str, int] = {}
    for scene_id, raw_vol in (scene_volumes or {}).items():
        try:
            vol_int = int(round(float(raw_vol)))
        except (TypeError, ValueError) as exc:
            raise AppError(
                message=f"Invalid volume value for scene '{scene_id}': {raw_vol}",
                code="INVALID_VOLUME",
                status_code=400,
            ) from exc
        if vol_int < 0 or vol_int > 150:
            raise AppError(
                message=f"Scene volume must be between 0% and 150% (got {vol_int}%).",
                code="INVALID_VOLUME",
                status_code=400,
            )
        clean_volumes[str(scene_id)] = vol_int

    clean_overrides: Dict[str, TransitionOverride] = {}
    for pair_key, ov in (transition_overrides or {}).items():
        if isinstance(ov, dict):
            ov = TransitionOverride(**ov)
        if ov.transition_type is not None and ov.transition_type not in _TRANSITION_LABELS:
            raise AppError(
                message=f"Unsupported transition type: '{ov.transition_type}'",
                code="INVALID_TRANSITION",
                status_code=400,
            )
        max_dur = 5.0 if ov.transition_type == "silence_break" else (
            4.0 if ov.transition_type in {"tempo_ramp", "energy_shift", "harmonic_bridge"} else 6.0
        )
        dur = round(float(ov.duration_sec), 2)
        if dur < 0.5 or dur > 6.0:
            raise AppError(
                message=f"Transition duration must be between 0.5s and 6.0s (got {dur}s).",
                code="INVALID_TRANSITION_DURATION",
                status_code=400,
            )
        clean_overrides[str(pair_key)] = TransitionOverride(
            transition_type=ov.transition_type,
            duration_sec=min(dur, max_dur),
        )

    return SoundtrackSettings(
        scene_volumes=clean_volumes,
        transition_overrides=clean_overrides,
        updated_at=datetime.now(timezone.utc),
    )


def apply_scene_volume(samples: np.ndarray, volume_pct: int) -> np.ndarray:
    """Scale mono float32 clip non-destructively by percentage (0-150%)."""
    clamped_pct = max(0, min(150, int(volume_pct)))
    gain = float(clamped_pct) / 100.0
    if gain == 1.0:
        return samples.copy()
    if gain == 0.0:
        return np.zeros_like(samples, dtype=np.float32)
    return np.nan_to_num(samples * gain, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)


def _apply_transition_pair(
    acc: np.ndarray,
    nxt: np.ndarray,
    transition_type: str,
    requested_sec: float,
    sample_rate: int = TARGET_SAMPLE_RATE,
) -> Tuple[np.ndarray, float, bool]:
    """Join `acc` and `nxt` using actual DSP transitions. Returns (merged, applied_sec, was_clamped)."""
    if acc.size == 0:
        return nxt.copy(), 0.0, False
    if nxt.size == 0:
        return acc.copy(), 0.0, False

    # Clamp overlap/fade safely so short clips are never erased
    max_overlap = int(min(acc.size * 0.35, nxt.size * 0.35))
    req_clamped = max(0.5, float(requested_sec))
    req_samples = max(1, int(round(req_clamped * sample_rate)))

    if transition_type == "silence_break":
        gap_sec = min(req_clamped, 5.0)
        was_clamped = gap_sec + 1e-3 < req_clamped
        gap_samples = int(round(gap_sec * sample_rate))
        fade_out_len = min(int(round(1.2 * sample_rate)), max(1, acc.size // 4))
        fade_in_len = min(int(round(0.6 * sample_rate)), max(1, nxt.size // 4))

        a_copy = acc.copy()
        b_copy = nxt.copy()
        a_copy[-fade_out_len:] *= _fade_curve(fade_out_len, fade_in=False)
        b_copy[:fade_in_len] *= _fade_curve(fade_in_len, fade_in=True)
        gap = np.zeros(gap_samples, dtype=np.float32)
        return np.concatenate([a_copy, gap, b_copy]), round(gap_samples / sample_rate, 2), was_clamped

    if transition_type == "smooth_fade":
        desired_out = min(req_clamped * 0.6, 2.5)
        desired_in = min(req_clamped * 0.5, 2.0)
        fade_out_len = min(int(round(desired_out * sample_rate)), max(1, acc.size // 3))
        fade_in_len = min(int(round(desired_in * sample_rate)), max(1, nxt.size // 3))
        gap_samples = int(round(0.2 * sample_rate))
        was_clamped = (
            fade_out_len < int(round(desired_out * sample_rate))
            or fade_in_len < int(round(desired_in * sample_rate))
        )

        a_copy = acc.copy()
        b_copy = nxt.copy()
        a_copy[-fade_out_len:] *= _fade_curve(fade_out_len, fade_in=False)
        b_copy[:fade_in_len] *= _fade_curve(fade_in_len, fade_in=True)
        gap = np.zeros(gap_samples, dtype=np.float32)
        return (
            np.concatenate([a_copy, gap, b_copy]),
            round((fade_out_len + gap_samples + fade_in_len) / sample_rate, 2),
            was_clamped,
        )

    # Equal-power crossfade family: crossfade | tempo_ramp | energy_shift | harmonic_bridge
    cap_sec = 4.0 if transition_type in {"tempo_ramp", "energy_shift", "harmonic_bridge"} else 6.0
    cap_samples = int(round(cap_sec * sample_rate))
    overlap = min(req_samples, max_overlap, cap_samples)
    was_clamped = overlap + 1 < req_samples
    if overlap <= 1:
        return np.concatenate([acc, nxt]), 0.0, True

    t = np.linspace(0.0, math.pi / 2.0, overlap, dtype=np.float32)
    out_curve = np.cos(t)
    in_curve = np.sin(t)

    tail = acc[-overlap:].copy()
    head = nxt[:overlap].copy()
    if transition_type == "energy_shift":
        # Add subtle raised-cosine volume dip smoothing across big intensity shifts
        tail *= _fade_curve(overlap, fade_in=False) * 0.35 + out_curve * 0.65
        head *= _fade_curve(overlap, fade_in=True) * 0.35 + in_curve * 0.65
    else:
        tail *= out_curve
        head *= in_curve

    blended = tail + head
    merged = np.concatenate([acc[:-overlap], blended, nxt[overlap:]])
    return merged, round(overlap / sample_rate, 2), was_clamped


def stitch_soundtrack_wav(
    clips: List[np.ndarray],
    transitions: List[Tuple[str, float, str]],
    sample_rate: int = TARGET_SAMPLE_RATE,
    scene_volumes: Optional[List[int]] = None,
) -> Tuple[bytes, int, List[Tuple[float, bool]]]:
    """Stitch ordered mono float32 clips with optional per-scene volume scaling and transitions.

    `transitions[i]` is `(transition_type, requested_sec, label)` for `clips[i] -> clips[i+1]`.
    Returns `(wav_bytes, actual_duration_sec, [(applied_duration_sec, was_clamped), ...])`.
    """
    if not clips:
        raise AppError("At least one audio clip is required to build a soundtrack.", code="NO_AUDIO_CLIPS")

    scaled_clips = [
        apply_scene_volume(clip, scene_volumes[i] if (scene_volumes and i < len(scene_volumes)) else 100)
        for i, clip in enumerate(clips)
    ]

    merged = scaled_clips[0].astype(np.float32).copy()
    applied_meta: List[Tuple[float, bool]] = []

    for i in range(1, len(scaled_clips)):
        t_type, req_sec, _label = transitions[i - 1] if i - 1 < len(transitions) else ("crossfade", 3.0, "Crossfade")
        merged, applied_sec, was_clamped = _apply_transition_pair(
            acc=merged,
            nxt=scaled_clips[i],
            transition_type=t_type,
            requested_sec=float(req_sec),
            sample_rate=sample_rate,
        )
        applied_meta.append((applied_sec, was_clamped))

    # Apply master fade-in (0.8s) and fade-out (1.5s) clamped safely
    fade_in_len = min(int(round(0.8 * sample_rate)), max(1, merged.size // 8))
    fade_out_len = min(int(round(1.5 * sample_rate)), max(1, merged.size // 6))
    merged[:fade_in_len] *= _fade_curve(fade_in_len, fade_in=True)
    merged[-fade_out_len:] *= _fade_curve(fade_out_len, fade_in=False)

    wav_bytes = encode_mono_wav_16bit(merged, sample_rate=sample_rate)
    actual_duration_sec = max(1, int(round(merged.size / sample_rate)))
    return wav_bytes, actual_duration_sec, applied_meta


def _resolve_scene_track_id(scene: SceneResponse) -> Optional[str]:
    if scene.selected_track and scene.selected_track.id:
        return scene.selected_track.id
    return scene.selected_track_id


async def update_soundtrack_settings(
    user_id: str,
    project_id: str,
    scene_volumes: Optional[Dict[str, int]],
    transition_overrides: Optional[Dict[str, TransitionOverride]],
) -> SoundtrackSettings:
    """Validate and persist per-scene volume and transition overrides on the project document."""
    db = db_manager.require_db()
    pid = parse_object_id(project_id, "project_id")
    uid = parse_object_id(user_id, "user_id")
    proj = await db.projects.find_one({"_id": pid, "user_id": uid}, {"_id": 1})
    if not proj:
        raise NotFoundError("Project not found.")

    settings_obj = validate_soundtrack_settings(scene_volumes, transition_overrides)
    await db.projects.update_one(
        {"_id": pid, "user_id": uid},
        {
            "$set": {
                "soundtrack_settings": settings_obj.model_dump(mode="python"),
                "updated_at": settings_obj.updated_at,
            }
        },
    )
    return settings_obj


async def generate_project_soundtrack(
    user_id: str,
    project_id: str,
    title_override: Optional[str] = None,
    scene_volumes: Optional[Dict[str, int]] = None,
    transition_overrides: Optional[Dict[str, TransitionOverride]] = None,
) -> FinalSoundtrackResponse:
    """Combine selected WAV audio from all ordered scenes using volumes & transitions, persisting safely."""
    db = db_manager.require_db()
    pid = parse_object_id(project_id, "project_id")
    uid = parse_object_id(user_id, "user_id")

    proj = await db.projects.find_one({"_id": pid, "user_id": uid})
    if not proj:
        raise NotFoundError("Project not found.")

    # Resolve editing settings: request values override stored settings; missing keys default cleanly
    stored_raw = proj.get("soundtrack_settings") if isinstance(proj.get("soundtrack_settings"), dict) else {}
    effective_settings = validate_soundtrack_settings(
        scene_volumes=scene_volumes if scene_volumes is not None else stored_raw.get("scene_volumes"),
        transition_overrides=(
            transition_overrides
            if transition_overrides is not None
            else stored_raw.get("transition_overrides")
        ),
    )

    scene_docs = (
        await db.scenes.find({"project_id": pid, "user_id": uid})
        .sort([("order_index", 1), ("created_at", 1)])
        .to_list(length=200)
    )
    if len(scene_docs) < 2:
        raise AppError(
            message="Add at least 2 scenes to combine a complete soundtrack.",
            code="NOT_ENOUGH_SCENES",
            status_code=400,
        )

    scenes = await _hydrate_scenes(db, user_id, scene_docs)

    missing_titles: List[str] = []
    selected_tracks = []
    for s in scenes:
        track = s.selected_track
        if track is None and s.selected_track_id:
            t_doc = await db.tracks.find_one({"_id": parse_object_id(s.selected_track_id, "track_id"), "user_id": uid})
            if t_doc:
                from app.services.library_service import attach_audio_urls

                track = attach_audio_urls(t_doc, user_id)
        if track is None:
            missing_titles.append(f"Scene {s.order_index} ({s.title})")
        else:
            selected_tracks.append(track)

    if missing_titles:
        raise AppError(
            message=f"Select generated audio for every scene before combining. Missing: {', '.join(missing_titles)}.",
            code="MISSING_SCENE_AUDIO",
            status_code=400,
        )

    # Read and decode WAV bytes for every selected scene track
    clips: List[np.ndarray] = []
    volume_list: List[int] = []
    included_refs: List[SoundtrackSceneRef] = []
    genres_seen: List[str] = []
    instruments_seen: List[str] = []
    bpms: List[int] = []
    intensities: List[int] = []

    for scene, track in zip(scenes, selected_tracks):
        raw_bytes = await storage_provider.read_audio_bytes(track.storage.file_id)
        clip = decode_wav_to_mono_float32(raw_bytes, target_sr=TARGET_SAMPLE_RATE)
        vol_pct = effective_settings.scene_volumes.get(scene.id, 100)
        clips.append(clip)
        volume_list.append(vol_pct)

        concept_title = None
        if scene.analysis:
            matched = next(
                (c for c in scene.analysis.concepts if c.concept_id == track.concept_id),
                None,
            )
            if matched:
                concept_title = matched.title

        included_refs.append(
            SoundtrackSceneRef(
                scene_id=scene.id,
                order_index=scene.order_index,
                title=scene.title,
                track_id=track.id,
                concept_id=track.concept_id,
                concept_title=concept_title or track.title,
                duration_sec=int(round(clip.size / TARGET_SAMPLE_RATE)),
                volume_pct=vol_pct,
            )
        )
        genres_seen.extend(track.metadata.genres or [])
        instruments_seen.extend(track.metadata.instruments or [])
        bpms.append(int(track.metadata.bpm or 90))
        intensities.append(int(track.metadata.intensity_score or 5))

    # Load saved continuity plan or build deterministic local fallback (no Groq call required)
    saved_plan_raw = proj.get("continuity_plan")
    continuity_plan: Optional[ContinuityPlanResponse] = None
    if isinstance(saved_plan_raw, dict):
        try:
            continuity_plan = ContinuityPlanResponse(**saved_plan_raw)
        except Exception:
            continuity_plan = None

    if continuity_plan is None or not continuity_plan.transitions:
        continuity_plan = build_fallback_continuity_plan(
            project_id=project_id,
            project_title=proj.get("title", "Project"),
            scenes=scenes,
        )

    plan_by_pair: Dict[Tuple[str, str], object] = {
        (tr.from_scene_id, tr.to_scene_id): tr for tr in continuity_plan.transitions
    }

    transition_specs: List[Tuple[str, float, str]] = []
    transition_custom_flags: List[bool] = []
    for i in range(len(scenes) - 1):
        pair_key = f"{scenes[i].id}:{scenes[i + 1].id}"
        tr = plan_by_pair.get((scenes[i].id, scenes[i + 1].id))
        base_type = tr.transition_type if tr is not None else "crossfade"
        base_dur = float(tr.recommended_duration_sec) if tr is not None else 3.0
        base_label = tr.transition_label if tr is not None else "Crossfade"

        ov = effective_settings.transition_overrides.get(pair_key)
        if ov is not None:
            t_type = ov.transition_type or base_type
            t_label = _TRANSITION_LABELS.get(t_type, base_label)
            transition_specs.append((t_type, float(ov.duration_sec), t_label))
            transition_custom_flags.append(True)
        else:
            transition_specs.append((base_type, base_dur, base_label))
            transition_custom_flags.append(False)

    wav_bytes, actual_duration_sec, applied_meta = stitch_soundtrack_wav(
        clips=clips,
        transitions=transition_specs,
        sample_rate=TARGET_SAMPLE_RATE,
        scene_volumes=volume_list,
    )

    applied_transitions: List[AppliedTransition] = []
    for i in range(len(scenes) - 1):
        t_type, req_sec, t_label = transition_specs[i]
        applied_sec, was_clamped = applied_meta[i]
        note = _TRANSITION_NOTES.get(t_type, "Transition applied.")
        if was_clamped:
            note = f"{note} Clamped from {req_sec:.1f}s to {applied_sec:.2f}s to protect short scene audio."
        applied_transitions.append(
            AppliedTransition(
                from_scene_id=scenes[i].id,
                to_scene_id=scenes[i + 1].id,
                from_order_index=scenes[i].order_index,
                to_order_index=scenes[i + 1].order_index,
                transition_type=t_type,
                transition_label=t_label,
                requested_duration_sec=round(req_sec, 2),
                applied_duration_sec=applied_sec,
                was_clamped=was_clamped,
                is_custom=transition_custom_flags[i],
                note=note,
            )
        )

    # Safe regeneration: keep track of previous GridFS file so we delete it ONLY AFTER new save succeeds
    prev_soundtrack = proj.get("final_soundtrack") if isinstance(proj.get("final_soundtrack"), dict) else None
    old_file_id = prev_soundtrack.get("file_id") if prev_soundtrack else None
    old_library_track_id = prev_soundtrack.get("library_track_id") if prev_soundtrack else None

    soundtrack_title = (
        (title_override or "").strip()
        or f"{proj.get('title', 'Project')} — Complete Soundtrack"
    )[:120]
    slug = sanitize_filename(soundtrack_title)
    filename = f"{slug}-{actual_duration_sec}s.wav"

    # Step 1: Upload new WAV to existing GridFS `audio_files` bucket
    new_file_id, file_size = await storage_provider.save_audio(
        filename=filename,
        audio_bytes=wav_bytes,
        mime_type="audio/wav",
        metadata={
            "user_id": user_id,
            "project_id": project_id,
            "kind": "final_soundtrack",
        },
    )

    now = datetime.now(timezone.utc)
    avg_bpm = int(round(sum(bpms) / len(bpms))) if bpms else 90
    avg_intensity = int(round(sum(intensities) / len(intensities))) if intensities else 5
    first_emo = scenes[0].analysis.emotions.primary if scenes[0].analysis else (proj.get("overall_mood") or "Cinematic")
    last_key = selected_tracks[0].metadata.key_signature if selected_tracks else "A minor"
    summary_prompt = "Combined soundtrack: " + " → ".join(
        f"S{r.order_index} {r.title} ({r.duration_sec}s)" for r in included_refs
    )

    track_metadata = {
        "duration_sec": actual_duration_sec,
        "bpm": avg_bpm,
        "key_signature": last_key,
        "time_signature": "4/4",
        "intensity": "High" if avg_intensity >= 8 else ("Medium" if avg_intensity >= 4 else "Low"),
        "intensity_score": avg_intensity,
        "primary_emotion": first_emo,
        "secondary_emotions": [],
        "genres": list(dict.fromkeys(genres_seen))[:5] or ["Soundtrack"],
        "instruments": list(dict.fromkeys(instruments_seen))[:8],
        "provider": "mock",
        "ai_generated": False,
        "attribution": "Combined from scene cues in AI Music Mood and Scene Composer",
        "track_kind": "final_soundtrack",
        "project_title": proj.get("title", "Project"),
    }

    try:
        # Step 2: Upsert single Music Library `tracks` document pointing to the SAME GridFS file_id
        existing_lib_track = None
        if old_library_track_id:
            existing_lib_track = await db.tracks.find_one(
                {"_id": parse_object_id(old_library_track_id, "library_track_id"), "user_id": uid}
            )
        if existing_lib_track is None:
            existing_lib_track = await db.tracks.find_one(
                {
                    "user_id": uid,
                    "project_id": pid,
                    "metadata.track_kind": "final_soundtrack",
                }
            )

        storage_doc = {
            "backend": storage_provider.backend_name,
            "file_id": new_file_id,
            "mime_type": "audio/wav",
            "file_size_bytes": file_size,
            "extension": "wav",
        }
        tags = list(dict.fromkeys(["final-soundtrack", "soundtrack", *(g.lower() for g in track_metadata["genres"][:3])]))[:10]

        if existing_lib_track is not None:
            lib_track_oid: ObjectId = existing_lib_track["_id"]
            await db.tracks.update_one(
                {"_id": lib_track_oid, "user_id": uid},
                {
                    "$set": {
                        "title": soundtrack_title,
                        "prompt_used": summary_prompt[:600],
                        "storage": storage_doc,
                        "tags": tags,
                        "metadata": track_metadata,
                        "updated_at": now,
                    }
                },
            )
        else:
            lib_doc = {
                "user_id": uid,
                "composition_id": pid,
                "concept_id": "final_soundtrack",
                "project_id": pid,
                "scene_id": None,
                "title": soundtrack_title,
                "prompt_used": summary_prompt[:600],
                "storage": storage_doc,
                "is_favorite": False,
                "collection_ids": [],
                "tags": tags,
                "metadata": track_metadata,
                "created_at": now,
                "updated_at": now,
            }
            ins = await db.tracks.insert_one(lib_doc)
            lib_track_oid = ins.inserted_id

        # Step 3: Persist `final_soundtrack` subdocument on `projects`
        created_at = prev_soundtrack.get("created_at", now) if prev_soundtrack else now
        soundtrack_doc = {
            "id": prev_soundtrack.get("id") if prev_soundtrack else f"soundtrack_{uuid.uuid4().hex[:10]}",
            "project_id": project_id,
            "title": soundtrack_title,
            "library_track_id": str(lib_track_oid),
            "file_id": new_file_id,
            "mime_type": "audio/wav",
            "extension": "wav",
            "file_size_bytes": file_size,
            "duration_sec": actual_duration_sec,
            "scene_count": len(included_refs),
            "included_scenes": [r.model_dump() for r in included_refs],
            "applied_transitions": [t.model_dump() for t in applied_transitions],
            "continuity_source": continuity_plan.source,
            "created_at": created_at,
            "updated_at": now,
        }
        await db.projects.update_one(
            {"_id": pid, "user_id": uid},
            {
                "$set": {
                    "final_soundtrack": soundtrack_doc,
                    "soundtrack_settings": effective_settings.model_dump(mode="python"),
                    "updated_at": now,
                }
            },
        )
    except Exception:
        # Roll back the newly uploaded GridFS file; previous soundtrack stays intact
        await storage_provider.delete_audio(new_file_id)
        raise

    # Step 4: Only after DB writes succeed, remove previous soundtrack GridFS file
    if old_file_id and old_file_id != new_file_id:
        await storage_provider.delete_audio(str(old_file_id))

    return attach_soundtrack_urls(soundtrack_doc, project_id=project_id, user_id=user_id)


async def get_project_soundtrack_payload(user_id: str, project_id: str) -> Tuple[bytes, str, str]:
    """Load merged final soundtrack WAV bytes, mime type, and safe download filename."""
    db = db_manager.require_db()
    pid = parse_object_id(project_id, "project_id")
    uid = parse_object_id(user_id, "user_id")
    proj = await db.projects.find_one({"_id": pid, "user_id": uid}, {"final_soundtrack": 1})
    if not proj or not isinstance(proj.get("final_soundtrack"), dict):
        raise NotFoundError("Final soundtrack not found for this project.")

    fs = proj["final_soundtrack"]
    audio_bytes = await storage_provider.read_audio_bytes(fs["file_id"])
    mime_type = fs.get("mime_type", "audio/wav")
    ext = fs.get("extension", "wav")
    dur = fs.get("duration_sec", 0)
    filename = f"{sanitize_filename(fs.get('title', 'soundtrack'))}-{dur}s.{ext}"
    return audio_bytes, mime_type, filename
