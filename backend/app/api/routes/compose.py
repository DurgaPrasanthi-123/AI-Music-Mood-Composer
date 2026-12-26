"""Composition endpoints: emotion analysis, concepts, prompt refinement, and metadata export."""

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import Response

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.core.security import rate_limiter, sanitize_filename
from app.models.auth_schemas import UserPublic
from app.models.composition_schemas import (
    AnalyzeRequest,
    CompositionResponse,
    RefinePromptRequest,
    RegenerateConceptsRequest,
)
from app.services.composition_service import (
    analyze_and_compose,
    get_composition,
    refine_concept_prompt,
    regenerate_concepts,
)
from app.services.image_analysis_service import (
    MAX_IMAGE_BYTES,
    localize_image_description,
    validate_and_analyze_image,
)
from app.services.metadata_service import export_composition_csv, export_composition_json

router = APIRouter(prefix="/compose", tags=["Compose & AI Analysis"])


@router.post("/analyze-image")
async def analyze_scene_image(
    file: UploadFile = File(...),
    user_note: str = Form(default=""),
    language: str = Form(default="en"),
    current_user: UserPublic = Depends(get_current_user),
) -> dict:
    """Analyze visual color & lighting mood characteristics in memory (no permanent storage)."""
    settings = get_settings()
    rate_limiter.check(f"compose:{current_user.id}", settings.RATE_LIMIT_COMPOSE_PER_MIN)
    # Read slightly over cap to fail fast without buffering huge payloads
    file_bytes = await file.read(MAX_IMAGE_BYTES + 1)
    result = validate_and_analyze_image(
        file_bytes=file_bytes,
        filename=file.filename or "",
        content_type=file.content_type or "",
        user_note=user_note,
        language=language,
    )
    return await localize_image_description(result=result, language=language, user_note=user_note)


@router.post("/analyze", response_model=CompositionResponse)
async def analyze_scene_or_mood(
    payload: AnalyzeRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> CompositionResponse:
    settings = get_settings()
    rate_limiter.check(f"compose:{current_user.id}", settings.RATE_LIMIT_COMPOSE_PER_MIN)
    return await analyze_and_compose(user_id=current_user.id, payload=payload)


@router.get("/{composition_id}", response_model=CompositionResponse)
async def read_composition(
    composition_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> CompositionResponse:
    return await get_composition(user_id=current_user.id, composition_id=composition_id)


@router.post("/{composition_id}/concepts/regenerate", response_model=CompositionResponse)
async def regenerate_composition_concepts(
    composition_id: str,
    payload: RegenerateConceptsRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> CompositionResponse:
    settings = get_settings()
    rate_limiter.check(f"compose:{current_user.id}", settings.RATE_LIMIT_COMPOSE_PER_MIN)
    return await regenerate_concepts(
        user_id=current_user.id,
        composition_id=composition_id,
        payload=payload,
    )


@router.post("/{composition_id}/refine-prompt", response_model=CompositionResponse)
async def refine_prompt(
    composition_id: str,
    payload: RefinePromptRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> CompositionResponse:
    settings = get_settings()
    rate_limiter.check(f"compose:{current_user.id}", settings.RATE_LIMIT_COMPOSE_PER_MIN)
    return await refine_concept_prompt(
        user_id=current_user.id,
        composition_id=composition_id,
        payload=payload,
    )


@router.get("/{composition_id}/metadata/export")
async def export_metadata(
    composition_id: str,
    format: Literal["json", "csv"] = Query(default="json"),
    current_user: UserPublic = Depends(get_current_user),
) -> Response:
    comp = await get_composition(user_id=current_user.id, composition_id=composition_id)
    slug = sanitize_filename(comp.metadata.suggested_title)
    if format == "csv":
        content = export_composition_csv(comp)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{slug}-metadata.csv"'},
        )
    content = export_composition_json(comp)
    return Response(
        content=content,
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{slug}-metadata.json"'},
    )
