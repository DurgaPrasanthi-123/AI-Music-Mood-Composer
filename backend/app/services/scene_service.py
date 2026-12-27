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
from app.core.languages import normalize_language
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

_LOCALIZED_TRANSITION_LABELS: Dict[str, Dict[str, str]] = {
    "en": _TRANSITION_LABELS,
    "te": {
        "crossfade": "క్రాస్‌ఫేడ్",
        "smooth_fade": "మృదువైన ఫేడ్-అవుట్ & ఫేడ్-ఇన్",
        "tempo_ramp": "క్రమేణా టెంపో మార్పు",
        "energy_shift": "క్రమేణా భావోద్వేగ/శక్తి మార్పు",
        "harmonic_bridge": "హార్మోనిక్ కీ బ్రిడ్జ్",
        "silence_break": "చిన్న నిశ్శబ్దం / నాటకీయ విరామం",
    },
    "hi": {
        "crossfade": "क्रॉसफ़ेड",
        "smooth_fade": "स्मूद फ़ेड-आउट और फ़ेड-इन",
        "tempo_ramp": "क्रमिक टेम्पो परिवर्तन",
        "energy_shift": "क्रमिक भावना/ऊर्जा परिवर्तन",
        "harmonic_bridge": "हार्मोनिक की ब्रिज",
        "silence_break": "संक्षिप्त मौन / नाटकीय विराम",
    },
    "ta": {
        "crossfade": "கிராஸ்ஃபேட்",
        "smooth_fade": "மென்மையான ஃபேட்-அவுட் & ஃபேட்-இன்",
        "tempo_ramp": "படிப்படியான டெம்போ மாற்றம்",
        "energy_shift": "படிப்படியான உணர்வு/ஆற்றல் மாற்றம்",
        "harmonic_bridge": "ஹார்மோனிக் கீ பாலம்",
        "silence_break": "குறுகிய அமைதி / நாடக இடைவெளி",
    },
    "es": {
        "crossfade": "Fundido cruzado",
        "smooth_fade": "Fundido de salida y entrada suave",
        "tempo_ramp": "Transición gradual de tempo",
        "energy_shift": "Transición gradual de emoción/energía",
        "harmonic_bridge": "Puente armónico de tonalidad",
        "silence_break": "Silencio breve / pausa dramática",
    },
    "fr": {
        "crossfade": "Fondu enchaîné",
        "smooth_fade": "Fondu sortant et entrant doux",
        "tempo_ramp": "Transition progressive de tempo",
        "energy_shift": "Transition progressive d'émotion/énergie",
        "harmonic_bridge": "Pont harmonique de tonalité",
        "silence_break": "Bref silence / pause dramatique",
    },
}

_FALLBACK_ARC_TEMPLATES: Dict[str, tuple[str, str]] = {
    "en": (
        "Add at least two scenes to generate scene-to-scene transition guidance.",
        "'{title}' progresses across {count} scenes from {first_emo} to {last_emo} using {t_count} planned musical transition(s).",
    ),
    "te": (
        "సన్నివేశం నుండి సన్నివేశానికి మార్పు మార్గదర్శకత్వం కోసం కనీసం రెండు సన్నివేశాలను జోడించండి.",
        "'{title}' {count} సన్నివేశాల ద్వారా {first_emo} నుండి {last_emo} వరకు {t_count} ప్రణాళికాబద్ధమైన సంగీత మార్పులతో సాగుతుంది.",
    ),
    "hi": (
        "दृश्य-दर-दृश्य संक्रमण मार्गदर्शन बनाने के लिए कम से कम दो दृश्य जोड़ें।",
        "'{title}' {count} दृश्यों में {first_emo} से {last_emo} तक {t_count} नियोजित संगीत संक्रमण(ओं) के साथ आगे बढ़ता है।",
    ),
    "ta": (
        "காட்சியிலிருந்து காட்சிக்கு மாற்ற வழிகாட்டுதலை உருவாக்க குறைந்தது இரண்டு காட்சிகளைச் சேர்க்கவும்.",
        "'{title}' {count} காட்சிகள் வழியாக {first_emo} இலிருந்து {last_emo} வரை {t_count} திட்டமிட்ட இசை மாற்றங்களுடன் செல்கிறது.",
    ),
    "es": (
        "Añade al menos dos escenas para generar una guía de transición entre escenas.",
        "'{title}' avanza a través de {count} escenas desde {first_emo} hasta {last_emo} con {t_count} transición(es) musical(es) planificada(s).",
    ),
    "fr": (
        "Ajoutez au moins deux scènes pour générer un guide de transition entre scènes.",
        "'{title}' progresse sur {count} scènes de {first_emo} à {last_emo} avec {t_count} transition(s) musicale(s) planifiée(s).",
    ),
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
        "language": normalize_language(payload.language),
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
    if "language" in updates:
        updates["language"] = normalize_language(updates["language"])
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

    lang = normalize_language(payload.language or proj.get("language"))
    prefs = payload.preferences.model_copy(
        update={"duration_sec": min(120, max(5, current.get("target_duration_sec", 30)))}
    )
    analyze_req = AnalyzeRequest(
        description=current["description"],
        scene_title=current["title"],
        desired_mood_hint=current.get("desired_mood_hint") or proj.get("overall_mood") or None,
        language=lang,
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


def _build_pair_metrics(a: SceneResponse, b: SceneResponse, language: str = "en") -> SceneTransitionItem:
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

    lang = normalize_language(language)
    labels = _LOCALIZED_TRANSITION_LABELS.get(lang, _TRANSITION_LABELS)

    unscored_map: Dict[str, str] = {
        "en": "Unscored",
        "te": "స్కోర్ చేయనిది",
        "hi": "बिना स्कोर",
        "ta": "இசைக்கப்படாதது",
        "es": "Sin música",
        "fr": "Sans musique",
    }
    key_rel_map: Dict[str, Dict[str, str]] = {
        "en": {
            "Same key": "Same key",
            "Relative major/minor": "Relative major/minor",
            "Adjacent fifth (smooth)": "Adjacent fifth (smooth)",
            "Parallel major/minor": "Parallel major/minor",
            "Contrasting key shift": "Contrasting key shift",
            "Key change": "Key change",
        },
        "te": {
            "Same key": "అదే కీ",
            "Relative major/minor": "సంబంధిత మేజర్/మైనర్",
            "Adjacent fifth (smooth)": "సమీప ఐదవ స్వరం (మృదువైనది)",
            "Parallel major/minor": "సమాంతర మేజర్/మైనర్",
            "Contrasting key shift": "విభిన్న కీ మార్పు",
            "Key change": "కీ మార్పు",
        },
        "hi": {
            "Same key": "वही की",
            "Relative major/minor": "रिलेटिव मेजर/माइनर",
            "Adjacent fifth (smooth)": "सन्निकट पंचम (सहज)",
            "Parallel major/minor": "समानांतर मेजर/माइनर",
            "Contrasting key shift": "विपरीत की परिवर्तन",
            "Key change": "की परिवर्तन",
        },
        "ta": {
            "Same key": "அதே கீ",
            "Relative major/minor": "தொடர்புடைய மேஜர்/மைனர்",
            "Adjacent fifth (smooth)": "அருகிலுள்ள ஐந்தாவது (மென்மையானது)",
            "Parallel major/minor": "இணை மேஜர்/மைனர்",
            "Contrasting key shift": "மாறுபட்ட கீ மாற்றம்",
            "Key change": "கீ மாற்றம்",
        },
        "es": {
            "Same key": "Misma tonalidad",
            "Relative major/minor": "Relativa mayor/menor",
            "Adjacent fifth (smooth)": "Quinta adyacente (suave)",
            "Parallel major/minor": "Paralela mayor/menor",
            "Contrasting key shift": "Cambio de tonalidad contrastante",
            "Key change": "Cambio de tonalidad",
        },
        "fr": {
            "Same key": "Même tonalité",
            "Relative major/minor": "Relative majeure/mineure",
            "Adjacent fifth (smooth)": "Quinte voisine (douce)",
            "Parallel major/minor": "Parallèle majeure/mineure",
            "Contrasting key shift": "Changement de tonalité contrasté",
            "Key change": "Changement de tonalité",
        },
    }
    unscored_label = unscored_map.get(lang, "Unscored")
    key_rel_display = key_rel_map.get(lang, key_rel_map["en"]).get(key_rel, key_rel) if key_rel else None

    emo_a = (a.analysis.emotions.primary if a.analysis else None) or a.desired_mood_hint or unscored_label
    emo_b = (b.analysis.emotions.primary if b.analysis else None) or b.desired_mood_hint or unscored_label
    emotion_shift = f"{emo_a} → {emo_b}"

    inst_a = {i.lower(): i for i in (ca.instruments if ca else [])}
    inst_b = {i.lower(): i for i in (cb.instruments if cb else [])}
    shared_instruments = [inst_a[k] for k in inst_a if k in inst_b][:4]

    note_lower = (a.transition_note or "").lower()
    if any(w in note_lower for w in ("silence", "pause", "stop", "breath")):
        t_type = "silence_break"
        dur = 2
        if lang == "te":
            desc = (
                f"అత్యధిక నాటకీయ వ్యత్యాసం కోసం '{b.title}' ({emotion_shift}) ప్రారంభించే ముందు "
                f"'{a.title}'ను చిన్న విరామానికి తీసుకురండి."
            )
            steps = [
                f"'{a.title}' చివరి భాగాన్ని 1–2 సెకన్లలో సహజంగా తగ్గించి చిన్న నిశ్శబ్దం ఇవ్వండి.",
                f"'{b.title}'ను దాని ప్రారంభ మోటిఫ్‌తో స్పష్టంగా మొదలుపెట్టండి.",
            ]
        elif lang == "hi":
            desc = (
                f"अधिकतम नाटकीय प्रभाव के लिए '{b.title}' ({emotion_shift}) शुरू करने से पहले "
                f"'{a.title}' को एक संक्षिप्त विराम तक जाने दें।"
            )
            steps = [
                f"'{a.title}' के अंतिम हिस्से को 1–2 सेकंड में स्वाभाविक रूप से धीमा कर संक्षिप्त मौन दें।",
                f"'{b.title}' को उसके शुरुआती मोटिफ के साथ साफ़ तरीके से शुरू करें।",
            ]
        elif lang == "ta":
            desc = (
                f"அதிகபட்ச நாடக வேறுபாட்டிற்காக '{b.title}' ({emotion_shift}) தொடங்கும் முன் "
                f"'{a.title}'ஐ ஒரு குறுகிய இடைவெளிக்கு கொண்டு வாருங்கள்."
            )
            steps = [
                f"'{a.title}'ன் இறுதிப் பகுதியை 1–2 விநாடிகளில் இயல்பாகக் குறைத்து குறுகிய அமைதி கொடுங்கள்.",
                f"'{b.title}'ஐ அதன் தொடக்க மோட்டிஃபுடன் தெளிவாக ஆரம்பிக்கவும்.",
            ]
        elif lang == "es":
            desc = (
                f"Deja que '{a.title}' se resuelva en una breve pausa antes de introducir "
                f"'{b.title}' ({emotion_shift}) para lograr el máximo contraste dramático."
            )
            steps = [
                f"Atenúa el final de '{a.title}' de forma natural durante 1–2s hacia un breve silencio.",
                f"Inicia '{b.title}' con claridad desde su motivo de apertura.",
            ]
        elif lang == "fr":
            desc = (
                f"Laissez '{a.title}' se conclure sur une brève pause avant d'introduire "
                f"'{b.title}' ({emotion_shift}) pour un contraste dramatique maximal."
            )
            steps = [
                f"Faites décroître naturellement la fin de '{a.title}' sur 1–2s vers un bref silence.",
                f"Lancez '{b.title}' nettement sur son motif d'ouverture.",
            ]
        else:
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
        if lang == "te":
            desc = (
                f"భావోద్వేగ మార్పు ({emotion_shift}) మధ్య శ్రోతలకు విరామం ఇవ్వడానికి "
                f"'{a.title}' నుండి '{b.title}'కు మృదువైన ఫేడ్-అవుట్ మరియు ఫేడ్-ఇన్ ఉపయోగించండి."
            )
            steps = [
                f"'{a.title}' చివరిలో 2–3 సెకన్ల ఫేడ్-అవుట్ వర్తింపజేయండి.",
                f"'{b.title}'ను 1.5–2.5 సెకన్లలో మృదువుగా ప్రవేశపెట్టండి.",
            ]
        elif lang == "hi":
            desc = (
                f"मनोदशा परिवर्तन ({emotion_shift}) के बीच श्रोताओं को स्थान देने के लिए "
                f"'{a.title}' से '{b.title}' में हल्का फ़ेड-आउट और फ़ेड-इन उपयोग करें।"
            )
            steps = [
                f"'{a.title}' के अंत में 2–3 सेकंड का फ़ेड-आउट लागू करें।",
                f"'{b.title}' को 1.5–2.5 सेकंड में धीरे-धीरे प्रवेश कराएँ।",
            ]
        elif lang == "ta":
            desc = (
                f"உணர்வு மாற்றத்திற்கு ({emotion_shift}) இடமளிக்க '{a.title}' இலிருந்து "
                f"'{b.title}'க்கு மென்மையான ஃபேட்-அவுட் மற்றும் ஃபேட்-இன் பயன்படுத்தவும்."
            )
            steps = [
                f"'{a.title}'ன் இறுதியில் 2–3 விநாடி ஃபேட்-அவுட் செய்யவும்.",
                f"'{b.title}'ஐ 1.5–2.5 விநாடிகளில் மென்மையாகக் கொண்டு வரவும்.",
            ]
        elif lang == "es":
            desc = (
                f"Usa un fundido de salida suave desde '{a.title}' hacia un fundido de entrada en '{b.title}' "
                f"para dar respiro al cambio de ánimo ({emotion_shift})."
            )
            steps = [
                f"Aplica un fundido de salida de 2–3s al final de '{a.title}'.",
                f"Introduce '{b.title}' suavemente durante 1.5–2.5s.",
            ]
        elif lang == "fr":
            desc = (
                f"Utilisez un fondu sortant doux de '{a.title}' vers un fondu entrant pour '{b.title}' "
                f"afin de laisser respirer le changement d'atmosphère ({emotion_shift})."
            )
            steps = [
                f"Appliquez un fondu sortant de 2–3s à la fin de '{a.title}'.",
                f"Faites entrer '{b.title}' en douceur sur 1.5–2.5s.",
            ]
        else:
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
        if lang == "te":
            dir_te = "పెంచండి" if energy_delta > 0 else "తగ్గించండి"
            desc = (
                f"'{a.title}' మరియు '{b.title}' మధ్య శక్తిని {energy_from}/10 నుండి {energy_to}/10 వరకు "
                f"క్రమేణా {dir_te} ({emotion_shift})."
            )
            steps = [
                f"'{a.title}' చివరి 3–4 సెకన్లలో వాల్యూమ్ మరియు లేయరింగ్‌ను క్రమేణా {dir_te}.",
                f"'{b.title}' ప్రారంభంలో పెర్కషన్‌ను ప్రవేశపెట్టండి లేదా తగ్గించండి.",
            ]
        elif lang == "hi":
            dir_hi = "बढ़ाएँ" if energy_delta > 0 else "कम करें"
            desc = (
                f"'{a.title}' और '{b.title}' के बीच ऊर्जा को {energy_from}/10 से {energy_to}/10 तक "
                f"धीरे-धीरे {dir_hi} ({emotion_shift})।"
            )
            steps = [
                f"'{a.title}' के अंतिम 3–4 सेकंड में वॉल्यूम और लेयरिंग को धीरे-धीरे {dir_hi}।",
                f"'{b.title}' की शुरुआत में परकशन को जोड़ें या हल्का करें।",
            ]
        elif lang == "ta":
            dir_ta = "உயர்த்துங்கள்" if energy_delta > 0 else "குறையுங்கள்"
            desc = (
                f"'{a.title}' மற்றும் '{b.title}' இடையே ஆற்றலை {energy_from}/10 இலிருந்து {energy_to}/10 வரை "
                f"படிப்படியாக {dir_ta} ({emotion_shift})."
            )
            steps = [
                f"'{a.title}'ன் இறுதி 3–4 விநாடிகளில் ஒலியளவு மற்றும் அடுக்குகளை படிப்படியாக {dir_ta}.",
                f"'{b.title}' தொடக்கத்தில் தாள வாத்தியங்களைச் சேர்க்கவும் அல்லது குறைக்கவும்.",
            ]
        elif lang == "es":
            dir_es = "aumenta" if energy_delta > 0 else "reduce"
            desc = (
                f"De forma gradual {dir_es} la energía de {energy_from}/10 a {energy_to}/10 entre "
                f"'{a.title}' y '{b.title}' ({emotion_shift})."
            )
            steps = [
                f"Automatiza el volumen y las capas para ajustar la dinámica durante los últimos 3–4s de '{a.title}'.",
                f"Introduce o aligera la percusión al entrar '{b.title}'.",
            ]
        elif lang == "fr":
            dir_fr = "faites monter" if energy_delta > 0 else "faites descendre"
            desc = (
                f"Progressivement, {dir_fr} l'énergie de {energy_from}/10 à {energy_to}/10 entre "
                f"'{a.title}' et '{b.title}' ({emotion_shift})."
            )
            steps = [
                f"Automatisez le volume et les couches pour moduler la dynamique sur les 3–4 dernières secondes de '{a.title}'.",
                f"Introduisez ou allégez les percussions à l'entrée de '{b.title}'.",
            ]
        else:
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
        if lang == "te":
            dir_te = "వేగాన్ని పెంచుతూ" if bpm_delta > 0 else "వేగాన్ని తగ్గిస్తూ"
            desc = (
                f"'{b.title}' తన లయలోకి రావడానికి ముందు టెంపో మార్పును ({bpm_from} BPM → {bpm_to} BPM) "
                f"{dir_te} మృదువైన ప్యాడ్‌తో అనుసంధానించండి."
            )
            steps = [
                f"'{a.title}' చివరి బార్‌లో కఠిన బీట్‌లను తగ్గించి స్థిరమైన హార్మోనిక్ ప్యాడ్ ఉంచండి.",
                f"'{b.title}' కోసం {bpm_to} BPM వద్ద లయను మళ్లీ ప్రారంభించండి.",
            ]
        elif lang == "hi":
            dir_hi = "तेज़" if bpm_delta > 0 else "धीमा"
            desc = (
                f"'{b.title}' के अपनी लय में आने से पहले टेम्पो परिवर्तन ({bpm_from} BPM → {bpm_to} BPM) को "
                f"धीरे-धीरे {dir_hi} करते हुए सस्टेन्ड पैड से जोड़ें।"
            )
            steps = [
                f"'{a.title}' के अंतिम बार में तेज़ बीट हटाकर स्थिर हार्मोनिक पैड रखें।",
                f"'{b.title}' के लिए {bpm_to} BPM पर ताल फिर से शुरू करें।",
            ]
        elif lang == "ta":
            dir_ta = "வேகப்படுத்தி" if bpm_delta > 0 else "மெதுவாக்கி"
            desc = (
                f"'{b.title}' தன் தாளத்தில் நுழைவதற்கு முன் டெம்போ மாற்றத்தை ({bpm_from} BPM → {bpm_to} BPM) "
                f"மென்மையாக {dir_ta} ஒரு நீடித்த பேடுடன் இணையுங்கள்."
            )
            steps = [
                f"'{a.title}'ன் இறுதி பாரில் கடுமையான பீட்களை நிறுத்தி நிலையான ஹார்மோனிக் பேட் வைத்திருக்கவும்.",
                f"'{b.title}'க்காக {bpm_to} BPM இல் தாளத்தை மீண்டும் தொடங்கவும்.",
            ]
        elif lang == "es":
            dir_es = "acelerar" if bpm_delta > 0 else "desacelerar"
            desc = (
                f"Suaviza el cambio de tempo ({bpm_from} BPM → {bpm_to} BPM) con un matiz para {dir_es} "
                f"o un pad sostenido antes de que '{b.title}' entre en su ritmo."
            )
            steps = [
                f"Retira los golpes fuertes en el último compás de '{a.title}' y mantén una base armónica.",
                f"Retoma el pulso rítmico a {bpm_to} BPM para '{b.title}'.",
            ]
        elif lang == "fr":
            dir_fr = "accélérer" if bpm_delta > 0 else "ralentir"
            desc = (
                f"Assurez la transition de tempo ({bpm_from} BPM → {bpm_to} BPM) avec un indice pour {dir_fr} "
                f"ou une nappe tenue avant que '{b.title}' ne s'installe."
            )
            steps = [
                f"Retirez les percussions marquées sur la dernière mesure de '{a.title}' et tenez un lit harmonique.",
                f"Relancez la pulsation rythmique à {bpm_to} BPM pour '{b.title}'.",
            ]
        else:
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
        if lang == "te":
            desc = (
                f"'{a.title}'ను '{b.title}'లోకి మృదువుగా క్రాస్‌ఫేడ్ చేయండి — అనుకూల హార్మొనీ ({key_rel_display}) "
                f"అతుకులు లేని మార్పును ({emotion_shift}) ఇస్తుంది."
            )
            steps = [
                f"'{a.title}' చివరి 3 సెకన్లను '{b.title}' మొదటి 3 సెకన్లతో ఓవర్‌ల్యాప్ చేయండి.",
                "శబ్ద స్థాయి సమానంగా ఉండేలా ఈక్వల్-పవర్ క్రాస్‌ఫేడ్ కర్వ్ ఉపయోగించండి.",
            ]
        elif lang == "hi":
            desc = (
                f"'{a.title}' को '{b.title}' में स्मूद क्रॉसफ़ेड करें — अनुकूल हार्मनी ({key_rel_display}) "
                f"सहज ओवरलैप ({emotion_shift}) में मदद करती है।"
            )
            steps = [
                f"'{a.title}' के अंतिम 3 सेकंड को '{b.title}' के पहले 3 सेकंड के साथ ओवरलैप करें।",
                "ध्वनि स्तर संतुलित रखने के लिए इक्वल-पावर क्रॉसफ़ेड कर्व उपयोग करें।",
            ]
        elif lang == "ta":
            desc = (
                f"'{a.title}'ஐ '{b.title}'க்குள் மென்மையாக கிராஸ்ஃபேட் செய்யவும் — இணக்கமான ஹார்மனி ({key_rel_display}) "
                f"இயல்பான மாற்றத்தை ({emotion_shift}) வழங்குகிறது."
            )
            steps = [
                f"'{a.title}'ன் இறுதி 3 விநாடிகளை '{b.title}'ன் முதல் 3 விநாடிகளுடன் இணைக்கவும்.",
                "ஒலி அளவு சமமாக இருக்க ஈக்வல்-பவர் கிராஸ்ஃபேட் வளைவைப் பயன்படுத்தவும்.",
            ]
        elif lang == "es":
            desc = (
                f"Realiza un fundido cruzado suave de '{a.title}' a '{b.title}' — la armonía compatible ({key_rel_display}) "
                f"permite una superposición fluida ({emotion_shift})."
            )
            steps = [
                f"Superpón los últimos 3s de '{a.title}' con los primeros 3s de '{b.title}'.",
                "Usa una curva de fundido cruzado de igual potencia para mantener el volumen parejo.",
            ]
        elif lang == "fr":
            desc = (
                f"Effectuez un fondu enchaîné fluide de '{a.title}' vers '{b.title}' — l'harmonie compatible ({key_rel_display}) "
                f"favorise un recouvrement naturel ({emotion_shift})."
            )
            steps = [
                f"Superposez les 3 dernières secondes de '{a.title}' avec les 3 premières de '{b.title}'.",
                "Utilisez une courbe de fondu à puissance égale pour conserver un niveau perçu constant.",
            ]
        else:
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
        if lang == "te":
            desc = (
                f"'{b.title}' ప్రారంభించే ముందు తటస్థ ప్యాడ్ లేదా రివర్బ్ టెయిల్‌తో "
                f"కీ మార్పును ({key_from} → {key_to}) మృదువుగా చేయండి."
            )
            steps = [
                f"'{a.title}' చివరలో ప్రకాశవంతమైన మెలోడీ లీడ్స్‌ను ఫిల్టర్ చేయండి.",
                f"రివర్బ్ టెయిల్ లేదా న్యూట్రల్ డ్రోన్‌తో '{b.title}' ({key_to})లోకి మార్చండి.",
            ]
        elif lang == "hi":
            desc = (
                f"'{b.title}' लाने से पहले न्यूट्रल पैड या रीवर्ब टेल के साथ "
                f"की परिवर्तन ({key_from} → {key_to}) को मुलायम बनाएँ।"
            )
            steps = [
                f"'{a.title}' के अंत में चमकदार मेलॉडी लीड्स को फ़िल्टर करें।",
                f"रीवर्ब टेल या न्यूट्रल ड्रोन से '{b.title}' ({key_to}) में प्रवेश कराएँ।",
            ]
        elif lang == "ta":
            desc = (
                f"'{b.title}'ஐ கொண்டு வரும் முன் நியூட்ரல் பேட் அல்லது ரிவெர்ப் டெயில் கொண்டு "
                f"கீ மாற்றத்தை ({key_from} → {key_to}) மென்மையாக்குங்கள்."
            )
            steps = [
                f"'{a.title}'ன் இறுதியில் பிரகாசமான மெலோடி லீடுகளை வடிகட்டவும்.",
                f"ரிவெர்ப் டெயில் அல்லது நியூட்ரல் ட்ரோன் மூலம் '{b.title}' ({key_to})க்குள் நுழையவும்.",
            ]
        elif lang == "es":
            desc = (
                f"Suaviza el cambio de tonalidad ({key_from} → {key_to}) con un pad neutro o cola de reverb "
                f"antes de introducir '{b.title}'."
            )
            steps = [
                f"Filtra las melodías brillantes cerca del final de '{a.title}'.",
                f"Deja que una cola de reverb o drone neutro enlace con '{b.title}' ({key_to}).",
            ]
        elif lang == "fr":
            desc = (
                f"Adoucissez le changement de tonalité ({key_from} → {key_to}) avec une nappe neutre ou une réverbération "
                f"avant d'introduire '{b.title}'."
            )
            steps = [
                f"Filtrez les mélodies brillantes vers la fin de '{a.title}'.",
                f"Laissez une queue de réverbération ou un bourdon neutre relier vers '{b.title}' ({key_to}).",
            ]
        else:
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
        if lang == "te":
            desc = (
                f"మృదువైన ఫేడ్-అవుట్ మరియు ఫేడ్-ఇన్ ఉపయోగించి '{a.title}' నుండి "
                f"'{b.title}'కు ({emotion_shift}) సున్నితంగా మారండి."
            )
            steps = [
                f"'{a.title}'ను చివరి 2–3 సెకన్లలో స్పష్టంగా ఫేడ్-అవుట్ చేయండి.",
                f"కొత్త మూడ్‌ను ఏర్పరచడానికి '{b.title}'ను మృదువుగా ఫేడ్-ఇన్ చేయండి.",
            ]
        elif lang == "hi":
            desc = (
                f"हल्के फ़ेड-आउट और फ़ेड-इन के साथ '{a.title}' से "
                f"'{b.title}' ({emotion_shift}) में सहजता से जाएँ।"
            )
            steps = [
                f"'{a.title}' को अंतिम 2–3 सेकंड में साफ़ तरीके से फ़ेड-आउट करें।",
                f"नए मूड को स्थापित करने के लिए '{b.title}' को धीरे-धीरे फ़ेड-इन करें।",
            ]
        elif lang == "ta":
            desc = (
                f"மென்மையான ஃபேட்-அவுட் மற்றும் ஃபேட்-இன் மூலம் '{a.title}' இலிருந்து "
                f"'{b.title}'க்கு ({emotion_shift}) சீராக மாறவும்."
            )
            steps = [
                f"'{a.title}'ஐ இறுதி 2–3 விநாடிகளில் தெளிவாக ஃபேட்-அவுட் செய்யவும்.",
                f"புதிய உணர்வை உருவாக்க '{b.title}'ஐ மென்மையாக ஃபேட்-இன் செய்யவும்.",
            ]
        elif lang == "es":
            desc = (
                f"Realiza una transición fluida de '{a.title}' a '{b.title}' ({emotion_shift}) "
                "mediante un fundido de salida y entrada suave."
            )
            steps = [
                f"Atenúa '{a.title}' limpiamente durante los últimos 2–3s.",
                f"Introduce '{b.title}' suavemente para establecer el nuevo ambiente.",
            ]
        elif lang == "fr":
            desc = (
                f"Passez en douceur de '{a.title}' à '{b.title}' ({emotion_shift}) "
                "avec un fondu sortant et entrant progressif."
            )
            steps = [
                f"Faites disparaître '{a.title}' proprement sur les 2–3 dernières secondes.",
                f"Faites entrer '{b.title}' en douceur pour installer la nouvelle ambiance.",
            ]
        else:
            desc = (
                f"Transition smoothly from '{a.title}' to '{b.title}' ({emotion_shift}) "
                "using a gentle fade-out and fade-in."
            )
            steps = [
                f"Fade '{a.title}' out cleanly over the final 2–3s.",
                f"Fade '{b.title}' in smoothly to establish the new mood.",
            ]

    if shared_instruments:
        joined = ", ".join(shared_instruments)
        if lang == "te":
            steps.append(f"{joined}ను అనుసంధాన వాయిద్యంగా ముందుకు తీసుకెళ్లండి.")
        elif lang == "hi":
            steps.append(f"{joined} को एंकर वाद्ययंत्र के रूप में आगे बढ़ाएँ।")
        elif lang == "ta":
            steps.append(f"{joined}ஐ இணைக்கும் இசைக்கருவியாகத் தொடர்ந்து பயன்படுத்துங்கள்.")
        elif lang == "es":
            steps.append(f"Mantén {joined} como timbre de anclaje.")
        elif lang == "fr":
            steps.append(f"Conservez {joined} comme timbre d'ancrage.")
        else:
            steps.append(f"Carry {joined} forward as an anchor timbre.")

    return SceneTransitionItem(
        from_scene_id=a.id,
        to_scene_id=b.id,
        from_order_index=a.order_index,
        to_order_index=b.order_index,
        from_title=a.title,
        to_title=b.title,
        transition_type=t_type,  # type: ignore[arg-type]
        transition_label=labels.get(t_type, _TRANSITION_LABELS[t_type]),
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
    language: str = "en",
) -> ContinuityPlanResponse:
    """Build a deterministic local continuity plan when Groq is unavailable or unconfigured."""
    lang = normalize_language(language)
    ordered = sorted(scenes, key=lambda s: (s.order_index, s.created_at))
    transitions = [
        _build_pair_metrics(ordered[i], ordered[i + 1], language=lang) for i in range(len(ordered) - 1)
    ]
    empty_tpl, summary_tpl = _FALLBACK_ARC_TEMPLATES.get(lang, _FALLBACK_ARC_TEMPLATES["en"])
    if not transitions:
        summary = empty_tpl
    else:
        first_emo = (ordered[0].analysis.emotions.primary if ordered[0].analysis else None) or ordered[0].desired_mood_hint or "opening mood"
        last_emo = (ordered[-1].analysis.emotions.primary if ordered[-1].analysis else None) or ordered[-1].desired_mood_hint or "closing mood"
        summary = summary_tpl.format(
            title=project_title,
            count=len(ordered),
            first_emo=first_emo,
            last_emo=last_emo,
            t_count=len(transitions),
        )
    return ContinuityPlanResponse(
        project_id=project_id,
        language=lang,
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
    lang = normalize_language(proj.get("language"))
    scenes = await _hydrate_scenes(db, user_id, scene_docs)
    plan = build_fallback_continuity_plan(
        project_id=project_id,
        project_title=proj.get("title", "Project"),
        scenes=scenes,
        language=lang,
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
                    language=lang,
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
