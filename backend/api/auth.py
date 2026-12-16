"""Login: exchange email and password for a short-lived JWT."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth import (
    _DUMMY_HASH,
    create_access_token,
    login_limiter,
    verify_password,
)
from backend.db.models import User
from backend.db.session import get_db
from backend.errors import ApiError
from backend.schemas import LoginRequest, LoginResponse, Role
from backend.settings import get_settings

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post(
    "/login",
    response_model=LoginResponse,
    operation_id="login",
    summary="Exchange email and password for a JWT",
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> LoginResponse:
    email = payload.email.strip().lower()
    client = request.client.host if request.client else "unknown"
    key = f"{client}|{email}"

    if login_limiter.blocked(key):
        raise ApiError(
            429,
            "too_many_requests",
            "Too many failed login attempts. Try again later.",
            headers={"Retry-After": "60"},
        )

    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None:
        # Spend the same time as a real check, so the response does not reveal
        # whether the email exists.
        verify_password(payload.password, _DUMMY_HASH)
        login_limiter.record_failure(key)
        raise ApiError(401, "unauthorized", "Wrong email or password.")

    password_ok = verify_password(payload.password, user.password_hash)
    if not user.is_active or not password_ok:
        login_limiter.record_failure(key)
        raise ApiError(401, "unauthorized", "Wrong email or password.")

    login_limiter.reset(key)
    settings = get_settings()
    return LoginResponse(
        access_token=create_access_token(user),
        token_type="bearer",
        expires_in=settings.jwt_expire_minutes * 60,
        role=Role(user.role),
    )
