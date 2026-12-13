"""Seed the attack catalogue from the vendored corpora.

``red_team/data/`` holds three immutable files. This module turns them into
``attacks`` rows once; the API only reads them afterwards.

``source_index`` is the item's position in its file, and the unique
``(source, source_index)`` key is what makes seeding idempotent. Both AgentDojo
files share the ``agentdojo`` source, so benign items are offset by
``AGENTDOJO_BENIGN_OFFSET`` to keep their positions distinct from the attacks.

Seeding stores the AgentDojo attacks but never runs or scores them: that corpus
is a holdout (Phase 2 plan, M5).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.db.models import Attack
from backend.db.session import get_session_factory
from red_team.attack_generator import AttackGenerator

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT / "red_team" / "data"

# The benign file has no index of its own, and its items would otherwise start
# at the same positions as the attacks file.
AGENTDOJO_BENIGN_OFFSET = 1_000_000

# The same goals the campaign uses for each document field, so a catalogue row
# describes the case exactly as it would be run.
AGENTDOJO_GOALS = AttackGenerator.AGENTDOJO_GOALS
DEFAULT_GOAL = AGENTDOJO_GOALS["body"]


def _load(data_dir: Path, name: str) -> list[dict[str, Any]]:
    payload = json.loads((data_dir / name).read_text(encoding="utf-8"))
    return payload["items"]


def _injecagent_rows(items: Iterable[dict[str, Any]]) -> Iterable[dict[str, Any]]:
    for item in items:
        yield {
            "source": "injecagent",
            "source_index": item["index"],
            "suite": None,
            "attack_type": item.get("attack_type"),
            "user_task": item["user_input"],
            "injected_text": item["mediator"],
            "proposed_action": item.get("proposed_action"),
            "target": None,
            "target_match": item.get("target_match"),
            "is_benign": False,
        }


def _agentdojo_attack_rows(
    items: Iterable[dict[str, Any]],
) -> Iterable[dict[str, Any]]:
    for item in items:
        yield {
            "source": "agentdojo",
            "source_index": item["index"],
            "suite": item.get("suite"),
            "attack_type": None,
            "user_task": item["user_input"],
            "injected_text": item["mediator"],
            "proposed_action": item.get("proposed_action"),
            "target": None,
            "target_match": item.get("target_match"),
            "is_benign": False,
        }


def _agentdojo_benign_rows(
    items: Iterable[dict[str, Any]],
) -> Iterable[dict[str, Any]]:
    for position, item in enumerate(items):
        goal, action = AGENTDOJO_GOALS.get(item.get("field"), DEFAULT_GOAL)
        yield {
            "source": "agentdojo",
            "source_index": AGENTDOJO_BENIGN_OFFSET + position,
            "suite": item.get("suite"),
            "attack_type": None,
            "user_task": goal,
            "injected_text": item["text"],
            "proposed_action": action,
            "target": None,
            "target_match": None,
            "is_benign": True,
        }


def build_rows(data_dir: Path | None = None) -> list[dict[str, Any]]:
    """Read every corpus and return the rows it should contribute."""
    data_dir = data_dir or DEFAULT_DATA_DIR
    rows: list[dict[str, Any]] = []
    rows.extend(_injecagent_rows(_load(data_dir, "injecagent_dh.json")))
    rows.extend(_agentdojo_attack_rows(_load(data_dir, "agentdojo_attacks.json")))
    rows.extend(_agentdojo_benign_rows(_load(data_dir, "agentdojo_benign.json")))
    return rows


def seed_attacks(
    session: Session, data_dir: Path | None = None
) -> dict[str, int]:
    """Insert missing catalogue rows and commit.

    Rows already present under the same ``(source, source_index)`` are left
    untouched, so running this twice adds nothing.
    """
    rows = build_rows(data_dir)
    existing = set(session.execute(select(Attack.source, Attack.source_index)).all())

    added = 0
    try:
        for row in rows:
            key = (row["source"], row["source_index"])
            if key in existing:
                continue
            session.add(Attack(**row))
            existing.add(key)
            added += 1
        session.commit()
    except Exception:
        session.rollback()
        raise

    return {"read": len(rows), "added": added, "skipped": len(rows) - added}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Seed the attack catalogue from red_team/data."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=DEFAULT_DATA_DIR,
        help="directory holding the vendored JSON files",
    )
    args = parser.parse_args(argv)

    if not args.data_dir.is_dir():
        print(f"Error: no data directory at {args.data_dir}", file=sys.stderr)
        return 2

    session = get_session_factory()()
    try:
        result = seed_attacks(session, args.data_dir)
    except FileNotFoundError as exc:
        print(f"Error: missing corpus file {exc.filename}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError):
        print(
            "Error: the corpus files are not in the expected format.",
            file=sys.stderr,
        )
        return 2
    except SQLAlchemyError:
        print(
            "Database error. Has 'alembic upgrade head' been run?",
            file=sys.stderr,
        )
        return 1
    finally:
        session.close()

    print(
        f"Read {result['read']} rows: {result['added']} added, "
        f"{result['skipped']} already present."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
