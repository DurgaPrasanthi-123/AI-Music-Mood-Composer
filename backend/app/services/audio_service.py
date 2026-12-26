"""Async AI audio generation job orchestration, persistence, and byte-range streaming."""

import io
import logging
import wave
from datetime import datetime, timezone

from bson import ObjectId

from app.core.config import get_settings
from app.core.database import db_manager, parse_object_id, serialize_doc
from app.core.exceptions import NotFoundError
from app.core.security import sanitize_filename
from app.models.audio_schemas import AudioGenerateRequest, GenerationJobResponse
from app.providers.provider_factory import get_audio_provider
from app.providers.storage_provider import storage_provider
from app.services.history_service import log_history_event
from app.services.metadata_service import build_track_metadata

logger = logging.getLogger(__name__)


def measure_audio_duration_sec(audio_bytes: bytes, mime_type: str, fallback_sec: int) -> int:
    """Measure exact duration from WAV headers when available; otherwise use provider-reported duration."""
    if mime_type == "audio/wav" and audio_bytes:
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                framerate = wf.getframerate()
                if framerate > 0:
                    return int(round(wf.getnframes() / framerate))
        except (wave.Error, EOFError):
            logger.warning("Could not parse WAV header duration; falling back to reported value.")
    return int(fallback_sec)


async def create_generation_job(user_id: str, payload: AudioGenerateRequest) -> GenerationJobResponse:
    """Create a queued audio generation job document and return immediately."""
    settings = get_settings()
    db = db_manager.require_db()
    uid = parse_object_id(user_id, "user_id")
    comp_oid = parse_object_id(payload.composition_id, "composition_id")

    comp = await db.compositions.find_one({"_id": comp_oid, "user_id": uid})
    if not comp:
        raise NotFoundError("Composition not found.")

    concept = next(
        (c for c in comp.get("concepts", []) if c.get("concept_id") == payload.concept_id),
        None,
    )
    if not concept:
        raise NotFoundError(f"Concept '{payload.concept_id}' not found in composition.")

    prompt_used = (payload.prompt_override or concept.get("audio_prompt") or "").strip()
    default_dur = (comp.get("input_preferences") or {}).get("duration_sec", settings.DEFAULT_AUDIO_DURATION_SEC)
    duration_sec = min(settings.MAX_AUDIO_DURATION_SEC, max(5, int(payload.duration_sec or default_dur)))
    provider = get_audio_provider()

    now = datetime.now(timezone.utc)
    job_doc = {
        "user_id": uid,
        "composition_id": comp_oid,
        "concept_id": payload.concept_id,
        "project_id": parse_object_id(payload.project_id, "project_id")
        if payload.project_id
        else comp.get("project_id"),
        "scene_id": parse_object_id(payload.scene_id, "scene_id")
        if payload.scene_id
        else comp.get("scene_id"),
        "title": (payload.title or concept.get("title") or "Untitled Track").strip()[:120],
        "provider": provider.name,
        "provider_job_id": None,
        "prompt_used": prompt_used,
        "duration_sec": duration_sec,
        "status": "queued",
        "progress_pct": 10,
        "error_message": None,
        "track_id": None,
        "created_at": now,
        "updated_at": now,
        "completed_at": None,
    }
    res = await db.generation_jobs.insert_one(job_doc)
    job_doc["_id"] = res.inserted_id
    return GenerationJobResponse(**serialize_doc(job_doc))


async def process_generation_job(job_id: str) -> None:
    """Background task executing audio synthesis/API call and saving track + GridFS file."""
    db = db_manager.require_db()
    jid = parse_object_id(job_id, "job_id")
    job = await db.generation_jobs.find_one({"_id": jid})
    if not job:
        return

    try:
        await db.generation_jobs.update_one(
            {"_id": jid},
            {"$set": {"status": "processing", "progress_pct": 35, "updated_at": datetime.now(timezone.utc)}},
        )

        comp = await db.compositions.find_one({"_id": job["composition_id"]})
        concept = next(
            (c for c in (comp or {}).get("concepts", []) if c.get("concept_id") == job["concept_id"]),
            {},
        )
        mp = concept.get("musical_params", {})
        provider = get_audio_provider()

        result = await provider.generate_audio(
            prompt=job["prompt_used"],
            duration_sec=job["duration_sec"],
            bpm=int(mp.get("tempo_bpm", 90)),
            key_signature=mp.get("key_signature", "A minor"),
            negative_prompt=concept.get("negative_prompt", ""),
            genres=concept.get("genres") or [],
            instruments=concept.get("instruments") or [],
            intensity_score=int(mp.get("intensity_score", 5)),
            rhythm=str(mp.get("rhythm", "")),
            seed_key=f"{job['composition_id']}:{job['concept_id']}",
        )

        await db.generation_jobs.update_one(
            {"_id": jid},
            {
                "$set": {
                    "progress_pct": 80,
                    "provider": result.provider_name,
                    "provider_job_id": result.provider_job_id,
                    "fallback_used": result.provider_name != job.get("provider"),
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )

        slug = sanitize_filename(job.get("title", "track"))
        filename = f"{slug}-{mp.get('tempo_bpm', 90)}bpm.{result.extension}"
        file_id, file_size = await storage_provider.save_audio(
            filename=filename,
            audio_bytes=result.audio_bytes,
            mime_type=result.mime_type,
            metadata={"user_id": str(job["user_id"]), "job_id": job_id},
        )

        actual_duration_sec = measure_audio_duration_sec(
            audio_bytes=result.audio_bytes,
            mime_type=result.mime_type,
            fallback_sec=result.duration_sec or job["duration_sec"],
        )
        metadata = build_track_metadata(
            composition_doc=comp or {},
            concept=concept,
            duration_sec=actual_duration_sec,
            provider_name=result.provider_name,
        )
        tags = list(
            dict.fromkeys(
                [
                    t.lower()
                    for t in [
                        *(comp or {}).get("metadata", {}).get("tags", [])[:6],
                        *(concept.get("genres") or [])[:2],
                    ]
                    if isinstance(t, str) and t.strip()
                ]
            )
        )[:12]

        now = datetime.now(timezone.utc)
        track_doc = {
            "user_id": job["user_id"],
            "composition_id": job["composition_id"],
            "concept_id": job["concept_id"],
            "project_id": job.get("project_id"),
            "scene_id": job.get("scene_id"),
            "title": job.get("title", "Untitled Track"),
            "prompt_used": job["prompt_used"],
            "storage": {
                "backend": storage_provider.backend_name,
                "file_id": file_id,
                "mime_type": result.mime_type,
                "file_size_bytes": file_size,
                "extension": result.extension,
            },
            "is_favorite": False,
            "collection_ids": [],
            "tags": tags,
            "metadata": metadata,
            "created_at": now,
            "updated_at": now,
        }
        track_res = await db.tracks.insert_one(track_doc)
        track_oid: ObjectId = track_res.inserted_id

        # Set default selected track ONLY when scene has no valid existing selection
        if job.get("scene_id"):
            scene_doc = await db.scenes.find_one(
                {"_id": job["scene_id"], "user_id": job["user_id"]},
                {"selected_track_id": 1},
            )
            has_valid_selection = False
            if scene_doc and scene_doc.get("selected_track_id"):
                existing_sel = await db.tracks.find_one(
                    {"_id": scene_doc["selected_track_id"], "user_id": job["user_id"]},
                    {"_id": 1},
                )
                has_valid_selection = existing_sel is not None
            if not has_valid_selection:
                await db.scenes.update_one(
                    {"_id": job["scene_id"], "user_id": job["user_id"]},
                    {"$set": {"selected_track_id": track_oid, "updated_at": now}},
                )

        await db.generation_jobs.update_one(
            {"_id": jid},
            {
                "$set": {
                    "status": "completed",
                    "progress_pct": 100,
                    "track_id": track_oid,
                    "completed_at": now,
                    "updated_at": now,
                }
            },
        )

        await log_history_event(
            user_id=str(job["user_id"]),
            event_type="audio_generated",
            input_summary=f"Generated audio: {job.get('title', 'Track')} ({result.provider_name})",
            composition_id=str(job["composition_id"]),
            track_id=str(track_oid),
            project_id=str(job["project_id"]) if job.get("project_id") else None,
            scene_id=str(job["scene_id"]) if job.get("scene_id") else None,
            detected_emotions=[metadata["primary_emotion"]],
            selected_prompt=job["prompt_used"],
        )
    except Exception as exc:
        logger.exception("Audio generation job %s failed", job_id)
        await db.generation_jobs.update_one(
            {"_id": jid},
            {
                "$set": {
                    "status": "failed",
                    "progress_pct": 0,
                    "error_message": str(exc)[:400],
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )


async def get_generation_job(user_id: str, job_id: str) -> GenerationJobResponse:
    db = db_manager.require_db()
    doc = await db.generation_jobs.find_one(
        {
            "_id": parse_object_id(job_id, "job_id"),
            "user_id": parse_object_id(user_id, "user_id"),
        }
    )
    if not doc:
        raise NotFoundError("Generation job not found.")
    return GenerationJobResponse(**serialize_doc(doc))


async def get_track_audio_payload(user_id: str, track_id: str) -> tuple[bytes, str, str]:
    """Load stored audio bytes, mime type, and safe download filename."""
    db = db_manager.require_db()
    doc = await db.tracks.find_one(
        {
            "_id": parse_object_id(track_id, "track_id"),
            "user_id": parse_object_id(user_id, "user_id"),
        }
    )
    if not doc:
        raise NotFoundError("Track not found.")
    storage = doc.get("storage") or {}
    audio_bytes = await storage_provider.read_audio_bytes(storage["file_id"])
    mime_type = storage.get("mime_type", "audio/wav")
    ext = storage.get("extension", "wav")
    bpm = (doc.get("metadata") or {}).get("bpm", 90)
    filename = f"{sanitize_filename(doc.get('title', 'track'))}-{bpm}bpm.{ext}"
    return audio_bytes, mime_type, filename
