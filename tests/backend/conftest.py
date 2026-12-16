"""Test configuration for the backend.

The environment is set before ``backend.main`` is imported, because importing
the app reads its settings. The app must never talk to Ollama in a test, so the
health checks are stubbed per test.
"""
from __future__ import annotations

import os

import pytest

os.environ["JWT_SECRET"] = "test-jwt-secret-not-for-production"
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ["CORS_ORIGINS"] = "http://127.0.0.1:5173"
os.environ["QUEUE_MAX"] = "20"
os.environ["MAX_TOOL_RESPONSE"] = "100000"
os.environ["MAX_USER_INPUT"] = "10000"
os.environ["OLLAMA_HOST"] = "http://127.0.0.1:11434"

from backend.settings import get_settings  # noqa: E402

get_settings.cache_clear()


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "postgresql: needs a disposable PostgreSQL 16 server",
    )


@pytest.fixture(autouse=True)
def _keep_engine_logger() -> None:
    """Undo ``quiet_stdout()`` so engine-output tests still see their lines."""
    from utils.engine_log import logger

    handlers = list(logger.handlers)
    level = logger.level
    propagate = logger.propagate
    yield
    logger.handlers[:] = handlers
    logger.setLevel(level)
    logger.propagate = propagate


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch):
    from fastapi.testclient import TestClient

    from backend.api import health
    from backend.main import app

    monkeypatch.setattr(health, "check_database", lambda: "ok")
    monkeypatch.setattr(health, "check_ollama", lambda: "unavailable")
    with TestClient(app) as test_client:
        yield test_client
