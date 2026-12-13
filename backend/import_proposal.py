"""Import a Component 3D proposal into the governance queue.

    python -m backend.import_proposal evaluation/kaggle/proposed_update.json

The file is stored as a pending row. Nothing is applied: an Admin still has to
approve it through ``POST /api/proposals/{id}/decision``. Importing the same
bytes twice is a no-op, keyed by the SHA-256 of the file, so a proposal cannot
quietly enter the queue twice.

``mean_reward`` is the proposer's claim about itself. It is kept in its own
column for the claim/evidence comparison, and removed from the change document
so it is never mistaken for a measurement.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import Proposal
from backend.db.session import session_scope

REQUIRED_KEYS = ("old_ie_threshold", "new_ie_threshold")


def load_document(path: str | Path) -> tuple[dict, str]:
    """Read a proposal file and return the parsed document and its hash."""
    raw = Path(path).read_bytes()
    document = json.loads(raw)
    if not isinstance(document, dict):
        raise ValueError("the proposal must be a JSON object")
    missing = [key for key in REQUIRED_KEYS if key not in document]
    if missing:
        raise ValueError(f"the proposal is missing {', '.join(missing)}")
    return document, hashlib.sha256(raw).hexdigest()


def change_document(document: dict) -> dict:
    """The stored change: the proposal without the proposer's own reward."""
    return {key: value for key, value in document.items() if key != "mean_reward"}


def import_proposal(
    session: Session, path: str | Path
) -> tuple[Proposal, bool]:
    """Store a proposal once. Returns the row and whether it was created."""
    document, digest = load_document(path)

    existing = session.scalar(
        select(Proposal).where(Proposal.source_hash == digest)
    )
    if existing is not None:
        return existing, False

    claimed = document.get("mean_reward")
    row = Proposal(
        change=change_document(document),
        claimed_reward=None if claimed is None else float(claimed),
        status="pending",
        source_file=str(path),
        source_hash=digest,
    )
    session.add(row)
    session.commit()
    return row, True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Import a 3D proposal as a pending governance row."
    )
    parser.add_argument("path", help="path to proposed_update.json")
    args = parser.parse_args(argv)

    try:
        with session_scope() as session:
            row, created = import_proposal(session, args.path)
    except FileNotFoundError:
        print(f"[import] no proposal at {args.path}", file=sys.stderr)
        return 2
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"[import] not a usable proposal: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # database errors, without leaking internals
        print(f"[import] could not import the proposal: {exc}", file=sys.stderr)
        return 1

    if created:
        print(f"[import] imported {args.path} as proposal {row.id} (pending).")
    else:
        print(f"[import] {args.path} was already imported as proposal {row.id}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
