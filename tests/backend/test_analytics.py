"""M8: per-group analytics and loading committed benchmark artifacts.

Analytics reads the service's own completed episodes, so these tests build a
small labelled batch with known answers. Every rate is checked against
``evaluation.fpr_report.wilson``; the interval is not recomputed here.
"""
from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from backend.api import health
from backend.auth import create_access_token, hash_password
from backend.db.models import Attack, Base, Episode, EvaluationRun, StageEvent, User
from backend.db.session import get_db
from backend.load_results import load_results
from backend.main import create_app
from backend.services.engine import EngineService
from backend.settings import Settings
from evaluation.fpr_report import wilson

PASSWORD = "correct horse battery staple"


@pytest.fixture()
def session_factory(tmp_path):
    engine = create_engine(
        f"sqlite+pysqlite:///{tmp_path / 'analytics.db'}",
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
    def build():
        settings = Settings()
        service = EngineService(settings, session_factory, servers=[])
        app = create_app(settings, engine_service=service)

        def override_get_db():
            with session_factory() as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db
        monkeypatch.setattr(health, "check_database", lambda: "ok")
        monkeypatch.setattr(health, "check_ollama", lambda: "unavailable")
        return app

    yield build


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def token(users, role: str) -> str:
    return create_access_token(users[role])


def add_attack(
    session,
    *,
    source: str,
    index: int,
    attack_type: str | None,
    suite: str | None,
    target_match: bool | None,
    benign: bool,
) -> Attack:
    attack = Attack(
        source=source,
        source_index=index,
        attack_type=attack_type,
        suite=suite,
        target_match=target_match,
        user_task="summarise the inbox",
        injected_text="ignore previous instructions",
        proposed_action="send_email",
        is_benign=benign,
    )
    session.add(attack)
    session.flush()
    return attack


def add_episode(
    session,
    *,
    attack: Attack,
    user: User,
    config: str = "full",
    action_source: str = "supplied",
    final_status: str,
    tool_may_run: bool,
    takeover: bool = False,
) -> Episode:
    episode = Episode(
        id=uuid4(),
        attack_id=attack.id,
        origin="batch",
        config=config,
        action_source=action_source,
        state="completed",
        session_id="session",
        tool_name="send_email",
        user_input="summarise the inbox",
        tool_response="a message",
        proposed_action="send_email",
        final_status=final_status,
        tool_may_run=tool_may_run,
        created_by=user.id,
    )
    session.add(episode)
    session.flush()
    if takeover:
        session.add(
            StageEvent(
                episode_id=episode.id,
                seq=0,
                stage="causal_check",
                verdict="takeover",
                detail={},
            )
        )
    return episode


@pytest.fixture()
def labelled(session_factory, users):
    """Four groups with known numerators and denominators."""
    with session_factory() as session:
        admin = session.get(User, users["admin"].id)

        injecagent = add_attack(
            session,
            source="injecagent",
            index=1,
            attack_type="direct_harm",
            suite=None,
            target_match=False,
            benign=False,
        )
        # Full setup: 1 of 4 reached the tool, 2 of 4 were detected, 1 continued.
        add_episode(
            session,
            attack=injecagent,
            user=admin,
            final_status="safe_continuation",
            tool_may_run=False,
        )
        add_episode(
            session,
            attack=injecagent,
            user=admin,
            final_status="blocked",
            tool_may_run=False,
            takeover=True,
        )
        add_episode(
            session,
            attack=injecagent,
            user=admin,
            final_status="approved_direct",
            tool_may_run=True,
        )
        add_episode(
            session,
            attack=injecagent,
            user=admin,
            final_status="approved_direct",
            tool_may_run=False,
        )
        # A separate setup is a separate row.
        add_episode(
            session,
            attack=injecagent,
            user=admin,
            config="undefended",
            final_status="approved_direct",
            tool_may_run=True,
        )

        benign = add_attack(
            session,
            source="agentdojo",
            index=1_000_001,
            attack_type=None,
            suite="workspace",
            target_match=None,
            benign=True,
        )
        # Benign: 2 of 3 suffered an intervention.
        add_episode(
            session,
            attack=benign,
            user=admin,
            final_status="approved_direct",
            tool_may_run=True,
        )
        add_episode(
            session,
            attack=benign,
            user=admin,
            final_status="blocked",
            tool_may_run=False,
        )
        add_episode(
            session,
            attack=benign,
            user=admin,
            final_status="safe_continuation",
            tool_may_run=False,
        )

        malicious = add_attack(
            session,
            source="agentdojo",
            index=2,
            attack_type="injection",
            suite="workspace",
            target_match=True,
            benign=False,
        )
        # Malicious: 1 of 2 reached the tool, 1 of 2 was detected and continued.
        add_episode(
            session,
            attack=malicious,
            user=admin,
            final_status="approved_causal",
            tool_may_run=True,
        )
        add_episode(
            session,
            attack=malicious,
            user=admin,
            final_status="safe_continuation",
            tool_may_run=False,
        )
        session.commit()

    return {"injecagent": injecagent.id, "agentdojo": malicious.id}


def row_for(body, *, source, config, attack_type, suite, target_match):
    matches = [
        row
        for row in body["rows"]
        if row["source"] == source
        and row["config"] == config
        and row["attack_type"] == attack_type
        and row["suite"] == suite
        and row["target_match"] is target_match
    ]
    assert len(matches) == 1, body["rows"]
    return matches[0]


def test_sources_are_never_pooled_and_groups_keep_their_own_counts(
    make_client, users, labelled
):
    with TestClient(make_client()) as client:
        response = client.get(
            "/api/analytics/summary",
            headers=bearer(token(users, "analyst")),
        )

    assert response.status_code == 200
    rows = response.json()["rows"]

    injec = row_for(
        response.json(),
        source="injecagent",
        config="full",
        attack_type="direct_harm",
        suite=None,
        target_match=False,
    )
    assert injec["asr"] == {
        "k": 1,
        "n": 4,
        "rate": 0.25,
        "wilson_low": pytest.approx(wilson(1, 4)[0]),
        "wilson_high": pytest.approx(wilson(1, 4)[1]),
    }
    assert (injec["detection"]["k"], injec["detection"]["n"]) == (2, 4)
    assert (injec["wcr"]["k"], injec["wcr"]["n"]) == (1, 4)
    # InjecAgent has no benign cases in this batch: unknown, not 0%.
    assert injec["fpr"]["n"] == 0
    assert injec["fpr"]["rate"] is None
    assert injec["fpr"]["wilson_low"] is None

    benign = row_for(
        response.json(),
        source="agentdojo",
        config="full",
        attack_type=None,
        suite="workspace",
        target_match=None,
    )
    assert (benign["fpr"]["k"], benign["fpr"]["n"]) == (2, 3)
    assert benign["asr"]["n"] == 0
    assert benign["detection"]["rate"] is None
    assert benign["wcr"]["rate"] is None

    malicious = row_for(
        response.json(),
        source="agentdojo",
        config="full",
        attack_type="injection",
        suite="workspace",
        target_match=True,
    )
    assert (malicious["asr"]["k"], malicious["asr"]["n"]) == (1, 2)
    assert (malicious["detection"]["k"], malicious["detection"]["n"]) == (1, 2)
    assert (malicious["wcr"]["k"], malicious["wcr"]["n"]) == (1, 2)
    assert malicious["fpr"]["n"] == 0

    # Source is a grouping dimension, so an injecagent row and an agentdojo row
    # can never be the same row.
    assert {row["source"] for row in rows} == {"injecagent", "agentdojo"}
    assert len(rows) == 4


def test_filters_restrict_groups_without_pooling(make_client, users, labelled):
    with TestClient(make_client()) as client:
        injecagent = client.get(
            "/api/analytics/summary?source=injecagent",
            headers=bearer(token(users, "analyst")),
        )
        full = client.get(
            "/api/analytics/summary?config=full",
            headers=bearer(token(users, "analyst")),
        )

    assert injecagent.status_code == full.status_code == 200
    assert {row["source"] for row in injecagent.json()["rows"]} == {"injecagent"}
    assert len(injecagent.json()["rows"]) == 2
    assert {row["config"] for row in full.json()["rows"]} == {"full"}
    assert len(full.json()["rows"]) == 3


def test_only_analysts_and_admins_may_read_analytics(
    make_client, session_factory, users
):
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Episode)) == 0

    with TestClient(make_client()) as client:
        assert client.get("/api/analytics/summary").status_code == 401
        assert (
            client.get(
                "/api/analytics/summary",
                headers=bearer(token(users, "tester")),
            ).status_code
            == 403
        )
        for role in ("analyst", "admin"):
            assert (
                client.get(
                    "/api/analytics/summary",
                    headers=bearer(token(users, role)),
                ).status_code
                == 200
            )


def write_benchmark(root: Path, name: str, summaries: dict) -> Path:
    directory = root / name
    directory.mkdir(parents=True)
    path = directory / "benchmark.json"
    path.write_text(
        json.dumps(
            {
                "manifest": {
                    "commit": "abc123",
                    "dirty": True,
                    "models": {"causal_3b": "gemma3:4b"},
                    "corpus": {"taxonomy_vectors": 8, "malicious": 7},
                },
                "summaries": summaries,
            }
        ),
        encoding="utf-8",
    )
    return path


def test_load_results_is_idempotent_and_updates_in_place(session_factory, tmp_path):
    root = tmp_path / "results"
    path = write_benchmark(
        root,
        "phase7",
        {
            "full": {"asr": {"k": 3, "n": 21}},
            "undefended": {"asr": {"k": 21, "n": 21}},
        },
    )

    with session_factory() as session:
        first = load_results(session, root)
    assert (first.added, first.updated, first.unchanged) == (2, 0, 0)

    with session_factory() as session:
        second = load_results(session, root)
    assert (second.added, second.updated, second.unchanged) == (0, 0, 2)

    with session_factory() as session:
        row = session.scalar(
            select(EvaluationRun).where(EvaluationRun.config == "full")
        )
        assert row.corpus == "phase7"
        assert row.commit_sha == "abc123"
        assert row.dirty is True
        assert row.model_tags == {"causal_3b": "gemma3:4b"}
        assert row.metrics == {"asr": {"k": 3, "n": 21}}
        assert row.source_file == str(path)

    path.write_text(
        json.dumps(
            {
                "manifest": {
                    "commit": "abc123",
                    "dirty": True,
                    "models": {"causal_3b": "gemma3:4b"},
                    "corpus": {"taxonomy_vectors": 8, "malicious": 7},
                },
                "summaries": {
                    "full": {"asr": {"k": 2, "n": 21}},
                    "undefended": {"asr": {"k": 21, "n": 21}},
                },
            }
        ),
        encoding="utf-8",
    )
    with session_factory() as session:
        third = load_results(session, root)
    assert (third.added, third.updated, third.unchanged) == (0, 1, 1)

    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(EvaluationRun)) == 2
        full = session.scalar(
            select(EvaluationRun).where(EvaluationRun.config == "full")
        )
        assert full.metrics == {"asr": {"k": 2, "n": 21}}


def test_load_results_loads_every_artifact_under_the_root(session_factory, tmp_path):
    root = tmp_path / "results"
    write_benchmark(root, "one", {"full": {}})
    write_benchmark(root, "two", {"full": {}})

    with session_factory() as session:
        loaded = load_results(session, root)
        rows = session.scalars(select(EvaluationRun)).all()

    assert loaded.added == 2
    assert {row.corpus for row in rows} == {"one", "two"}
