"""Multi-scene project service with continuity-aware scene-wise music suggestions."""

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from bson import ObjectId

from app.ai.groq_client import groq_client
from app.ai.output_parser import parse_json_object
from app.ai.prompt_templates import (
    CONTINUITY_SYSTEM_PROMPT,
    build_continuity_user_prompt,
)
from app.core.database import db_manager, parse_object_id, serialize_doc
from app.core.exceptions import AppError, NotFoundError
from app.models.composition_schemas import AnalyzeRequest
from app.models.scene_schemas import (
    ContinuityPlanResponse,
    ProjectCreateRequest,
    ProjectDetailResponse,
    ProjectResponse,
    ProjectUpdateRequest,
    SceneAnalysisSummary,
    SceneCreateRequest,
    SceneJobSummary,
    SceneMoodSummary,
    SceneResponse,
    SceneSuggestRequest,
    SceneSuggestResponse,
    SceneTransitionItem,
    SceneUpdateRequest,
    SoundtrackSettings,
)
from app.providers.storage_provider import storage_provider
from app.services.composition_service import analyze_and_compose
from app.services.library_service import attach_audio_urls

logger = logging.getLogger(__name__)

_TRANSITION_LABELS: Dict[str, str] = {
    "crossfade": "Crossfade",
    "smooth_fade": "Smooth fade-out & fade-in",
    "tempo_ramp": "Gradual tempo transition",
    "energy_shift": "Gradual emotional/energy transition",
    "harmonic_bridge": "Harmonic key bridge",
    "silence_break": "Brief silence / dramatic break",
}

_PITCH_CLASS = {
    "c": 0, "c#": 1, "db": 1, "d": 2, "d#": 3, "eb": 3,
    "e": 4, "f": 5, "f#": 6, "gb": 6, "g": 7, "g#": 8,
    "ab": 8, "a": 9, "a#": 10, "bb": 10, "b": 11,
}


def _derive_scene_status(
    has_composition: bool,
    latest_job: SceneJobSummary | None,
    has_track: bool,
) -> str:
    if latest_job:
        if latest_job.status in {"queued", "processing"}:
            return "generating"
        if latest_job.status == "failed":
            return "failed"
        if latest_job.status == "completed" and has_track:
            return "completed"
    if has_track:
        return "completed"
    if has_composition:
        return "analyzed"
    return "not_analyzed"


async def _hydrate_scenes(db, user_id: str, scene_docs: List[dict]) -> List[SceneResponse]:
    if not scene_docs:
        return []

    comp_ids = [s["latest_composition_id"] for s in scene_docs if s.get("latest_composition_id")]
    track_ids = [s["selected_track_id"] for s in scene_docs if s.get("selected_track_id")]
    scene_ids = [s["_id"] for s in scene_docs]

    # Hydrate latest composition analysis per scene
    summaries: Dict[str, SceneMoodSummary] = {}
    analyses: Dict[str, SceneAnalysisSummary] = {}
    if comp_ids:
        comp_docs = await db.compositions.find({"_id": {"$in": comp_ids}}).to_list(length=len(comp_ids))
        for d in comp_docs:
            cid = str(d["_id"])
            cs = serialize_doc(d)
            assert cs is not None
            first_concept = (cs.get("concepts") or [{}])[0]
            mp = first_concept.get("musical_params") or {}
            emotions = cs.get("emotions") or {}
            meta = cs.get("metadata") or {}
            summaries[cid] = SceneMoodSummary(
                primary_emotion=emotions.get("primary"),
                intensity_score=mp.get("intensity_score"),
                tempo_bpm=mp.get("tempo_bpm"),
                key_signature=mp.get("key_signature"),
            )
            analyses[cid] = SceneAnalysisSummary(
                composition_id=cid,
                emotions=emotions,
                concepts=cs.get("concepts") or [],
                suggested_title=meta.get("suggested_title"),
                mood_summary=meta.get("mood_summary"),
                tags=meta.get("tags") or [],
            )

    # Hydrate latest generation jobs per scene and per (scene, concept_id)
    uid_oid = parse_object_id(user_id, "user_id")
    scene_comp_map = {
        str(s["_id"]): str(s["latest_composition_id"])
        for s in scene_docs
        if s.get("latest_composition_id")
    }
    latest_jobs: Dict[str, SceneJobSummary] = {}
    concept_jobs_by_scene: Dict[str, Dict[str, SceneJobSummary]] = {str(s["_id"]): {} for s in scene_docs}
    job_docs = await db.generation_jobs.find(
        {"scene_id": {"$in": scene_ids}, "user_id": uid_oid}
    ).sort("created_at", -1).to_list(length=max(100, len(scene_ids) * 15))
    for j in job_docs:
        sid = str(j["scene_id"])
        js = serialize_doc(j)
        assert js is not None
        summary = SceneJobSummary(
            id=js["id"],
            status=js.get("status", "queued"),
            progress_pct=int(js.get("progress_pct", 0)),
            provider=js.get("provider", "mock"),
            concept_id=js.get("concept_id"),
            duration_sec=js.get("duration_sec"),
            error_message=js.get("error_message"),
            track_id=js.get("track_id"),
        )
        if sid not in latest_jobs:
            latest_jobs[sid] = summary
        cid_key = js.get("concept_id")
        if (
            cid_key
            and js.get("composition_id") == scene_comp_map.get(sid)
            and cid_key not in concept_jobs_by_scene[sid]
        ):
            concept_jobs_by_scene[sid][cid_key] = summary

    # Hydrate selected track (backward compat) and all tracks per (scene, concept_id)
    tracks_by_id: Dict[str, dict] = {}
    concept_tracks_by_scene: Dict[str, Dict[str, dict]] = {str(s["_id"]): {} for s in scene_docs}
    track_query_or = [{"scene_id": {"$in": scene_ids}}]
    if track_ids:
        track_query_or.append({"_id": {"$in": track_ids}})
    t_docs = await db.tracks.find(
        {"user_id": uid_oid, "$or": track_query_or}
    ).sort("created_at", -1).to_list(length=max(100, len(scene_ids) * 15))
    for t in t_docs:
        tid = str(t["_id"])
        tr = attach_audio_urls(t, user_id)
        tracks_by_id[tid] = tr
        ts = serialize_doc(t)
        assert ts is not None
        sid = ts.get("scene_id")
        cid_key = ts.get("concept_id")
        if (
            sid in concept_tracks_by_scene
            and cid_key
            and ts.get("composition_id") == scene_comp_map.get(sid)
            and cid_key not in concept_tracks_by_scene[sid]
        ):
            concept_tracks_by_scene[sid][cid_key] = tr

    responses: List[SceneResponse] = []
    for doc in scene_docs:
        s = serialize_doc(doc)
        assert s is not None
        comp_id = s.get("latest_composition_id")
        track_id = s.get("selected_track_id")
        c_jobs = concept_jobs_by_scene.get(s["id"], {})
        c_tracks = concept_tracks_by_scene.get(s["id"], {})
        job_summary = latest_jobs.get(s["id"])
        track_resp = tracks_by_id.get(track_id) if track_id else None
        if track_resp is None and c_tracks:
            track_resp = next(iter(c_tracks.values()))
        s["mood_summary"] = summaries.get(comp_id) if comp_id else None
        s["analysis"] = analyses.get(comp_id) if comp_id else None
        s["latest_job"] = job_summary
        s["selected_track"] = track_resp
        s["concept_jobs"] = c_jobs
        s["concept_tracks"] = c_tracks
        any_generating = any(j.status in {"queued", "processing"} for j in c_jobs.values())
        s["status"] = (
            "generating"
            if any_generating
            else _derive_scene_status(
                has_composition=bool(comp_id and comp_id in analyses),
                latest_job=job_summary,
                has_track=bool(track_resp is not None or c_tracks),
            )
        )
        responses.append(SceneResponse(**s))
    return responses


def _to_scene_response(doc: dict, summaries: Dict[str, SceneMoodSummary]) -> SceneResponse:
    s = serialize_doc(doc)
    assert s is not None
    comp_id = s.get("latest_composition_id")
    s["mood_summary"] = summaries.get(comp_id) if comp_id else None
    s["status"] = "analyzed" if comp_id else "not_analyzed"
    return SceneResponse(**s)


async def list_projects(user_id: str) -> List[ProjectResponse]:
    db = db_manager.require_db()
    uid = parse_object_id(user_id, "user_id")
    docs = await db.projects.find({"user_id": uid}).sort("updated_at", -1).to_list(length=100)
    return [ProjectResponse(**serialize_doc(d)) for d in docs]


async def create_project(user_id: str, payload: ProjectCreateRequest) -> ProjectResponse:
    db = db_manager.require_db()
    now = datetime.now(timezone.utc)
    doc = {
        "user_id": parse_object_id(user_id, "user_id"),
        "title": payload.title.strip(),
        "description": (payload.description or "").strip(),
        "project_type": payload.project_type,
        "overall_mood": (payload.overall_mood or "").strip(),
        "scene_count": 0,
        "created_at": now,
        "updated_at": now,
    }
    res = await db.projects.insert_one(doc)
    doc["_id"] = res.inserted_id
    return ProjectResponse(**serialize_doc(doc))


async def get_project_detail(user_id: str, project_id: str) -> ProjectDetailResponse:
    db = db_manager.require_db()
    pid = parse_object_id(project_id, "project_id")
    uid = parse_object_id(user_id, "user_id")
    proj = await db.projects.find_one({"_id": pid, "user_id": uid})
    if not proj:
        raise NotFoundError("Project not found.")

    scene_docs = (
        await db.scenes.find({"project_id": pid, "user_id": uid})
        .sort([("order_index", 1), ("created_at", 1)])
        .to_list(length=200)
    )
    scenes = await _hydrate_scenes(db, user_id, scene_docs)
    proj_serialized = serialize_doc(proj)
    assert proj_serialized is not None
    proj_serialized["scene_count"] = len(scenes)
    saved_plan = proj_serialized.pop("continuity_plan", None)
    continuity_plan = None
    if isinstance(saved_plan, dict):
        try:
            continuity_plan = ContinuityPlanResponse(**saved_plan)
        except Exception:
            continuity_plan = None

    saved_soundtrack = proj_serialized.pop("final_soundtrack", None)
    final_soundtrack = None
    if isinstance(saved_soundtrack, dict):
        try:
            from app.services.soundtrack_service import attach_soundtrack_urls

            final_soundtrack = attach_soundtrack_urls(saved_soundtrack, project_id=project_id, user_id=user_id)
        except Exception:
            final_soundtrack = None

    saved_settings = proj_serialized.pop("soundtrack_settings", None)
    soundtrack_settings = None
    if isinstance(saved_settings, dict):
        try:
            soundtrack_settings = SoundtrackSettings(**saved_settings)
        except Exception:
            soundtrack_settings = None

    return ProjectDetailResponse(
        **proj_serialized,
        scenes=scenes,
        continuity_plan=continuity_plan,
        soundtrack_settings=soundtrack_settings,
        final_soundtrack=final_soundtrack,
    )


async def update_project(user_id: str, project_id: str, payload: ProjectUpdateRequest) -> ProjectResponse:
    db = db_manager.require_db()
    pid = parse_object_id(project_id, "project_id")
    uid = parse_object_id(user_id, "user_id")
    updates = {k: v for k, v in payload.model_dump(exclude_none=True).items()}
    updates["updated_at"] = datetime.now(timezone.utc)
    res = await db.projects.find_one_and_update(
        {"_id": pid, "user_id": uid},
        {"$set": updates},
        return_document=True,
    )
    if not res:
        raise NotFoundError("Project not found.")
    return ProjectResponse(**serialize_doc(res))


async def delete_project(user_id: str, project_id: str) -> None:
    db = db_manager.require_db()
    pid = parse_object_id(project_id, "project_id")
    uid = parse_object_id(user_id, "user_id")
    proj = await db.projects.find_one_and_delete({"_id": pid, "user_id": uid})
    if not proj:
        raise NotFoundError("Project not found.")
    await db.scenes.delete_many({"project_id": pid, "user_id": uid})

    # Clean up ONLY the project-level final soundtrack Library track and GridFS file
    # (preserve ordinary scene concept tracks).
    fs = proj.get("final_soundtrack") if isinstance(proj.get("final_soundtrack"), dict) else None
    if fs:
        if fs.get("library_track_id"):
            await db.tracks.delete_one(
                {
                    "_id": parse_object_id(str(fs["library_track_id"]), "library_track_id"),
                    "user_id": uid,
                    "metadata.track_kind": "final_soundtrack",
                }
            )
        if fs.get("file_id"):
            await storage_provider.delete_audio(str(fs["file_id"]))
    else:
        await db.tracks.delete_many(
            {"user_id": uid, "project_id": pid, "metadata.track_kind": "final_soundtrack"}
        )


async def add_scene(user_id: str, project_id: str, payload: SceneCreateRequest) -> SceneResponse:
    db = db_manager.require_db()
    pid = parse_object_id(project_id, "project_id")
    uid = parse_object_id(user_id, "user_id")
    proj = await db.projects.find_one({"_id": pid, "user_id": uid})
    if not proj:
        raise NotFoundError("Project not found.")

    count = await db.scenes.count_documents({"project_id": pid, "user_id": uid})
    order_index = payload.order_index or (count + 1)
    now = datetime.now(timezone.utc)
    doc = {
        "project_id": pid,
        "user_id": uid,
        "order_index": order_index,
        "title": payload.title.strip(),
        "description": payload.description.strip(),
        "target_duration_sec": payload.target_duration_sec,
        "desired_mood_hint": (payload.desired_mood_hint or "").strip(),
        "transition_note": (payload.transition_note or "").strip(),
        "latest_composition_id": None,
        "selected_track_id": None,
        "created_at": now,
        "updated_at": now,
    }
    res = await db.scenes.insert_one(doc)
    doc["_id"] = res.inserted_id
    await db.projects.update_one(
        {"_id": pid, "user_id": uid},
        {"$set": {"scene_count": count + 1, "updated_at": now}},
    )
    return _to_scene_response(doc, {})


async def update_scene(
    user_id: str,
    project_id: str,
    scene_id: str,
    payload: SceneUpdateRequest,
) -> SceneResponse:
    db = db_manager.require_db()
    pid = parse_object_id(project_id, "project_id")
    sid = parse_object_id(scene_id, "scene_id")
    uid = parse_object_id(user_id, "user_id")
    updates = payload.model_dump(exclude_none=True)
    if "selected_track_id" in updates and updates["selected_track_id"]:
        track_oid = parse_object_id(updates["selected_track_id"], "selected_track_id")
        track_doc = await db.tracks.find_one({"_id": track_oid, "user_id": uid})
        if not track_doc:
            raise NotFoundError("Selected track not found.")
        if track_doc.get("scene_id") != sid or track_doc.get("project_id") != pid:
            raise AppError(
                message="Selected track does not belong to this scene.",
                code="INVALID_SCENE_TRACK",
                status_code=400,
            )
        updates["selected_track_id"] = track_oid
    updates["updated_at"] = datetime.now(timezone.utc)
    doc = await db.scenes.find_one_and_update(
        {"_id": sid, "project_id": pid, "user_id": uid},
        {"$set": updates},
        return_document=True,
    )
    if not doc:
        raise NotFoundError("Scene not found.")
    return (await _hydrate_scenes(db, user_id, [doc]))[0]


async def delete_scene(user_id: str, project_id: str, scene_id: str) -> None:
    db = db_manager.require_db()
    pid = parse_object_id(project_id, "project_id")
    sid = parse_object_id(scene_id, "scene_id")
    uid = parse_object_id(user_id, "user_id")
    res = await db.scenes.delete_one({"_id": sid, "project_id": pid, "user_id": uid})
    if res.deleted_count == 0:
        raise NotFoundError("Scene not found.")
    count = await db.scenes.count_documents({"project_id": pid, "user_id": uid})
    await db.projects.update_one(
        {"_id": pid, "user_id": uid},
        {"$set": {"scene_count": count, "updated_at": datetime.now(timezone.utc)}},
    )


async def suggest_scene_music(
    user_id: str,
    project_id: str,
    scene_id: str,
    payload: SceneSuggestRequest,
) -> SceneSuggestResponse:
    """Analyze a scene while injecting neighboring scene context for musical continuity."""
    db = db_manager.require_db()
    pid = parse_object_id(project_id, "project_id")
    sid = parse_object_id(scene_id, "scene_id")
    uid = parse_object_id(user_id, "user_id")

    proj = await db.projects.find_one({"_id": pid, "user_id": uid})
    if not proj:
        raise NotFoundError("Project not found.")

    all_scenes = await db.scenes.find({"project_id": pid, "user_id": uid}).sort("order_index", 1).to_list(length=200)
    idx = next((i for i, s in enumerate(all_scenes) if s["_id"] == sid), None)
    if idx is None:
        raise NotFoundError("Scene not found.")
    current = all_scenes[idx]

    continuity_lines = [
        f"Project: '{proj['title']}' ({proj.get('project_type', 'film')}). Overall mood: {proj.get('overall_mood') or 'unspecified'}.",
        f"This is Scene {current.get('order_index', idx + 1)} of {len(all_scenes)}.",
    ]
    if idx > 0:
        prev_scene = all_scenes[idx - 1]
        continuity_lines.append(
            f"Previous Scene '{prev_scene['title']}': {prev_scene['description'][:200]}"
        )
        if prev_scene.get("latest_composition_id"):
            prev_comp = await db.compositions.find_one({"_id": prev_scene["latest_composition_id"]})
            if prev_comp and prev_comp.get("concepts"):
                p0 = prev_comp["concepts"][0].get("musical_params", {})
                continuity_lines.append(
                    f"Previous Scene Music: {prev_comp['emotions'].get('primary')}, "
                    f"{p0.get('tempo_bpm')} BPM, key {p0.get('key_signature')}, "
                    f"intensity {p0.get('intensity_score')}/10. "
                    "Keep harmonic/instrumental continuity where appropriate."
                )
    if idx + 1 < len(all_scenes):
        next_scene = all_scenes[idx + 1]
        continuity_lines.append(
            f"Next Scene '{next_scene['title']}': {next_scene['description'][:180]}"
        )
    if current.get("transition_note"):
        continuity_lines.append(f"Transition Goal: {current['transition_note']}")

    prefs = payload.preferences.model_copy(
        update={"duration_sec": min(120, max(5, current.get("target_duration_sec", 30)))}
    )
    analyze_req = AnalyzeRequest(
        description=current["description"],
        scene_title=current["title"],
        desired_mood_hint=current.get("desired_mood_hint") or proj.get("overall_mood") or None,
        preferences=prefs,
        project_id=project_id,
        scene_id=scene_id,
    )
    composition = await analyze_and_compose(
        user_id=user_id,
        payload=analyze_req,
        continuity_context="\n".join(continuity_lines),
    )

    updated_scene = await db.scenes.find_one_and_update(
        {"_id": sid, "project_id": pid, "user_id": uid},
        {
            "$set": {
                "latest_composition_id": ObjectId(composition.id),
                "updated_at": datetime.now(timezone.utc),
            }
        },
        return_document=True,
    )
    hydrated = (await _hydrate_scenes(db, user_id, [updated_scene]))[0]
    return SceneSuggestResponse(
        scene=hydrated,
        composition=composition,
    )


def _key_pitch_and_minor(key_sig: Optional[str]) -> Tuple[Optional[int], bool]:
    if not key_sig:
        return None, False
    parts = key_sig.strip().lower().split()
    if not parts:
        return None, False
    pc = _PITCH_CLASS.get(parts[0])
    is_minor = "min" in key_sig.lower() or "dorian" in key_sig.lower() or "phrygian" in key_sig.lower() or "aeolian" in key_sig.lower()
    return pc, is_minor


def _describe_key_relationship(key_from: Optional[str], key_to: Optional[str]) -> Optional[str]:
    if not key_from or not key_to:
        return None
    if key_from.strip().lower() == key_to.strip().lower():
        return "Same key"
    pc1, m1 = _key_pitch_and_minor(key_from)
    pc2, m2 = _key_pitch_and_minor(key_to)
    if pc1 is None or pc2 is None:
        return "Key change"
    diff = (pc2 - pc1) % 12
    # Relative major/minor pair (3 semitones apart with opposite quality)
    if m1 != m2 and diff in (3, 9):
        return "Relative major/minor"
    # Circle of fifths neighbors (dominant / subdominant)
    if diff in (5, 7):
        return "Adjacent fifth (smooth)"
    if diff == 0:
        return "Parallel major/minor"
    return "Contrasting key shift"


def _scene_primary_concept(scene: SceneResponse):
    if scene.analysis and scene.analysis.concepts:
        return scene.analysis.concepts[0]
    return None


def _build_pair_metrics(a: SceneResponse, b: SceneResponse) -> SceneTransitionItem:
    """Compute exact musical deltas and a sensible fallback transition recommendation for A -> B."""
    ca = _scene_primary_concept(a)
    cb = _scene_primary_concept(b)
    mpa = ca.musical_params if ca else None
    mpb = cb.musical_params if cb else None

    bpm_from = mpa.tempo_bpm if mpa else None
    bpm_to = mpb.tempo_bpm if mpb else None
    bpm_delta = (bpm_to - bpm_from) if (bpm_from is not None and bpm_to is not None) else None

    energy_from = mpa.intensity_score if mpa else None
    energy_to = mpb.intensity_score if mpb else None
    energy_delta = (energy_to - energy_from) if (energy_from is not None and energy_to is not None) else None

    key_from = mpa.key_signature if mpa else None
    key_to = mpb.key_signature if mpb else None
    key_rel = _describe_key_relationship(key_from, key_to)

    emo_a = (a.analysis.emotions.primary if a.analysis else None) or a.desired_mood_hint or "Unscored"
    emo_b = (b.analysis.emotions.primary if b.analysis else None) or b.desired_mood_hint or "Unscored"
    emotion_shift = f"{emo_a} → {emo_b}"

    inst_a = {i.lower(): i for i in (ca.instruments if ca else [])}
    inst_b = {i.lower(): i for i in (cb.instruments if cb else [])}
    shared_instruments = [inst_a[k] for k in inst_a if k in inst_b][:4]

    note_lower = (a.transition_note or "").lower()
    if any(w in note_lower for w in ("silence", "pause", "stop", "breath")):
        t_type = "silence_break"
        dur = 2
        desc = (
            f"Let '{a.title}' resolve to a brief pause before introducing '{b.title}' ({emotion_shift}) "
            "for maximum dramatic contrast."
        )
        steps = [
            f"Fade out '{a.title}' tail naturally over 1–2s into a brief quiet gap.",
            f"Begin '{b.title}' cleanly on its opening motif.",
        ]
    elif any(w in note_lower for w in ("fade out", "fade-out", "fade in", "fade-in")):
        t_type = "smooth_fade"
        dur = 3
        desc = (
            f"Use a gentle fade-out from '{a.title}' into a soft fade-in for '{b.title}' "
            f"to give listeners space across the mood shift ({emotion_shift})."
        )
        steps = [
            f"Apply a 2–3s fade-out at the end of '{a.title}'.",
            f"Bring '{b.title}' in smoothly over 1.5–2.5s.",
        ]
    elif energy_delta is not None and abs(energy_delta) >= 4:
        direction = "ramp up" if energy_delta > 0 else "ease down"
        t_type = "energy_shift"
        dur = 4
        desc = (
            f"Gradually {direction} energy from {energy_from}/10 to {energy_to}/10 between "
            f"'{a.title}' and '{b.title}' ({emotion_shift})."
        )
        steps = [
            f"Automate volume and layering to {direction} dynamics over the final 3–4s of '{a.title}'.",
            f"Introduce or thin out percussion at the entry of '{b.title}'.",
        ]
    elif bpm_delta is not None and abs(bpm_delta) >= 20:
        direction = "accelerate" if bpm_delta > 0 else "decelerate"
        t_type = "tempo_ramp"
        dur = 4
        desc = (
            f"Bridge the tempo shift ({bpm_from} BPM → {bpm_to} BPM) with a gentle {direction} cue "
            f"or sustained pad before '{b.title}' locks into its groove."
        )
        steps = [
            f"Drop hard beats on the final bar of '{a.title}' and hold a sustained harmonic bed.",
            f"Re-enter rhythmic pulse at {bpm_to} BPM for '{b.title}'.",
        ]
    elif key_rel in {"Same key", "Relative major/minor", "Adjacent fifth (smooth)"}:
        t_type = "crossfade"
        dur = 3
        desc = (
            f"Smoothly crossfade '{a.title}' into '{b.title}' — compatible harmony ({key_rel}) "
            f"supports a seamless overlap ({emotion_shift})."
        )
        steps = [
            f"Overlap the final 3s of '{a.title}' with the first 3s of '{b.title}'.",
            "Use an equal-power crossfade curve so perceived loudness stays even.",
        ]
    elif key_from and key_to and key_rel == "Contrasting key shift":
        t_type = "harmonic_bridge"
        dur = 3
        desc = (
            f"Soften the key change ({key_from} → {key_to}) with a neutral pad or reverb tail "
            f"before bringing in '{b.title}'."
        )
        steps = [
            f"Filter out bright melodic leads near the end of '{a.title}'.",
            f"Let a reverb tail or neutral drone bridge into '{b.title}' ({key_to}).",
        ]
    else:
        t_type = "smooth_fade"
        dur = 3
        desc = (
            f"Transition smoothly from '{a.title}' to '{b.title}' ({emotion_shift}) "
            "using a gentle fade-out and fade-in."
        )
        steps = [
            f"Fade '{a.title}' out cleanly over the final 2–3s.",
            f"Fade '{b.title}' in smoothly to establish the new mood.",
        ]

    if shared_instruments:
        steps.append(f"Carry {', '.join(shared_instruments)} forward as an anchor timbre.")

    return SceneTransitionItem(
        from_scene_id=a.id,
        to_scene_id=b.id,
        from_order_index=a.order_index,
        to_order_index=b.order_index,
        from_title=a.title,
        to_title=b.title,
        transition_type=t_type,  # type: ignore[arg-type]
        transition_label=_TRANSITION_LABELS[t_type],
        recommended_duration_sec=dur,
        bpm_from=bpm_from,
        bpm_to=bpm_to,
        bpm_delta=bpm_delta,
        energy_from=energy_from,
        energy_to=energy_to,
        energy_delta=energy_delta,
        key_from=key_from,
        key_to=key_to,
        key_relationship=key_rel,
        emotion_shift=emotion_shift,
        shared_instruments=shared_instruments,
        description=desc,
        mixing_steps=steps,
    )


def build_fallback_continuity_plan(
    project_id: str,
    project_title: str,
    scenes: List[SceneResponse],
) -> ContinuityPlanResponse:
    """Build a deterministic local continuity plan when Groq is unavailable or unconfigured."""
    ordered = sorted(scenes, key=lambda s: (s.order_index, s.created_at))
    transitions = [
        _build_pair_metrics(ordered[i], ordered[i + 1]) for i in range(len(ordered) - 1)
    ]
    if not transitions:
        summary = "Add at least two scenes to generate scene-to-scene transition guidance."
    else:
        first_emo = (ordered[0].analysis.emotions.primary if ordered[0].analysis else None) or ordered[0].desired_mood_hint or "opening mood"
        last_emo = (ordered[-1].analysis.emotions.primary if ordered[-1].analysis else None) or ordered[-1].desired_mood_hint or "closing mood"
        summary = (
            f"'{project_title}' progresses across {len(ordered)} scenes from {first_emo} to {last_emo} "
            f"using {len(transitions)} planned musical transition(s)."
        )
    return ContinuityPlanResponse(
        project_id=project_id,
        source="fallback",
        model_used=None,
        overall_arc_summary=summary,
        transitions=transitions,
        generated_at=datetime.now(timezone.utc),
    )


async def generate_project_continuity_plan(
    user_id: str,
    project_id: str,
) -> ContinuityPlanResponse:
    """Generate and persist a scene-to-scene continuity plan (Groq when available, local fallback otherwise)."""
    db = db_manager.require_db()
    pid = parse_object_id(project_id, "project_id")
    uid = parse_object_id(user_id, "user_id")
    proj = await db.projects.find_one({"_id": pid, "user_id": uid})
    if not proj:
        raise NotFoundError("Project not found.")

    scene_docs = (
        await db.scenes.find({"project_id": pid, "user_id": uid})
        .sort([("order_index", 1), ("created_at", 1)])
        .to_list(length=200)
    )
    scenes = await _hydrate_scenes(db, user_id, scene_docs)
    plan = build_fallback_continuity_plan(
        project_id=project_id,
        project_title=proj.get("title", "Project"),
        scenes=scenes,
    )

    if plan.transitions and groq_client.is_configured:
        pair_lines = []
        for idx, tr in enumerate(plan.transitions, start=1):
            a = scenes[idx - 1]
            b = scenes[idx]
            ca = _scene_primary_concept(a)
            cb = _scene_primary_concept(b)
            pair_lines.append(
                f"Pair {idx}: Scene {a.order_index} '{a.title}' (id={a.id}) -> Scene {b.order_index} '{b.title}' (id={b.id})\n"
                f"  From: emotion={tr.emotion_shift.split(' → ')[0]}, bpm={tr.bpm_from}, key={tr.key_from}, "
                f"energy={tr.energy_from}, instruments={ca.instruments if ca else []}, note='{a.transition_note or ''}'\n"
                f"  To: emotion={tr.emotion_shift.split(' → ')[-1]}, bpm={tr.bpm_to}, key={tr.key_to}, "
                f"energy={tr.energy_to}, instruments={cb.instruments if cb else []}, genres={cb.genres if cb else []}\n"
                f"  Key relationship: {tr.key_relationship or 'unknown'}, shared instruments: {tr.shared_instruments}"
            )
        try:
            raw_text, model_used = await groq_client.complete_json(
                system_prompt=CONTINUITY_SYSTEM_PROMPT,
                user_prompt=build_continuity_user_prompt(
                    project_title=proj.get("title", "Project"),
                    overall_mood=proj.get("overall_mood", ""),
                    pairs_summary="\n".join(pair_lines),
                ),
                temperature=0.5,
                max_tokens=1600,
                use_fast_model=True,
            )
            parsed = parse_json_object(raw_text)
            ai_items = {
                (str(item.get("from_scene_id")), str(item.get("to_scene_id"))): item
                for item in (parsed.get("transitions") or [])
                if isinstance(item, dict)
            }
            enriched: List[SceneTransitionItem] = []
            for base in plan.transitions:
                ai_item = ai_items.get((base.from_scene_id, base.to_scene_id))
                if not ai_item:
                    enriched.append(base)
                    continue
                raw_type = str(ai_item.get("transition_type") or base.transition_type).strip().lower()
                t_type = raw_type if raw_type in _TRANSITION_LABELS else base.transition_type
                try:
                    dur = max(1, min(8, int(round(float(ai_item.get("recommended_duration_sec", base.recommended_duration_sec))))))
                except (TypeError, ValueError):
                    dur = base.recommended_duration_sec
                steps = [str(x).strip()[:200] for x in (ai_item.get("mixing_steps") or []) if str(x).strip()][:4]
                enriched.append(
                    base.model_copy(
                        update={
                            "transition_type": t_type,
                            "transition_label": str(ai_item.get("transition_label") or _TRANSITION_LABELS[t_type]).strip()[:60],
                            "recommended_duration_sec": dur,
                            "description": str(ai_item.get("description") or base.description).strip()[:400],
                            "mixing_steps": steps or base.mixing_steps,
                        }
                    )
                )
            plan = plan.model_copy(
                update={
                    "source": "groq",
                    "model_used": model_used,
                    "overall_arc_summary": str(parsed.get("overall_arc_summary") or plan.overall_arc_summary).strip()[:400],
                    "transitions": enriched,
                }
            )
        except Exception as exc:
            logger.warning("Groq continuity plan failed (%s); using local fallback.", exc.__class__.__name__)

    await db.projects.update_one(
        {"_id": pid, "user_id": uid},
        {"$set": {"continuity_plan": plan.model_dump(mode="python"), "updated_at": datetime.now(timezone.utc)}},
    )
    return plan
