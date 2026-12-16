"""PostgreSQL-only checks: Alembic round trip and append-only approvals.

These run only when a disposable PostgreSQL server is configured, either with
ADAPTISHIELD_TEST_POSTGRES_URL or DATABASE_URL. The test creates its own
database, so it never upgrades or drops the database named in the URL.
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import DBAPIError

ROOT = Path(__file__).resolve().parent.parent.parent

pytestmark = pytest.mark.postgresql


def _postgres_url() -> str:
    url = os.environ.get("ADAPTISHIELD_TEST_POSTGRES_URL") or os.environ.get(
        "DATABASE_URL", ""
    )
    if not url.startswith("postgresql"):
        pytest.skip(
            "set ADAPTISHIELD_TEST_POSTGRES_URL or DATABASE_URL to PostgreSQL"
        )
    return url


def _alembic_config() -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option(
        "script_location", str(ROOT / "backend" / "migrations")
    )
    return config


def test_alembic_round_trip_and_append_only_approvals(monkeypatch):
    server_url = make_url(_postgres_url())
    database = f"adaptishield_test_{uuid.uuid4().hex[:12]}"

    maintenance = create_engine(server_url, isolation_level="AUTOCOMMIT")
    try:
        with maintenance.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{database}"'))
    except DBAPIError as exc:
        pytest.skip(f"cannot create a temporary database: {exc.orig}")
    finally:
        maintenance.dispose()

    test_url = server_url.set(database=database)
    monkeypatch.setenv(
        "DATABASE_URL", test_url.render_as_string(hide_password=False)
    )
    config = _alembic_config()
    engine = create_engine(test_url)

    try:
        command.upgrade(config, "head")

        try:
            with engine.begin() as connection:
                admin_id = connection.execute(
                    text(
                        "INSERT INTO users (name, email, role, password_hash) "
                        "VALUES ('Admin', 'admin@example.com', 'admin', 'hash') "
                        "RETURNING id"
                    )
                ).scalar_one()
                proposal_id = connection.execute(
                    text(
                        "INSERT INTO proposals "
                        "(change, source_file, source_hash) "
                        "VALUES ('{}'::jsonb, 'proposed_update.json', 'hash-1') "
                        "RETURNING id"
                    )
                ).scalar_one()
                approval_id = connection.execute(
                    text(
                        "INSERT INTO approvals "
                        "(proposal_id, admin_id, decision, reason, evidence) "
                        "VALUES (:proposal_id, :admin_id, 'approved', "
                        "'Looks good', '{}'::jsonb) RETURNING id"
                    ),
                    {"proposal_id": proposal_id, "admin_id": admin_id},
                ).scalar_one()

            for statement in (
                "UPDATE approvals SET reason = 'changed' WHERE id = :id",
                "DELETE FROM approvals WHERE id = :id",
            ):
                with pytest.raises(DBAPIError) as raised:
                    with engine.begin() as connection:
                        connection.execute(
                            text(statement), {"id": approval_id}
                        )
                assert "append-only" in str(raised.value)

            with pytest.raises(DBAPIError) as raised:
                with engine.begin() as connection:
                    connection.execute(text("TRUNCATE approvals"))
            assert "append-only" in str(raised.value)

            with engine.connect() as connection:
                assert (
                    connection.execute(
                        text("SELECT count(*) FROM approvals")
                    ).scalar_one()
                    == 1
                )
        finally:
            command.downgrade(config, "base")

        with engine.connect() as connection:
            assert (
                connection.execute(
                    text("SELECT to_regclass('public.users')")
                ).scalar_one()
                is None
            )
    finally:
        engine.dispose()
        cleanup = create_engine(server_url, isolation_level="AUTOCOMMIT")
        try:
            with cleanup.connect() as connection:
                connection.execute(
                    text(f'DROP DATABASE IF EXISTS "{database}" WITH (FORCE)')
                )
        finally:
            cleanup.dispose()
