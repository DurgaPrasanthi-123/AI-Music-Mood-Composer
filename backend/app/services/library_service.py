"""Library & collection management service for saved tracks."""

from datetime import datetime, timezone
from typing import List, Optional

from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.core.database import db_manager, parse_object_id, serialize_doc
from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import create_audio_access_token
from app.models.common_schemas import PaginatedResponse
from app.models.library_schemas import (
    CollectionCreateRequest,
    CollectionResponse,
    CollectionUpdateRequest,
    TrackResponse,
    TrackUpdateRequest,
)
from app.providers.storage_provider import storage_provider


def attach_audio_urls(track_doc: dict, user_id: str) -> TrackResponse:
    """Serialize a track document and attach short-lived signed preview/download URLs."""
    s = serialize_doc(track_doc)
    assert s is not None
    prefix = get_settings().API_V1_PREFIX
    token = create_audio_access_token(user_id=user_id, track_id=s["id"])
    s["stream_url"] = f"{prefix}/audio/{s['id']}/stream?token={token}"
    s["download_url"] = f"{prefix}/audio/{s['id']}/download?token={token}"
    return TrackResponse(**s)


async def list_tracks(
    user_id: str,
    q: Optional[str] = None,
    emotion: Optional[str] = None,
    genre: Optional[str] = None,
    collection_id: Optional[str] = None,
    favorite: Optional[bool] = None,
    bpm_min: Optional[int] = None,
    bpm_max: Optional[int] = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[TrackResponse]:
    db = db_manager.require_db()
    uid = parse_object_id(user_id, "user_id")
    flt: dict = {"user_id": uid}

    if favorite is True:
        flt["is_favorite"] = True
    if collection_id:
        flt["collection_ids"] = parse_object_id(collection_id, "collection_id")
    if emotion and emotion.strip():
        flt["metadata.primary_emotion"] = {"$regex": emotion.strip(), "$options": "i"}
    if genre and genre.strip():
        flt["metadata.genres"] = {"$regex": genre.strip(), "$options": "i"}
    if bpm_min is not None or bpm_max is not None:
        bpm_cond: dict = {}
        if bpm_min is not None:
            bpm_cond["$gte"] = bpm_min
        if bpm_max is not None:
            bpm_cond["$lte"] = bpm_max
        flt["metadata.bpm"] = bpm_cond
    if q and q.strip():
        term = q.strip()
        flt["$or"] = [
            {"title": {"$regex": term, "$options": "i"}},
            {"tags": {"$regex": term, "$options": "i"}},
            {"prompt_used": {"$regex": term, "$options": "i"}},
            {"metadata.primary_emotion": {"$regex": term, "$options": "i"}},
            {"metadata.genres": {"$regex": term, "$options": "i"}},
        ]

    sort_map = {
        "newest": ("created_at", -1),
        "oldest": ("created_at", 1),
        "title": ("title", 1),
        "bpm_asc": ("metadata.bpm", 1),
        "bpm_desc": ("metadata.bpm", -1),
    }
    sort_field, sort_dir = sort_map.get(sort, ("created_at", -1))

    total = await db.tracks.count_documents(flt)
    skip = (page - 1) * page_size
    docs = await db.tracks.find(flt).sort(sort_field, sort_dir).skip(skip).limit(page_size).to_list(length=page_size)
    items = [attach_audio_urls(d, user_id) for d in docs]
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(skip + len(items)) < total,
    )


async def get_track(user_id: str, track_id: str) -> TrackResponse:
    db = db_manager.require_db()
    doc = await db.tracks.find_one(
        {
            "_id": parse_object_id(track_id, "track_id"),
            "user_id": parse_object_id(user_id, "user_id"),
        }
    )
    if not doc:
        raise NotFoundError("Track not found.")
    return attach_audio_urls(doc, user_id)


async def update_track(user_id: str, track_id: str, payload: TrackUpdateRequest) -> TrackResponse:
    db = db_manager.require_db()
    tid = parse_object_id(track_id, "track_id")
    uid = parse_object_id(user_id, "user_id")
    updates = payload.model_dump(exclude_none=True)
    if "tags" in updates:
        updates["tags"] = [t.strip().lower() for t in updates["tags"] if t.strip()][:15]
    if "collection_ids" in updates:
        updates["collection_ids"] = [parse_object_id(cid, "collection_id") for cid in updates["collection_ids"]]
    updates["updated_at"] = datetime.now(timezone.utc)

    doc = await db.tracks.find_one_and_update(
        {"_id": tid, "user_id": uid},
        {"$set": updates},
        return_document=True,
    )
    if not doc:
        raise NotFoundError("Track not found.")
    return attach_audio_urls(doc, user_id)


async def delete_track(user_id: str, track_id: str) -> None:
    db = db_manager.require_db()
    tid = parse_object_id(track_id, "track_id")
    uid = parse_object_id(user_id, "user_id")
    doc = await db.tracks.find_one_and_delete({"_id": tid, "user_id": uid})
    if not doc:
        raise NotFoundError("Track not found.")
    await db.scenes.update_many(
        {"user_id": uid, "selected_track_id": tid},
        {"$set": {"selected_track_id": None}},
    )
    if (doc.get("metadata") or {}).get("track_kind") == "final_soundtrack":
        await db.projects.update_many(
            {"user_id": uid, "final_soundtrack.library_track_id": str(tid)},
            {"$unset": {"final_soundtrack": ""}},
        )
    file_id = (doc.get("storage") or {}).get("file_id")
    if file_id:
        await storage_provider.delete_audio(str(file_id))


async def list_collections(user_id: str) -> List[CollectionResponse]:
    db = db_manager.require_db()
    uid = parse_object_id(user_id, "user_id")
    cols = await db.collections.find({"user_id": uid}).sort("name", 1).to_list(length=100)
    results: List[CollectionResponse] = []
    for col in cols:
        count = await db.tracks.count_documents({"user_id": uid, "collection_ids": col["_id"]})
        s = serialize_doc(col)
        assert s is not None
        s["track_count"] = count
        results.append(CollectionResponse(**s))
    return results


async def create_collection(user_id: str, payload: CollectionCreateRequest) -> CollectionResponse:
    db = db_manager.require_db()
    now = datetime.now(timezone.utc)
    doc = {
        "user_id": parse_object_id(user_id, "user_id"),
        "name": payload.name.strip(),
        "description": (payload.description or "").strip(),
        "color": payload.color,
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = await db.collections.insert_one(doc)
    except DuplicateKeyError as exc:
        raise ConflictError("A collection with this name already exists.") from exc
    doc["_id"] = res.inserted_id
    s = serialize_doc(doc)
    assert s is not None
    s["track_count"] = 0
    return CollectionResponse(**s)


async def update_collection(
    user_id: str,
    collection_id: str,
    payload: CollectionUpdateRequest,
) -> CollectionResponse:
    db = db_manager.require_db()
    cid = parse_object_id(collection_id, "collection_id")
    uid = parse_object_id(user_id, "user_id")
    updates = payload.model_dump(exclude_none=True)
    updates["updated_at"] = datetime.now(timezone.utc)
    try:
        doc = await db.collections.find_one_and_update(
            {"_id": cid, "user_id": uid},
            {"$set": updates},
            return_document=True,
        )
    except DuplicateKeyError as exc:
        raise ConflictError("A collection with this name already exists.") from exc
    if not doc:
        raise NotFoundError("Collection not found.")
    count = await db.tracks.count_documents({"user_id": uid, "collection_ids": cid})
    s = serialize_doc(doc)
    assert s is not None
    s["track_count"] = count
    return CollectionResponse(**s)


async def delete_collection(user_id: str, collection_id: str) -> None:
    db = db_manager.require_db()
    cid = parse_object_id(collection_id, "collection_id")
    uid = parse_object_id(user_id, "user_id")
    res = await db.collections.delete_one({"_id": cid, "user_id": uid})
    if res.deleted_count == 0:
        raise NotFoundError("Collection not found.")
    await db.tracks.update_many(
        {"user_id": uid, "collection_ids": cid},
        {"$pull": {"collection_ids": cid}},
    )
