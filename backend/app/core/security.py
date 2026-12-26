"""Security utilities: password hashing, JWT tokens, signed audio tokens, rate limiting."""

import re
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Any, Deque, Dict, Optional

import bcrypt
import jwt
from jwt.exceptions import InvalidTokenError

from app.core.config import get_settings
from app.core.exceptions import RateLimitError, UnauthorizedError


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plain-text password against its stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: str, email: str, is_demo: bool = False) -> str:
    """Create a signed JWT access token for API authentication."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "type": "access",
        "demo": is_demo,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_audio_access_token(
    user_id: str,
    track_id: str,
    token_type: str = "audio",
) -> str:
    """Create a short-lived signed token for <audio> streaming and file download URLs."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "sub": user_id,
        "track_id": track_id,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.AUDIO_URL_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, expected_type: str = "access") -> Dict[str, Any]:
    """Decode and validate a JWT token."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except InvalidTokenError as exc:
        raise UnauthorizedError("Invalid or expired token") from exc

    if payload.get("type") != expected_type:
        raise UnauthorizedError("Invalid token scope")
    return payload


def sanitize_filename(name: str, max_length: int = 80) -> str:
    """Convert an arbitrary track title into a safe lowercase download filename slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9\s\-_]", "", name).strip().lower()
    cleaned = re.sub(r"[\s_]+", "-", cleaned)
    return (cleaned[:max_length].strip("-")) or "composition"


class InMemoryRateLimiter:
    """Simple sliding-window rate limiter suitable for single-instance MVP deployments."""

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str, max_requests: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        bucket = self._hits[key]
        while bucket and now - bucket[0] > window_seconds:
            bucket.popleft()
        if len(bucket) >= max_requests:
            raise RateLimitError(
                f"Rate limit reached ({max_requests} requests per {window_seconds}s). Please wait."
            )
        bucket.append(now)


rate_limiter = InMemoryRateLimiter()
