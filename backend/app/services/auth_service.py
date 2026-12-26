"""Authentication service: registration, login, demo workspace, and user lookup."""

from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.core.database import db_manager, parse_object_id, serialize_doc
from app.core.exceptions import AppError, ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.auth_schemas import AuthResponse, LoginRequest, RegisterRequest, UserPublic

DEMO_EMAIL = "demo@musicmoodcomposer.local"


def _to_user_public(doc: dict, is_demo: bool = False) -> UserPublic:
    s = serialize_doc(doc)
    assert s is not None
    return UserPublic(
        id=s["id"],
        name=s["name"],
        email=s["email"],
        role=s.get("role", "user"),
        is_demo=is_demo or s.get("email") == DEMO_EMAIL,
        created_at=s.get("created_at"),
    )


async def register_user(payload: RegisterRequest) -> AuthResponse:
    db = db_manager.require_db()
    email = payload.email.lower().strip()
    now = datetime.now(timezone.utc)
    doc = {
        "name": payload.name.strip(),
        "email": email,
        "password_hash": hash_password(payload.password),
        "role": "user",
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = await db.users.insert_one(doc)
    except DuplicateKeyError as exc:
        raise ConflictError("An account with this email already exists.") from exc

    doc["_id"] = res.inserted_id
    user = _to_user_public(doc)
    token = create_access_token(user_id=user.id, email=user.email, is_demo=False)
    return AuthResponse(access_token=token, user=user)


async def login_user(payload: LoginRequest) -> AuthResponse:
    db = db_manager.require_db()
    email = payload.email.lower().strip()
    doc = await db.users.find_one({"email": email})
    if not doc or not verify_password(payload.password, doc.get("password_hash", "")):
        raise UnauthorizedError("Invalid email or password.")

    user = _to_user_public(doc)
    token = create_access_token(user_id=user.id, email=user.email, is_demo=user.is_demo)
    return AuthResponse(access_token=token, user=user)


async def get_or_create_demo_session() -> AuthResponse:
    """Issue a token for the built-in demo user when DEMO_MODE_ENABLED=true."""
    settings = get_settings()
    if not settings.DEMO_MODE_ENABLED:
        raise AppError("Demo mode is disabled on this server.", code="DEMO_DISABLED", status_code=403)

    db = db_manager.require_db()
    doc = await db.users.find_one({"email": DEMO_EMAIL})
    if not doc:
        now = datetime.now(timezone.utc)
        doc = {
            "name": "Demo Composer",
            "email": DEMO_EMAIL,
            "password_hash": hash_password("demo-session-locked"),
            "role": "demo",
            "created_at": now,
            "updated_at": now,
        }
        try:
            res = await db.users.insert_one(doc)
            doc["_id"] = res.inserted_id
        except DuplicateKeyError:
            doc = await db.users.find_one({"email": DEMO_EMAIL})

    assert doc is not None
    user = _to_user_public(doc, is_demo=True)
    token = create_access_token(user_id=user.id, email=user.email, is_demo=True)
    return AuthResponse(access_token=token, user=user)


async def get_user_by_id(user_id: str) -> UserPublic:
    db = db_manager.require_db()
    oid = parse_object_id(user_id, "user_id")
    doc = await db.users.find_one({"_id": oid})
    if not doc:
        raise UnauthorizedError("User account not found.")
    return _to_user_public(doc)
