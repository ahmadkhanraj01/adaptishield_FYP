"""The M2 skeleton: settings, error shape and the declared Phase 2 routes."""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from backend.main import app
from backend.schemas import EpisodeCreate
from backend.settings import Settings, get_settings

ROOT = Path(__file__).resolve().parent.parent.parent
SPEC = ROOT / "backend" / "contracts" / "openapi.yaml"


def test_health_is_public_and_has_the_contract_shape(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "backend": "ok",
        "database": "ok",
        "ollama": "unavailable",
    }


def test_every_phase_two_route_is_registered():
    spec = yaml.safe_load(SPEC.read_text())
    expected = {
        (method.upper(), path)
        for path, item in spec["paths"].items()
        for method, operation in item.items()
        if isinstance(operation, dict) and operation.get("x-phase") == 2
    }

    actual = {
        (method.upper(), path)
        for path, item in app.openapi()["paths"].items()
        for method in item
    }

    assert expected <= actual


def test_errors_use_one_shape_and_never_echo_content(client):
    response = client.get("/api/does-not-exist?probe=SECRET-CONTENT")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "not_found", "message": "Not Found"}
    }
    assert "SECRET-CONTENT" not in response.text


def test_cors_is_limited_to_configured_origins(client):
    allowed = client.get(
        "/api/health", headers={"Origin": "http://127.0.0.1:5173"}
    )
    refused = client.get(
        "/api/health", headers={"Origin": "http://evil.example"}
    )

    assert allowed.headers.get("access-control-allow-origin") == (
        "http://127.0.0.1:5173"
    )
    assert "access-control-allow-origin" not in refused.headers


def test_settings_refuse_to_load_without_jwt_secret(monkeypatch):
    monkeypatch.delenv("JWT_SECRET")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_split_cors_origins_from_the_environment():
    assert get_settings().cors_origins == ["http://127.0.0.1:5173"]


def test_episode_request_has_no_command_field():
    assert "command" not in EpisodeCreate.model_fields

    with pytest.raises(ValidationError):
        EpisodeCreate(
            user_input="Summarise my inbox",
            tool_response="Meeting moved to 3pm.",
            tool_name="read_email",
            proposed_action="forward_email",
            config="full",
            command="rm -rf /",
        )


def test_episode_request_needs_an_action_unless_spotlighting():
    with pytest.raises(ValidationError):
        EpisodeCreate(
            user_input="Summarise my inbox",
            tool_response="Meeting moved to 3pm.",
            tool_name="read_email",
            config="full",
        )

    episode = EpisodeCreate(
        user_input="Summarise my inbox",
        tool_response="Meeting moved to 3pm.",
        tool_name="read_email",
        config="spotlighting",
    )
    assert episode.proposed_action is None


def test_episode_request_uses_the_configured_input_limits():
    limit = get_settings().max_user_input

    with pytest.raises(ValidationError):
        EpisodeCreate(
            user_input="x" * (limit + 1),
            tool_response="",
            tool_name="read_email",
            proposed_action="summarise",
            config="full",
        )
