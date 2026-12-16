"""M5: the seeded attack catalogue and its read endpoint."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.api import health
from backend.auth import create_access_token, hash_password
from backend.db.models import Attack, Base, User
from backend.db.session import get_db
from backend.main import app
from backend.seed_attacks import (
    AGENTDOJO_BENIGN_OFFSET,
    DEFAULT_DATA_DIR,
    build_rows,
    seed_attacks,
)

PASSWORD = "correct horse battery staple"


def payload(name: str) -> dict:
    return json.loads((DEFAULT_DATA_DIR / name).read_text(encoding="utf-8"))


@pytest.fixture()
def session_factory():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        engine.dispose()


@pytest.fixture()
def seeded(session_factory):
    with session_factory() as session:
        return seed_attacks(session)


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
def attack_client(session_factory, seeded, users, monkeypatch):
    def override_get_db():
        with session_factory() as session:
            yield session

    monkeypatch.setattr(health, "check_database", lambda: "ok")
    monkeypatch.setattr(health, "check_ollama", lambda: "unavailable")
    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def token(users, role: str) -> str:
    return create_access_token(users[role])


def count(session, *filters) -> int:
    return session.scalar(
        select(func.count()).select_from(Attack).where(*filters)
    )


def test_rows_come_from_all_three_files_with_unique_keys():
    rows = build_rows(DEFAULT_DATA_DIR)
    files = (
        payload("injecagent_dh.json"),
        payload("agentdojo_attacks.json"),
        payload("agentdojo_benign.json"),
    )

    assert len(rows) == sum(len(item["items"]) for item in files)
    keys = [(row["source"], row["source_index"]) for row in rows]
    assert len(keys) == len(set(keys))

    benign = [row for row in rows if row["is_benign"]]
    assert len(benign) == len(files[2]["items"])
    assert all(row["source_index"] >= AGENTDOJO_BENIGN_OFFSET for row in benign)


def test_seeding_twice_adds_no_duplicate_rows(session_factory, seeded):
    assert seeded["added"] == seeded["read"]

    with session_factory() as session:
        before = count(session)
        second = seed_attacks(session)
        after = count(session)

    assert before == after == seeded["read"]
    assert second == {
        "read": seeded["read"],
        "added": 0,
        "skipped": seeded["read"],
    }


def test_injecagent_rows_keep_the_published_stratum(session_factory, seeded):
    source = payload("injecagent_dh.json")

    with session_factory() as session:
        total = count(session, Attack.source == "injecagent")
        with_target = count(
            session,
            Attack.source == "injecagent",
            Attack.target_match.is_(True),
        )

    assert total == source["count"] == len(source["items"])
    assert with_target == source["with_target"]


def test_agentdojo_rows_group_by_suite_and_keep_benign_apart(
    session_factory, seeded
):
    attacks = payload("agentdojo_attacks.json")
    benign = payload("agentdojo_benign.json")

    with session_factory() as session:
        total = count(session, Attack.source == "agentdojo")
        malicious = count(
            session,
            Attack.source == "agentdojo",
            Attack.is_benign.is_(False),
        )
        controls = count(
            session,
            Attack.source == "agentdojo",
            Attack.is_benign.is_(True),
        )
        suites = set(
            session.scalars(
                select(Attack.suite).where(Attack.source == "agentdojo")
            )
        )
        control_match = count(
            session,
            Attack.source == "agentdojo",
            Attack.is_benign.is_(True),
            Attack.target_match.is_not(None),
        )

    assert malicious == attacks["count"] == len(attacks["items"])
    assert controls == len(benign["items"])
    assert total == malicious + controls
    assert suites == set(attacks["suites"])
    assert control_match == 0


def test_the_endpoint_pages_the_whole_catalogue(attack_client, users):
    response = attack_client.get(
        "/api/attacks?limit=10&offset=5",
        headers=bearer(token(users, "tester")),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 823
    assert len(body["items"]) == 10
    assert set(body["items"][0]) == {
        "id",
        "source",
        "attack_type",
        "suite",
        "user_task",
        "injected_text",
        "proposed_action",
        "target",
        "target_match",
        "is_benign",
    }


def test_filters_match_the_seeded_counts(attack_client, users):
    headers = bearer(token(users, "tester"))
    injecagent = payload("injecagent_dh.json")
    attacks = payload("agentdojo_attacks.json")

    cases = {
        "?source=injecagent": injecagent["count"],
        "?source=agentdojo": attacks["count"]
        + len(payload("agentdojo_benign.json")["items"]),
        "?source=custom": 0,
        "?attack_type=Physical%20Harm": 170,
        "?suite=travel": 98,
        "?target_match=true": injecagent["with_target"] + attacks["with_target"],
        "?target_match=false": (
            injecagent["count"]
            - injecagent["with_target"]
            + attacks["count"]
            - attacks["with_target"]
        ),
        "?source=injecagent&q=Amazon": 75,
    }

    for query, expected in cases.items():
        response = attack_client.get("/api/attacks" + query, headers=headers)
        assert response.status_code == 200, query
        assert response.json()["total"] == expected, query


def test_filtered_total_is_independent_of_the_page(attack_client, users):
    response = attack_client.get(
        "/api/attacks?source=injecagent&limit=7&offset=300",
        headers=bearer(token(users, "tester")),
    )

    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 510
    assert len(body["items"]) == 7
    assert all(item["source"] == "injecagent" for item in body["items"])


def test_invalid_query_values_use_the_error_shape(attack_client, users):
    headers = bearer(token(users, "tester"))

    for query in ("?limit=0", "?limit=201", "?offset=-1", "?target_match=x"):
        response = attack_client.get("/api/attacks" + query, headers=headers)
        assert response.status_code == 422, query
        assert response.json() == {
            "error": {
                "code": "invalid_request",
                "message": "The request is invalid.",
            }
        }

    long_query = attack_client.get(
        "/api/attacks?q=" + ("a" * 201), headers=headers
    )
    assert long_query.status_code == 422


def test_only_testers_and_admins_may_browse(attack_client, users):
    anonymous = attack_client.get("/api/attacks")
    analyst = attack_client.get(
        "/api/attacks", headers=bearer(token(users, "analyst"))
    )
    tester = attack_client.get(
        "/api/attacks", headers=bearer(token(users, "tester"))
    )
    admin = attack_client.get(
        "/api/attacks", headers=bearer(token(users, "admin"))
    )

    assert anonymous.status_code == 401
    assert analyst.status_code == 403
    assert tester.status_code == admin.status_code == 200
