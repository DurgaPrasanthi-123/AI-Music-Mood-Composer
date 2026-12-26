"""Prompt and generation history endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_current_user
from app.models.auth_schemas import UserPublic
from app.models.common_schemas import MessageResponse, PaginatedResponse
from app.models.library_schemas import HistoryItemResponse
from app.services.history_service import (
    clear_user_history,
    delete_history_item,
    get_history_item,
    list_history,
)

router = APIRouter(prefix="/history", tags=["History"])


@router.get("", response_model=PaginatedResponse[HistoryItemResponse])
async def read_history(
    event_type: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: UserPublic = Depends(get_current_user),
) -> PaginatedResponse[HistoryItemResponse]:
    return await list_history(
        user_id=current_user.id,
        event_type=event_type,
        query=q,
        page=page,
        page_size=page_size,
    )


@router.get("/{history_id}", response_model=HistoryItemResponse)
async def read_history_entry(
    history_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> HistoryItemResponse:
    return await get_history_item(current_user.id, history_id)


@router.delete("/{history_id}", response_model=MessageResponse)
async def remove_history_entry(
    history_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> MessageResponse:
    await delete_history_item(current_user.id, history_id)
    return MessageResponse(message="History entry deleted.")


@router.delete("", response_model=MessageResponse)
async def clear_history(
    current_user: UserPublic = Depends(get_current_user),
) -> MessageResponse:
    deleted = await clear_user_history(current_user.id)
    return MessageResponse(message=f"Cleared {deleted} history entries.", details={"deleted": deleted})
