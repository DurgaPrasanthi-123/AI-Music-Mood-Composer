"""Authentication endpoints: register, login, demo workspace, and current user."""

from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_current_user
from app.models.auth_schemas import AuthResponse, LoginRequest, RegisterRequest, UserPublic
from app.services.auth_service import get_or_create_demo_session, login_user, register_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest) -> AuthResponse:
    return await register_user(payload)


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest) -> AuthResponse:
    return await login_user(payload)


@router.post("/demo", response_model=AuthResponse)
async def demo_login() -> AuthResponse:
    """Start or resume the demo workspace session when DEMO_MODE_ENABLED is true."""
    return await get_or_create_demo_session()


@router.get("/me", response_model=UserPublic)
async def read_me(current_user: UserPublic = Depends(get_current_user)) -> UserPublic:
    return current_user
