"""Multi-scene project & scene-wise music suggestion endpoints."""

from typing import List

from fastapi import APIRouter, Depends, Header, Response, status

from app.api.dependencies import get_current_user, verify_soundtrack_token
from app.api.routes.audio import build_range_audio_response
from app.core.config import get_settings
from app.core.security import rate_limiter
from app.models.auth_schemas import UserPublic
from app.models.common_schemas import MessageResponse
from app.models.scene_schemas import (
    ContinuityPlanResponse,
    FinalSoundtrackResponse,
    ProjectCreateRequest,
    ProjectDetailResponse,
    ProjectResponse,
    ProjectUpdateRequest,
    SceneCreateRequest,
    SceneResponse,
    SceneSuggestRequest,
    SceneSuggestResponse,
    SceneUpdateRequest,
    SoundtrackGenerateRequest,
    SoundtrackSettings,
    SoundtrackSettingsUpdateRequest,
)
from app.services.scene_service import (
    add_scene,
    create_project,
    delete_project,
    delete_scene,
    generate_project_continuity_plan,
    get_project_detail,
    list_projects,
    suggest_scene_music,
    update_project,
    update_scene,
)
from app.services.soundtrack_service import (
    generate_project_soundtrack,
    get_project_soundtrack_payload,
    update_soundtrack_settings,
)

router = APIRouter(prefix="/projects", tags=["Projects & Scene-Wise Scoring"])


@router.get("", response_model=List[ProjectResponse])
async def get_projects(current_user: UserPublic = Depends(get_current_user)) -> List[ProjectResponse]:
    return await list_projects(current_user.id)


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_new_project(
    payload: ProjectCreateRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> ProjectResponse:
    return await create_project(current_user.id, payload)


@router.get("/{project_id}", response_model=ProjectDetailResponse)
async def read_project(
    project_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> ProjectDetailResponse:
    return await get_project_detail(current_user.id, project_id)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def patch_project(
    project_id: str,
    payload: ProjectUpdateRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> ProjectResponse:
    return await update_project(current_user.id, project_id, payload)


@router.delete("/{project_id}", response_model=MessageResponse)
async def remove_project(
    project_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> MessageResponse:
    await delete_project(current_user.id, project_id)
    return MessageResponse(message="Project deleted.")


@router.post("/{project_id}/scenes", response_model=SceneResponse, status_code=status.HTTP_201_CREATED)
async def create_scene(
    project_id: str,
    payload: SceneCreateRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> SceneResponse:
    return await add_scene(current_user.id, project_id, payload)


@router.patch("/{project_id}/scenes/{scene_id}", response_model=SceneResponse)
async def patch_scene(
    project_id: str,
    scene_id: str,
    payload: SceneUpdateRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> SceneResponse:
    return await update_scene(current_user.id, project_id, scene_id, payload)


@router.delete("/{project_id}/scenes/{scene_id}", response_model=MessageResponse)
async def remove_scene(
    project_id: str,
    scene_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> MessageResponse:
    await delete_scene(current_user.id, project_id, scene_id)
    return MessageResponse(message="Scene deleted.")


@router.post("/{project_id}/scenes/{scene_id}/suggest", response_model=SceneSuggestResponse)
async def suggest_for_scene(
    project_id: str,
    scene_id: str,
    payload: SceneSuggestRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> SceneSuggestResponse:
    settings = get_settings()
    rate_limiter.check(f"compose:{current_user.id}", settings.RATE_LIMIT_COMPOSE_PER_MIN)
    return await suggest_scene_music(current_user.id, project_id, scene_id, payload)


@router.post("/{project_id}/continuity-plan", response_model=ContinuityPlanResponse)
async def create_continuity_plan(
    project_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> ContinuityPlanResponse:
    settings = get_settings()
    rate_limiter.check(f"compose:{current_user.id}", settings.RATE_LIMIT_COMPOSE_PER_MIN)
    return await generate_project_continuity_plan(current_user.id, project_id)


@router.patch("/{project_id}/soundtrack/settings", response_model=SoundtrackSettings)
async def save_soundtrack_settings(
    project_id: str,
    payload: SoundtrackSettingsUpdateRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> SoundtrackSettings:
    """Persist per-scene volume and manual transition editing settings without regenerating audio."""
    return await update_soundtrack_settings(
        user_id=current_user.id,
        project_id=project_id,
        scene_volumes=payload.scene_volumes,
        transition_overrides=payload.transition_overrides,
    )


@router.post("/{project_id}/soundtrack/generate", response_model=FinalSoundtrackResponse)
async def create_final_soundtrack(
    project_id: str,
    payload: SoundtrackGenerateRequest = SoundtrackGenerateRequest(),
    current_user: UserPublic = Depends(get_current_user),
) -> FinalSoundtrackResponse:
    settings = get_settings()
    rate_limiter.check(f"audio:{current_user.id}", settings.RATE_LIMIT_AUDIO_PER_MIN)
    return await generate_project_soundtrack(
        user_id=current_user.id,
        project_id=project_id,
        title_override=payload.title,
        scene_volumes=payload.scene_volumes,
        transition_overrides=payload.transition_overrides,
    )


@router.get("/{project_id}/soundtrack/stream")
async def stream_final_soundtrack(
    project_id: str,
    range_header: str | None = Header(default=None, alias="Range"),
    user_id: str = Depends(verify_soundtrack_token),
) -> Response:
    """Serve the project's combined soundtrack WAV with HTTP Range (206) support."""
    audio_bytes, mime_type, _filename = await get_project_soundtrack_payload(
        user_id=user_id, project_id=project_id
    )
    return build_range_audio_response(audio_bytes, mime_type, range_header)


@router.get("/{project_id}/soundtrack/download")
async def download_final_soundtrack(
    project_id: str,
    user_id: str = Depends(verify_soundtrack_token),
) -> Response:
    """Download the project's combined soundtrack WAV as an attachment."""
    audio_bytes, mime_type, filename = await get_project_soundtrack_payload(
        user_id=user_id, project_id=project_id
    )
    return Response(
        content=audio_bytes,
        status_code=status.HTTP_200_OK,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(audio_bytes)),
        },
    )
