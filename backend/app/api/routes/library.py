"""Library & collections endpoints for saving, organizing, and filtering tracks."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies import get_current_user
from app.models.auth_schemas import UserPublic
from app.models.common_schemas import MessageResponse, PaginatedResponse
from app.models.library_schemas import (
    CollectionCreateRequest,
    CollectionResponse,
    CollectionUpdateRequest,
    TrackResponse,
    TrackUpdateRequest,
)
from app.services.library_service import (
    create_collection,
    delete_collection,
    delete_track,
    get_track,
    list_collections,
    list_tracks,
    update_collection,
    update_track,
)

router = APIRouter(prefix="/library", tags=["Library & Collections"])


@router.get("/tracks", response_model=PaginatedResponse[TrackResponse])
async def read_tracks(
    q: Optional[str] = Query(default=None),
    emotion: Optional[str] = Query(default=None),
    genre: Optional[str] = Query(default=None),
    collection_id: Optional[str] = Query(default=None),
    favorite: Optional[bool] = Query(default=None),
    bpm_min: Optional[int] = Query(default=None, ge=40, le=200),
    bpm_max: Optional[int] = Query(default=None, ge=40, le=200),
    sort: str = Query(default="newest"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: UserPublic = Depends(get_current_user),
) -> PaginatedResponse[TrackResponse]:
    return await list_tracks(
        user_id=current_user.id,
        q=q,
        emotion=emotion,
        genre=genre,
        collection_id=collection_id,
        favorite=favorite,
        bpm_min=bpm_min,
        bpm_max=bpm_max,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/tracks/{track_id}", response_model=TrackResponse)
async def read_track(
    track_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> TrackResponse:
    return await get_track(current_user.id, track_id)


@router.patch("/tracks/{track_id}", response_model=TrackResponse)
async def patch_track(
    track_id: str,
    payload: TrackUpdateRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> TrackResponse:
    return await update_track(current_user.id, track_id, payload)


@router.delete("/tracks/{track_id}", response_model=MessageResponse)
async def remove_track(
    track_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> MessageResponse:
    await delete_track(current_user.id, track_id)
    return MessageResponse(message="Track deleted.")


@router.get("/collections", response_model=List[CollectionResponse])
async def read_collections(
    current_user: UserPublic = Depends(get_current_user),
) -> List[CollectionResponse]:
    return await list_collections(current_user.id)


@router.post("/collections", response_model=CollectionResponse, status_code=status.HTTP_201_CREATED)
async def add_collection(
    payload: CollectionCreateRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> CollectionResponse:
    return await create_collection(current_user.id, payload)


@router.patch("/collections/{collection_id}", response_model=CollectionResponse)
async def patch_collection(
    collection_id: str,
    payload: CollectionUpdateRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> CollectionResponse:
    return await update_collection(current_user.id, collection_id, payload)


@router.delete("/collections/{collection_id}", response_model=MessageResponse)
async def remove_collection(
    collection_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> MessageResponse:
    await delete_collection(current_user.id, collection_id)
    return MessageResponse(message="Collection deleted.")
