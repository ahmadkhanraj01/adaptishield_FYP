"""The SQLAlchemy models and schema.sql must describe the same database."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from sqlalchemy import CheckConstraint, UniqueConstraint, create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.db.models import (
    Approval,
    Attack,
    Base,
    Episode,
    EvaluationRun,
    Proposal,
    StageEvent,
    User,
)

ROOT = Path(__file__).resolve().parent.parent.parent
SCHEMA = ROOT / "backend" / "contracts" / "schema.sql"

TABLE_RE = re.compile(r"CREATE TABLE (\w+) \((.*?)\n\);", re.S)
COLUMN_RE = re.compile(r"^\s{4}([a-z_]+)\s+(.+)$", re.M)
INDEX_RE = re.compile(r"CREATE INDEX (\w+) ON (\w+) \(([^)]+)\);")
TABLE_UNIQUE_RE = re.compile(r"^\s{4}UNIQUE \((.+)\)", re.M)


def parse_schema() -> dict[str, dict[str, list[str] | set[tuple[str, ...]] | int]]:
    """Read the tables, columns, uniques, indexes and check counts from SQL."""
    text = SCHEMA.read_text()
    tables: dict[str, dict[str, list[str] | set[tuple[str, ...]] | int]] = {}

    for name, body in TABLE_RE.findall(text):
        columns: list[str] = []
        uniques: set[tuple[str, ...]] = set()
        checks = body.count("CHECK (")

        for match in COLUMN_RE.finditer(body):
            column, definition = match.groups()
            if column in {"CONSTRAINT", "UNIQUE", "PRIMARY", "CHECK", "FOREIGN"}:
                continue
            columns.append(column)
            if " UNIQUE" in definition:
                uniques.add((column,))

        for columns_text in TABLE_UNIQUE_RE.findall(body):
            uniques.add(tuple(part.strip() for part in columns_text.split(",")))

        tables[name] = {
            "columns": columns,
            "uniques": uniques,
            "checks": checks,
        }

    return tables


@pytest.fixture(scope="module")
def schema() -> dict[str, dict[str, list[str] | set[tuple[str, ...]] | int]]:
    return parse_schema()


def test_model_tables_and_columns_match_schema_sql(schema):
    assert set(Base.metadata.tables) == set(schema)

    for name, expected in schema.items():
        actual = list(Base.metadata.tables[name].columns.keys())
        assert actual == expected["columns"], name


def test_model_unique_constraints_match_schema_sql(schema):
    for name, expected in schema.items():
        actual = {
            tuple(column.name for column in constraint.columns)
            for constraint in Base.metadata.tables[name].constraints
            if isinstance(constraint, UniqueConstraint)
        }
        assert actual == expected["uniques"], name


def test_model_check_constraint_counts_match_schema_sql(schema):
    for name, expected in schema.items():
        actual = sum(
            isinstance(constraint, CheckConstraint)
            for constraint in Base.metadata.tables[name].constraints
        )
        assert actual == expected["checks"], name


def test_model_indexes_match_schema_sql(schema):
    text = SCHEMA.read_text()
    expected = {
        index: (table, [column.strip() for column in columns.split(",")])
        for index, table, columns in INDEX_RE.findall(text)
    }
    actual = {
        index.name: (
            index.table.name,
            [column.name for column in index.columns],
        )
        for table in Base.metadata.tables.values()
        for index in table.indexes
    }
    assert actual == expected


@pytest.fixture()
def engine():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        engine.dispose()


def make_user(session: Session) -> User:
    user = User(
        name="Admin",
        email="admin@example.com",
        role="admin",
        password_hash="hash",
    )
    session.add(user)
    session.flush()
    return user


def make_episode(
    session: Session, user: User, flush: bool = True, **overrides
) -> Episode:
    values = {
        "origin": "api",
        "config": "full",
        "action_source": "supplied",
        "session_id": "session-1",
        "tool_name": "read_email",
        "user_input": "Summarise my inbox",
        "tool_response": "Meeting moved to 3pm.",
        "proposed_action": "summarise_email",
        "created_by": user.id,
        "state": "completed",
        "final_status": "approved_direct",
        "tool_may_run": True,
    }
    values.update(overrides)
    episode = Episode(**values)
    session.add(episode)
    if flush:
        session.flush()
    return episode


def test_models_round_trip_on_sqlite(engine):
    with Session(engine) as session:
        user = make_user(session)
        episode = make_episode(session, user)
        session.add(
            StageEvent(
                episode_id=episode.id,
                seq=0,
                stage="received",
                verdict="pass",
                detail={"tool_name": "read_email"},
            )
        )
        proposal = Proposal(
            change={"ie_threshold": 2.0},
            source_file="proposed_update.json",
            source_hash="hash-1",
        )
        session.add(proposal)
        session.flush()
        approval = Approval(
            proposal_id=proposal.id,
            admin_id=user.id,
            decision="approved",
            reason="Looks good",
            evidence={"n_episodes": 10},
        )
        session.add(approval)
        session.add(
            EvaluationRun(
                corpus="injecagent",
                config="full",
                model_tags={"planner": "gemma3:4b"},
                commit_sha="abc123",
                metrics={"asr": 0.1},
            )
        )
        session.commit()

        assert approval.warnings == []
        assert session.get(StageEvent, 1).detail == {"tool_name": "read_email"}


def test_duplicate_stage_seq_is_rejected(engine):
    with Session(engine) as session:
        user = make_user(session)
        episode = make_episode(session, user)
        session.add_all(
            [
                StageEvent(
                    episode_id=episode.id, seq=0, stage="received", verdict="pass"
                ),
                StageEvent(
                    episode_id=episode.id, seq=0, stage="policy", verdict="block"
                ),
            ]
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_completed_episode_needs_a_verdict(engine):
    with Session(engine) as session:
        user = make_user(session)
        make_episode(session, user, final_status=None, flush=False)
        with pytest.raises(IntegrityError):
            session.commit()


def test_failed_episode_needs_an_error(engine):
    with Session(engine) as session:
        user = make_user(session)
        make_episode(
            session,
            user,
            state="failed",
            final_status=None,
            tool_may_run=None,
            flush=False,
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_approval_reason_cannot_be_blank(engine):
    with Session(engine) as session:
        user = make_user(session)
        proposal = Proposal(
            change={},
            source_file="proposed_update.json",
            source_hash="hash-2",
        )
        session.add(proposal)
        session.flush()
        session.add(
            Approval(
                proposal_id=proposal.id,
                admin_id=user.id,
                decision="approved",
                reason="   ",
                evidence={},
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_attack_unique_source_index(engine):
    with Session(engine) as session:
        session.add_all(
            [
                Attack(
                    source="injecagent",
                    source_index=1,
                    user_task="task",
                    injected_text="payload",
                ),
                Attack(
                    source="injecagent",
                    source_index=1,
                    user_task="task",
                    injected_text="payload",
                ),
            ]
        )
        with pytest.raises(IntegrityError):
            session.commit()
