"""M7: the Layer 5 human gate over HTTP and the live policy endpoint.

Evidence is recomputed from the real labelled batch, exactly as the CLI does;
Ollama is never called. The pipelines are fakes with real policy objects, so an
approval can be asserted without building or running the whole engine.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api import health
from backend.auth import create_access_token, hash_password
from backend.db.models import Approval, Base, Proposal, User
from backend.db.session import get_db
from backend.import_proposal import import_proposal
from backend.main import create_app
from backend.services.engine import EngineService
from backend.services import governance
from backend.settings import Settings
from layer2.security_sublayer.policy_engine import PolicyEngine

PASSWORD = "correct horse battery staple"
ROOT = Path(__file__).resolve().parent.parent.parent
# Frozen copies of two Kaggle trainer outputs: the proposal and the 188-episode
# batch it was trained on. The live files under evaluation/kaggle/ are generated
# and git-ignored, so CI would not have them.
DEFAULT_PROPOSAL = ROOT / "tests" / "fixtures" / "proposed_update.json"
EPISODES = ROOT / "tests" / "fixtures" / "episodes.jsonl"
RECOMPUTED_REWARD = 0.8436170212765958


class FakeCausal:
    def __init__(self, threshold: float = 0.5) -> None:
        self.ie_threshold = threshold
        self.ie_resolution = 0.5


class FakePipeline:
    def __init__(self) -> None:
        self.policy_engine = PolicyEngine()
        self.causal_analyzer = FakeCausal()


def eventually(check: Callable[[], bool], timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.05)
    return False


@pytest.fixture(autouse=True)
def frozen_episodes(monkeypatch):
    """Recompute evidence from the committed batch, not the git-ignored one."""
    monkeypatch.setattr(governance, "DEFAULT_EPISODES", EPISODES)


@pytest.fixture()
def session_factory(tmp_path):
    engine = create_engine(
        f"sqlite+pysqlite:///{tmp_path / 'governance.db'}",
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


def make_service(session_factory) -> tuple[EngineService, dict[str, FakePipeline]]:
    settings = Settings()
    service = EngineService(settings, session_factory, servers=[])
    fakes = {
        name: FakePipeline() for name in ("undefended", "spotlighting", "full")
    }
    for name, pipeline in fakes.items():
        service.use_pipeline(name, pipeline)
    return service, fakes


@pytest.fixture()
def make_client(session_factory, users, monkeypatch):
    def build(service: EngineService | None = None):
        service = service or make_service(session_factory)[0]
        app = create_app(service.settings, engine_service=service)

        def override_get_db():
            with session_factory() as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db
        monkeypatch.setattr(health, "check_database", lambda: "ok")
        monkeypatch.setattr(health, "check_ollama", lambda: "unavailable")
        return app, service

    yield build


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def token(users, role: str) -> str:
    return create_access_token(users[role])


def write_proposal(tmp_path: Path, **overrides) -> Path:
    document = json.loads(DEFAULT_PROPOSAL.read_text(encoding="utf-8"))
    document.update(overrides)
    path = tmp_path / "proposal.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def import_row(session_factory, path: Path) -> tuple:
    with session_factory() as session:
        row, created = import_proposal(session, path)
        return row.id, created


def applyable(tmp_path: Path) -> Path:
    """The sample proposal with a visible, observable change."""
    return write_proposal(
        tmp_path,
        mean_reward=0.99,
        new_blocked_patterns=["exfiltrate now"],
        new_high_impact_tools=["wire_transfer"],
    )


def test_import_is_idempotent_and_keeps_the_claim_out_of_the_change(
    session_factory, tmp_path
):
    path = write_proposal(tmp_path)
    first_id, created = import_row(session_factory, path)
    second_id, created_again = import_row(session_factory, path)

    assert created is True
    assert created_again is False
    assert second_id == first_id

    with session_factory() as session:
        row = session.get(Proposal, first_id)
        assert row.status == "pending"
        assert "mean_reward" not in row.change
        assert row.claimed_reward == pytest.approx(0.8436170212765958)
        assert len(row.source_hash) == 64
        assert row.source_file == str(path)


def test_detail_recomputes_the_reward_instead_of_echoing_the_claim(
    make_client, session_factory, users, tmp_path
):
    path = applyable(tmp_path)
    proposal_id, _ = import_row(session_factory, path)
    app, _ = make_client()

    with TestClient(app) as client:
        response = client.get(
            f"/api/proposals/{proposal_id}",
            headers=bearer(token(users, "admin")),
        )

    assert response.status_code == 200
    body = response.json()
    evidence = body["evidence"]
    assert evidence["claim_matches"] is False
    assert "claimed_reward" not in evidence
    assert evidence["n_episodes"] == 188
    assert evidence["reward_proposed"] == pytest.approx(
        RECOMPUTED_REWARD, abs=1e-9
    )
    assert evidence["reward_incumbent"] == pytest.approx(
        RECOMPUTED_REWARD, abs=1e-9
    )
    assert any(w.startswith("CLAIM MISMATCH") for w in body["warnings"])
    assert body["recommendation"].startswith("REJECT")
    assert body["decision"] is None


def test_missing_or_blank_reason_is_422(
    make_client, session_factory, users, tmp_path
):
    proposal_id, _ = import_row(session_factory, applyable(tmp_path))
    app, _ = make_client()

    with TestClient(app) as client:
        no_reason = client.post(
            f"/api/proposals/{proposal_id}/decision",
            json={"decision": "approved"},
            headers=bearer(token(users, "admin")),
        )
        blank = client.post(
            f"/api/proposals/{proposal_id}/decision",
            json={"decision": "approved", "reason": "   "},
            headers=bearer(token(users, "admin")),
        )
        detail = client.get(
            f"/api/proposals/{proposal_id}",
            headers=bearer(token(users, "admin")),
        )

    assert no_reason.status_code == 422
    assert blank.status_code == 422
    assert detail.json()["status"] == "pending"


def test_the_second_decision_is_409_and_the_first_is_recorded(
    make_client, session_factory, users, tmp_path
):
    proposal_id, _ = import_row(session_factory, applyable(tmp_path))
    app, _ = make_client()

    with TestClient(app) as client:
        first = client.post(
            f"/api/proposals/{proposal_id}/decision",
            json={"decision": "rejected", "reason": "no measured benefit"},
            headers=bearer(token(users, "admin")),
        )
        second = client.post(
            f"/api/proposals/{proposal_id}/decision",
            json={"decision": "approved", "reason": "changed my mind"},
            headers=bearer(token(users, "admin")),
        )
        detail = client.get(
            f"/api/proposals/{proposal_id}",
            headers=bearer(token(users, "admin")),
        )

    assert first.status_code == 201
    body = first.json()
    assert body["decision"] == "rejected"
    assert body["reason"] == "no measured benefit"
    assert body["admin_name"] == "Admin"
    assert body["proposal_id"] == str(proposal_id)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "conflict"

    assert detail.json()["status"] == "rejected"
    assert detail.json()["decision"]["decision"] == "rejected"


def test_only_admins_may_read_or_decide(
    make_client, session_factory, users, tmp_path
):
    proposal_id, _ = import_row(session_factory, applyable(tmp_path))
    app, _ = make_client()
    decision = {"decision": "approved", "reason": "looks fine"}

    with TestClient(app) as client:
        for role in ("tester", "analyst"):
            listing = client.get(
                "/api/proposals", headers=bearer(token(users, role))
            )
            detail = client.get(
                f"/api/proposals/{proposal_id}",
                headers=bearer(token(users, role)),
            )
            decide = client.post(
                f"/api/proposals/{proposal_id}/decision",
                json=decision,
                headers=bearer(token(users, role)),
            )
            assert listing.status_code == 403
            assert detail.status_code == 403
            assert decide.status_code == 403

        anonymous = client.get("/api/proposals")
        assert anonymous.status_code == 401
        assert client.get(
            "/api/proposals", headers=bearer(token(users, "admin"))
        ).status_code == 200


def test_approval_applies_to_every_pipeline_and_survives_a_restart(
    make_client, session_factory, users, tmp_path
):
    proposal_id, _ = import_row(session_factory, applyable(tmp_path))
    service, fakes = make_service(session_factory)
    app, _ = make_client(service)

    with TestClient(app) as client:
        response = client.post(
            f"/api/proposals/{proposal_id}/decision",
            json={"decision": "approved", "reason": "reviewed the evidence"},
            headers=bearer(token(users, "admin")),
        )
        assert response.status_code == 201

        def applied(pipelines) -> bool:
            return all(
                "exfiltrate now" in pipeline.policy_engine.blocked_patterns
                and "wire_transfer" in pipeline.policy_engine.high_impact_tools
                for pipeline in pipelines.values()
            )

        assert eventually(lambda: applied(fakes))

    # A new process loads the approved row at startup and replays it.
    restarted, restarted_fakes = make_service(session_factory)
    with TestClient(create_app(restarted.settings, engine_service=restarted)):
        pass
    assert applied(restarted_fakes)


def test_policy_endpoint_reports_the_live_full_pipeline(
    make_client, session_factory, users, tmp_path
):
    proposal_id, _ = import_row(session_factory, applyable(tmp_path))
    service, fakes = make_service(session_factory)
    app, _ = make_client(service)

    with TestClient(app) as client:
        client.post(
            f"/api/proposals/{proposal_id}/decision",
            json={"decision": "approved", "reason": "reviewed"},
            headers=bearer(token(users, "admin")),
        )
        assert eventually(
            lambda: "exfiltrate now"
            in fakes["full"].policy_engine.blocked_patterns
        )

        response = client.get(
            "/api/policy", headers=bearer(token(users, "analyst"))
        )
        refused = client.get(
            "/api/policy", headers=bearer(token(users, "tester"))
        )

    assert response.status_code == 200
    body = response.json()
    assert "exfiltrate now" in body["blocked_patterns"]
    assert "wire_transfer" in body["high_impact_tools"]
    assert body["high_impact_tools"] == sorted(body["high_impact_tools"])
    assert body["ie_threshold"] == pytest.approx(0.5)
    assert refused.status_code == 403


def test_list_is_newest_first_and_filters_by_status(
    make_client, session_factory, users, tmp_path
):
    older_path = write_proposal(tmp_path, new_high_impact_tools=["wire_transfer"])
    newer_path = tmp_path / "newer.json"
    newer_path.write_text(
        json.dumps(
            {
                **json.loads(older_path.read_text(encoding="utf-8")),
                "new_blocked_patterns": ["exfiltrate now"],
            }
        ),
        encoding="utf-8",
    )
    older_id, _ = import_row(session_factory, older_path)
    newer_id, _ = import_row(session_factory, newer_path)

    with session_factory() as session:
        base = datetime(2026, 1, 1, tzinfo=timezone.utc)
        session.get(Proposal, older_id).created_at = base
        session.get(Proposal, newer_id).created_at = base + timedelta(minutes=1)
        session.commit()

    app, _ = make_client()
    with TestClient(app) as client:
        listing = client.get(
            "/api/proposals", headers=bearer(token(users, "admin"))
        )
        pending = client.get(
            "/api/proposals?status=pending",
            headers=bearer(token(users, "admin")),
        )

    assert [row["id"] for row in listing.json()] == [str(newer_id), str(older_id)]
    assert len(pending.json()) == 2


def test_approved_proposals_are_reapplied_in_decision_order(
    make_client, session_factory, users
):
    with session_factory() as session:
        admin = session.get(User, users["admin"].id)
        first = Proposal(
            change={
                "old_ie_threshold": 0.5,
                "new_ie_threshold": 1.0,
                "new_blocked_patterns": [],
                "new_high_impact_tools": [],
            },
            claimed_reward=None,
            status="approved",
            source_file="first.json",
            source_hash="first",
        )
        second = Proposal(
            change={
                "old_ie_threshold": 0.5,
                "new_ie_threshold": 1.5,
                "new_blocked_patterns": [],
                "new_high_impact_tools": [],
            },
            claimed_reward=None,
            status="approved",
            source_file="second.json",
            source_hash="second",
        )
        session.add_all([first, second])
        session.commit()
        base = datetime(2026, 2, 1, tzinfo=timezone.utc)
        session.add_all(
            [
                Approval(
                    proposal_id=second.id,
                    admin_id=admin.id,
                    decision="approved",
                    reason="later",
                    evidence={},
                    warnings=[],
                    decided_at=base + timedelta(minutes=1),
                ),
                Approval(
                    proposal_id=first.id,
                    admin_id=admin.id,
                    decision="approved",
                    reason="earlier",
                    evidence={},
                    warnings=[],
                    decided_at=base,
                ),
            ]
        )
        session.commit()

    service, fakes = make_service(session_factory)
    with TestClient(create_app(service.settings, engine_service=service)):
        pass

    # The later proposal must win: applied 1.0 then 1.5, not the reverse.
    for pipeline in fakes.values():
        assert pipeline.causal_analyzer.ie_threshold == pytest.approx(1.5)
