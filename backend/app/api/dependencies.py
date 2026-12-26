"""Shared FastAPI dependencies for authentication and signed audio tokens."""

from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import UnauthorizedError
from app.core.security import decode_token
from app.models.auth_schemas import UserPublic
from app.services.auth_service import get_user_by_id

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> UserPublic:
    """Validate Bearer JWT and return the authenticated user profile."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing Authorization Bearer token.")
    payload = decode_token(credentials.credentials, expected_type="access")
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token subject.")
    return await get_user_by_id(str(user_id))


def verify_audio_token(track_id: str, token: str = Query(..., description="Signed audio access token")) -> str:
    """Validate short-lived signed token for streaming/download URLs. Returns user_id."""
    payload = decode_token(token, expected_type="audio")
    if payload.get("track_id") != track_id:
        raise UnauthorizedError("Token does not match requested track.")
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token subject.")
    return str(user_id)


def verify_soundtrack_token(project_id: str, token: str = Query(..., description="Signed soundtrack access token")) -> str:
    """Validate short-lived signed token for project soundtrack streaming/download URLs."""
    payload = decode_token(token, expected_type="soundtrack")
    if payload.get("track_id") != project_id:
        raise UnauthorizedError("Token does not match requested project soundtrack.")
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token subject.")
    return str(user_id)
