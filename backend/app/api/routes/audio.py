"""Audio generation, async job polling, HTTP Range streaming, and download endpoints."""

import re

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Response, status

from app.api.dependencies import get_current_user, verify_audio_token
from app.core.config import get_settings
from app.core.security import rate_limiter
from app.models.audio_schemas import AudioGenerateRequest, GenerationJobResponse
from app.models.auth_schemas import UserPublic
from app.services.audio_service import (
    create_generation_job,
    get_generation_job,
    get_track_audio_payload,
    process_generation_job,
)

router = APIRouter(prefix="/audio", tags=["Audio Generation & Streaming"])

_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")


def build_range_audio_response(
    audio_bytes: bytes,
    mime_type: str,
    range_header: str | None = None,
) -> Response:
    """Return full or 206 Partial Content audio response supporting HTTP Range scrubbing."""
    total_size = len(audio_bytes)
    if range_header:
        match = _RANGE_RE.match(range_header.strip())
        if match:
            start_str, end_str = match.groups()
            start = int(start_str) if start_str else 0
            end = int(end_str) if end_str else total_size - 1
            end = min(end, total_size - 1)
            if start <= end and start < total_size:
                chunk = audio_bytes[start : end + 1]
                return Response(
                    content=chunk,
                    status_code=status.HTTP_206_PARTIAL_CONTENT,
                    media_type=mime_type,
                    headers={
                        "Content-Range": f"bytes {start}-{end}/{total_size}",
                        "Accept-Ranges": "bytes",
                        "Content-Length": str(len(chunk)),
                    },
                )
    return Response(
        content=audio_bytes,
        status_code=status.HTTP_200_OK,
        media_type=mime_type,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Length": str(total_size),
        },
    )


@router.post("/generate", response_model=GenerationJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def trigger_audio_generation(
    payload: AudioGenerateRequest,
    background_tasks: BackgroundTasks,
    current_user: UserPublic = Depends(get_current_user),
) -> GenerationJobResponse:
    settings = get_settings()
    rate_limiter.check(f"audio:{current_user.id}", settings.RATE_LIMIT_AUDIO_PER_MIN)
    job = await create_generation_job(user_id=current_user.id, payload=payload)
    background_tasks.add_task(process_generation_job, job.id)
    return job


@router.get("/jobs/{job_id}", response_model=GenerationJobResponse)
async def poll_generation_job(
    job_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> GenerationJobResponse:
    return await get_generation_job(user_id=current_user.id, job_id=job_id)


@router.get("/{track_id}/stream")
async def stream_track_audio(
    track_id: str,
    range_header: str | None = Header(default=None, alias="Range"),
    user_id: str = Depends(verify_audio_token),
) -> Response:
    """Serve audio with HTTP Range (206 Partial Content) support for smooth player scrubbing."""
    audio_bytes, mime_type, _filename = await get_track_audio_payload(user_id=user_id, track_id=track_id)
    return build_range_audio_response(audio_bytes, mime_type, range_header)


@router.get("/{track_id}/download")
async def download_track_audio(
    track_id: str,
    user_id: str = Depends(verify_audio_token),
) -> Response:
    """Download generated track as an attachment with a clean descriptive filename."""
    audio_bytes, mime_type, filename = await get_track_audio_payload(user_id=user_id, track_id=track_id)
    return Response(
        content=audio_bytes,
        status_code=status.HTTP_200_OK,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(audio_bytes)),
        },
    )
