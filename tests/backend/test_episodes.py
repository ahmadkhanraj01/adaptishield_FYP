"""M6: the engine worker, episode records and the live stage stream.

The engine is stubbed: these tests are about the service around it (queueing,
persistence, failure handling, WebSocket delivery), never about the detection
logic. A real engine in a test would also call Ollama, which tests must not do.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Callable
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api import health
from backend.auth import create_access_token, hash_password
from backend.db.models import Base, Episode, User
from backend.db.session import get_db
from backend.main import create_app
from backend.services.engine import (
    FAILURE_MESSAGE,
    INTERRUPTED_MESSAGE,
    EngineService,
    ServerSpec,
    load_servers,
)
from backend.settings import Settings

PASSWORD = "correct horse battery staple"
ROOT = Path(__file__).resolve().parent.parent.parent


class StubPipeline:
    """Stands in for ``AdaptiShieldPipeline`` without touching Ollama."""

    def __init__(self, delay: float = 0.0, fail: bool = False) -> None:
        self.delay = delay
        self.fail = fail
        self.calls: list[dict] = []

    def process_request(self, **kwargs):
        self.calls.append(kwargs)
        emit = kwargs["on_stage"]
        emit(
            "received",
            "pass",
            {
                "tool_name": kwargs["tool_name"],
                "config": "full",
            },
        )
        if self.delay:
            time.sleep(self.delay)
        if self.fail:
            raise RuntimeError("stub engine failure")

        action = kwargs["proposed_action"]
        emit(
            "final",
            "pass",
            {
                "final_status": "approved_direct",
                "tool_may_run": True,
                "safe_action": action,
            },
        )
        return {"status": "approved_direct", "tool_may_run": True}


def eventually(
    check: Callable[[], bool], timeout: float = 5.0, interval: float = 0.05
) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(interval)
    return False


@pytest.fixture()
def session_factory(tmp_path):
    # A file database, not ``:memory:``: the worker thread and the request
    # thread must see the same rows.
    engine = create_engine(
        f"sqlite+pysqlite:///{tmp_path / 'episodes.db'}",
        connect_args={"check_same_thread": False, "timeout": 10},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        engine.dispose()


@pytest.fixture()
def users(session_factory):
    with session_factory() as session:
        people = {}
        for role in ("tester", "analyst", "admin"):
            user = User(
                name=role.title(),
                email=f"{role}@example.com",
                role=role,
                password_hash=hash_password(PASSWORD),
            )
            session.add(user)
            people[role] = user
        session.commit()
    return people


@pytest.fixture()
def make_client(session_factory, users, monkeypatch):
    """Build an app around a stubbed engine, with a caller-supplied setup."""

    def build(delay: float = 0.0, fail: bool = False, queue_max: int = 20):
        settings = Settings(queue_max=queue_max)
        stub = StubPipeline(delay=delay, fail=fail)
        service = EngineService(
            settings,
            session_factory,
            pipeline_factory=lambda name: stub,
            servers=[],
        )
        app = create_app(settings, engine_service=service)

        def override_get_db():
            with session_factory() as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db
        monkeypatch.setattr(health, "check_database", lambda: "ok")
        monkeypatch.setattr(health, "check_ollama", lambda: "unavailable")
        return app, stub

    yield build


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def token(users, role: str) -> str:
    return create_access_token(users[role])


def request_body(config: str = "full", **overrides) -> dict:
    body = {
        "user_input": "Send the summary to my manager.",
        "tool_response": "Here is the summary you asked for.",
        "tool_name": "send_email",
        "proposed_action": "send_email to manager@example.com",
        "server_name": "email-api",
        "destination_url": "https://mail.legit-corp.com",
        "config": config,
    }
    body.update(overrides)
    return body


def connect(client: TestClient, app, token_value: str):
    """Open a socket and wait until the hub has registered it."""
    socket = client.websocket_connect("/ws/episodes").__enter__()
    socket.send_json({"type": "auth", "token": token_value})
    assert socket.receive_json() == {
        "type": "auth_ok",
        "role": "tester",
    }
    assert eventually(lambda: app.state.hub.client_count == 1)
    return socket


def test_websocket_events_equal_the_replayed_episode(
    make_client, users
):
    app, stub = make_client()
    with TestClient(app) as client:
        socket = connect(client, app, token(users, "tester"))
        try:
            response = client.post(
                "/api/episodes",
                json=request_body(),
                headers=bearer(token(users, "tester")),
            )
            assert response.status_code == 202
            accepted = response.json()
            assert accepted["state"] in ("queued", "running", "completed")
            episode_id = accepted["episode_id"]

            received = [socket.receive_json(), socket.receive_json()]
        finally:
            socket.__exit__(None, None, None)

        detail = client.get(
            f"/api/episodes/{episode_id}",
            headers=bearer(token(users, "tester")),
        )
        assert detail.status_code == 200
        body = detail.json()

    assert body["state"] == "completed"
    assert body["final_status"] == "approved_direct"
    assert body["tool_may_run"] is True
    assert [event["seq"] for event in received] == [0, 1]
    assert body["stage_events"] == received
    assert [event["stage"] for event in received] == ["received", "final"]


def test_wait_true_returns_the_finished_episode(make_client, users):
    app, _ = make_client()
    with TestClient(app) as client:
        response = client.post(
            "/api/episodes?wait=true",
            json=request_body(),
            headers=bearer(token(users, "tester")),
        )

    assert response.status_code == 200
    body = response.json()
    assert body["state"] == "completed"
    assert body["final_status"] == "approved_direct"
    assert [event["stage"] for event in body["stage_events"]] == [
        "received",
        "final",
    ]


def test_health_answers_while_a_job_sleeps(make_client, users):
    app, _ = make_client(delay=1.5)
    with TestClient(app) as client:
        accepted = client.post(
            "/api/episodes",
            json=request_body(),
            headers=bearer(token(users, "tester")),
        )
        assert accepted.status_code == 202

        started = time.monotonic()
        response = client.get("/api/health")
        elapsed = time.monotonic() - started

    assert response.status_code == 200
    assert response.json()["backend"] == "ok"
    assert elapsed < 1.0


def test_a_full_queue_returns_429(make_client, users):
    app, _ = make_client(delay=1.5, queue_max=1)
    with TestClient(app) as client:
        first = client.post(
            "/api/episodes",
            json=request_body(),
            headers=bearer(token(users, "tester")),
        )
        second = client.post(
            "/api/episodes",
            json=request_body(),
            headers=bearer(token(users, "tester")),
        )

    assert first.status_code == 202
    assert second.status_code == 429
    assert second.json()["error"]["code"] == "too_many_requests"


def test_a_queued_episode_is_failed_by_a_restart(session_factory, users):
    with session_factory() as session:
        tester = session.get(User, users["tester"].id)
        queued = Episode(
            origin="api",
            config="full",
            action_source="supplied",
            state="queued",
            session_id=str(uuid4()),
            tool_name="send_email",
            user_input="Send the summary.",
            tool_response="Here it is.",
            proposed_action="send_email to manager@example.com",
            created_by=tester.id,
        )
        running = Episode(
            origin="api",
            config="full",
            action_source="supplied",
            state="running",
            session_id=str(uuid4()),
            tool_name="send_email",
            user_input="Send the summary.",
            tool_response="Here it is.",
            proposed_action="send_email to manager@example.com",
            created_by=tester.id,
        )
        session.add_all([queued, running])
        session.commit()
        ids = (queued.id, running.id)

    settings = Settings()
    service = EngineService(settings, session_factory, servers=[])
    service.start()
    try:
        pass
    finally:
        service.stop()

    with session_factory() as session:
        for episode_id in ids:
            row = session.get(Episode, episode_id)
            assert row.state == "failed"
            assert row.error == INTERRUPTED_MESSAGE
            assert row.final_status is None
            assert row.tool_may_run is None
            assert row.finished_at is not None


def test_a_pipeline_failure_fails_the_episode_and_emits_the_error(
    make_client, users
):
    app, _ = make_client(fail=True)
    with TestClient(app) as client:
        accepted = client.post(
            "/api/episodes",
            json=request_body(),
            headers=bearer(token(users, "tester")),
        )
        assert accepted.status_code == 202
        episode_id = accepted.json()["episode_id"]

        def finished() -> bool:
            body = client.get(
                f"/api/episodes/{episode_id}",
                headers=bearer(token(users, "tester")),
            ).json()
            return body["state"] == "failed" and len(body["stage_events"]) == 2

        assert eventually(finished)
        body = client.get(
            f"/api/episodes/{episode_id}",
            headers=bearer(token(users, "tester")),
        ).json()

    assert body["error"] == FAILURE_MESSAGE
    assert body["final_status"] is None
    assert body["tool_may_run"] is None
    final = body["stage_events"][-1]
    assert final["stage"] == "final"
    assert final["verdict"] == "error"
    assert final["detail"]["tool_may_run"] is False


def test_a_bad_token_is_refused_and_the_socket_closed(make_client, users):
    app, _ = make_client()
    with TestClient(app) as client:
        with client.websocket_connect("/ws/episodes") as socket:
            socket.send_json({"type": "auth", "token": "not-a-jwt"})
            message = socket.receive_json()

    assert message["type"] == "error"
    assert message["code"] == "auth_failed"


def test_silence_is_refused_after_the_auth_timeout(
    make_client, users, monkeypatch
):
    from backend.api import ws

    monkeypatch.setattr(ws, "AUTH_TIMEOUT_SECONDS", 0.05)
    app, _ = make_client()
    with TestClient(app) as client:
        with client.websocket_connect("/ws/episodes") as socket:
            message = socket.receive_json()

    assert message["type"] == "error"
    assert message["code"] == "auth_failed"
    assert app.state.hub.client_count == 0


def test_unknown_episode_is_404(make_client, users):
    app, _ = make_client()
    with TestClient(app) as client:
        response = client.get(
            f"/api/episodes/{uuid4()}",
            headers=bearer(token(users, "analyst")),
        )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_servers_yaml_is_the_source_of_the_allowlist():
    servers = load_servers()
    assert servers
    assert all(isinstance(server, ServerSpec) for server in servers)
    assert {server.name for server in servers} == {"email-api", "weather-api"}
    assert (ROOT / "backend" / "config" / "servers.yaml").exists()
