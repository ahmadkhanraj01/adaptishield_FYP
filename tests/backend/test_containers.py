"""M9: the container and CI definitions carry the rules that matter.

Static checks only. They do not start Docker; they pin the choices that a later
edit must not quietly lose: the Python version, the database image with a real
healthcheck, host networking for Ollama, a loopback-only database port, the
migration-before-server command, and a CI PostgreSQL service.
"""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent


def test_dockerfile_pins_python_and_runs_unprivileged():
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")

    assert "FROM python:3.10.12" in text
    assert "numpy==1.26.4" in requirements
    assert "USER appuser" in text
    assert "backend.main:app" in text
    assert "requirements.txt" in text


def test_compose_keeps_ollama_on_the_host_and_postgres_on_loopback():
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    services = compose["services"]

    db = services["db"]
    assert db["image"] == "postgres:16"
    # Loopback only. DB_PORT may move the host side, but it defaults to 5432.
    assert db["ports"] == ["127.0.0.1:${DB_PORT:-5432}:5432"]
    assert "pg_isready" in " ".join(db["healthcheck"]["test"])
    assert db["volumes"] == ["pgdata:/var/lib/postgresql/data"]

    backend = services["backend"]
    assert backend["network_mode"] == "host"
    assert backend["env_file"] == ".env"
    assert backend["depends_on"]["db"]["condition"] == "service_healthy"
    assert "telemetry:/app/logs" in backend["volumes"]
    command = backend["command"]
    assert "alembic upgrade head" in command
    assert "uvicorn backend.main:app" in command

    assert set(compose["volumes"]) == {"pgdata", "telemetry"}


def test_ci_runs_a_postgres_service_and_the_postgres_tests():
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    job = workflow["jobs"]["test"]

    assert job["services"]["postgres"]["image"] == "postgres:16"
    assert job["services"]["postgres"]["options"].count("pg_isready") == 1

    setup = next(
        step for step in job["steps"] if step.get("uses", "").startswith(
            "actions/setup-python"
        )
    )
    assert setup["with"]["python-version"] == "3.10.12"

    postgres_step = next(
        step for step in job["steps"] if step.get("name") == "Run PostgreSQL tests"
    )
    assert postgres_step["env"]["DATABASE_URL"].startswith("postgresql")
    assert "pytest" in postgres_step["run"]

    compose_step = next(
        step for step in job["steps"] if step.get("name") == "Validate the Compose file"
    )
    assert "docker compose config" in compose_step["run"]
