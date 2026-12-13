"""Password hashing, JWT access tokens and role checks.

Passwords are hashed with Argon2. Tokens are HS256 JWTs whose secret comes from
``JWT_SECRET``; they expire after ``JWT_EXPIRE_MINUTES`` (60 by default). The
role check is a FastAPI dependency, so a hidden button is never the only access
control.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from threading import Lock
from time import monotonic
from typing import Annotated, Callable
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.errors import ApiError
from backend.schemas import Role
from backend.settings import get_settings

ALGORITHM = "HS256"

password_hasher = PasswordHasher()

# Verified when the email does not exist, so a missing account and a wrong
# password take about the same time.
_DUMMY_HASH = password_hasher.hash("adaptishield-dummy-password")

bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="bearerAuth",
    description="JWT access token from POST /api/auth/login",
)


@dataclass(frozen=True)
class Principal:
    """The signed-in identity carried by a JWT."""

    id: UUID
    role: Role
    name: str
    email: str


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(user) -> str:
    """Sign a token for a User-like object with id, role, name and email."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "role": str(user.role),
        "name": user.name,
        "email": user.email,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Principal:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[ALGORITHM]
        )
    except jwt.ExpiredSignatureError:
        raise ApiError(
            401,
            "unauthorized",
            "The token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    except jwt.InvalidTokenError:
        raise ApiError(
            401,
            "unauthorized",
            "The token is invalid.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    try:
        principal = Principal(
            id=UUID(payload["sub"]),
            role=Role(payload["role"]),
            name=str(payload["name"]),
            email=str(payload["email"]),
        )
    except (KeyError, TypeError, ValueError):
        raise ApiError(
            401,
            "unauthorized",
            "The token is invalid.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    return principal


def require_role(*roles: str) -> Callable[..., Principal]:
    """Build a dependency that allows only the named roles."""
    allowed = {Role(role) for role in roles}

    def dependency(
        credentials: Annotated[
            HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
        ] = None,
    ) -> Principal:
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise ApiError(
                401,
                "unauthorized",
                "A bearer token is required.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        principal = decode_access_token(credentials.credentials)
        if principal.role not in allowed:
            raise ApiError(
                403,
                "forbidden",
                "This role is not allowed to use this endpoint.",
            )
        return principal

    return dependency


class LoginRateLimiter:
    """Count failed logins per client and email in a sliding window."""

    def __init__(self, max_failures: int = 5, window_seconds: float = 60.0) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = {}
        self._lock = Lock()

    def _prune(self, key: str, now: float) -> deque[float] | None:
        failures = self._failures.get(key)
        if failures is None:
            return None
        cutoff = now - self.window_seconds
        while failures and failures[0] <= cutoff:
            failures.popleft()
        if not failures:
            del self._failures[key]
            return None
        return failures

    def blocked(self, key: str) -> bool:
        with self._lock:
            failures = self._prune(key, monotonic())
            return failures is not None and len(failures) >= self.max_failures

    def record_failure(self, key: str) -> None:
        with self._lock:
            now = monotonic()
            failures = self._prune(key, now)
            if failures is None:
                failures = deque()
                self._failures[key] = failures
            failures.append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def reset_all(self) -> None:
        with self._lock:
            self._failures.clear()


login_limiter = LoginRateLimiter()
