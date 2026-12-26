"""Prompt and generation history logging and querying service."""

from datetime import datetime, timezone
from typing import List, Optional

from bson import ObjectId

from app.core.database import db_manager, parse_object_id, serialize_doc
from app.core.exceptions import NotFoundError
from app.models.common_schemas import PaginatedResponse
from app.models.library_schemas import HistoryItemResponse


async def log_history_event(
    user_id: str,
    event_type: str,
    input_summary: str,
    composition_id: Optional[str] = None,
    track_id: Optional[str] = None,
    project_id: Optional[str] = None,
    scene_id: Optional[str] = None,
    detected_emotions: Optional[List[str]] = None,
    selected_prompt: Optional[str] = None,
) -> str:
    db = db_manager.require_db()
    doc = {
        "user_id": parse_object_id(user_id, "user_id"),
        "event_type": event_type,
        "input_summary": input_summary.strip()[:280],
        "composition_id": parse_object_id(composition_id, "composition_id") if composition_id else None,
        "track_id": parse_object_id(track_id, "track_id") if track_id else None,
        "project_id": parse_object_id(project_id, "project_id") if project_id else None,
        "scene_id": parse_object_id(scene_id, "scene_id") if scene_id else None,
        "detected_emotions": detected_emotions or [],
        "selected_prompt": (selected_prompt or "")[:600] or None,
        "created_at": datetime.now(timezone.utc),
    }
    res = await db.history_logs.insert_one(doc)
    return str(res.inserted_id)


async def list_history(
    user_id: str,
    event_type: Optional[str] = None,
    query: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[HistoryItemResponse]:
    db = db_manager.require_db()
    flt: dict = {"user_id": parse_object_id(user_id, "user_id")}
    if event_type:
        flt["event_type"] = event_type
    if query and query.strip():
        flt["$or"] = [
            {"input_summary": {"$regex": query.strip(), "$options": "i"}},
            {"selected_prompt": {"$regex": query.strip(), "$options": "i"}},
            {"detected_emotions": {"$regex": query.strip(), "$options": "i"}},
        ]

    total = await db.history_logs.count_documents(flt)
    skip = (page - 1) * page_size
    cursor = db.history_logs.find(flt).sort("created_at", -1).skip(skip).limit(page_size)
    docs = await cursor.to_list(length=page_size)
    items = [HistoryItemResponse(**serialize_doc(d)) for d in docs]
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(skip + len(items)) < total,
    )


async def get_history_item(user_id: str, history_id: str) -> HistoryItemResponse:
    db = db_manager.require_db()
    doc = await db.history_logs.find_one(
        {
            "_id": parse_object_id(history_id, "history_id"),
            "user_id": parse_object_id(user_id, "user_id"),
        }
    )
    if not doc:
        raise NotFoundError("History item not found.")
    return HistoryItemResponse(**serialize_doc(doc))


async def delete_history_item(user_id: str, history_id: str) -> None:
    db = db_manager.require_db()
    res = await db.history_logs.delete_one(
        {
            "_id": parse_object_id(history_id, "history_id"),
            "user_id": parse_object_id(user_id, "user_id"),
        }
    )
    if res.deleted_count == 0:
        raise NotFoundError("History item not found.")


async def clear_user_history(user_id: str) -> int:
    db = db_manager.require_db()
    res = await db.history_logs.delete_many({"user_id": ObjectId(user_id)})
    return int(res.deleted_count)
