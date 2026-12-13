"""The public health endpoint.

The response says whether each dependency answers, never why it does not. A
failed database or Ollama check is reported as ``unavailable`` rather than an
error, so the endpoint stays usable while a dependency is down.
"""
from __future__ import annotations

import logging

import httpx
from fastapi import APIRouter
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from backend.schemas import Dependency, HealthResponse
from backend.settings import get_settings

logger = logging.getLogger("adaptishield.backend")

router = APIRouter(tags=["Health"])


def check_database() -> str:
    """Return ``ok`` if the configured database answers a trivial query."""
    settings = get_settings()
    connect_args: dict[str, object] = {}
    try:
        if make_url(settings.database_url).get_backend_name() == "postgresql":
            connect_args["connect_timeout"] = 2
        engine = create_engine(settings.database_url, connect_args=connect_args)
    except Exception:
        return Dependency.UNAVAILABLE.value
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return Dependency.OK.value
    except Exception:
        return Dependency.UNAVAILABLE.value
    finally:
        engine.dispose()


def check_ollama() -> str:
    """Return ``ok`` if the configured Ollama host lists models."""
    settings = get_settings()
    try:
        response = httpx.get(f"{settings.ollama_host}/api/tags", timeout=2.0)
    except Exception:
        return Dependency.UNAVAILABLE.value
    return (
        Dependency.OK.value
        if response.status_code == 200
        else Dependency.UNAVAILABLE.value
    )


@router.get(
    "/api/health",
    response_model=HealthResponse,
    operation_id="health",
    summary="Backend, database and Ollama status",
)
def health() -> HealthResponse:
    return HealthResponse(
        backend="ok",
        database=check_database(),
        ollama=check_ollama(),
    )
