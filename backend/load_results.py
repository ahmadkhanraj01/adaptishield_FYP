"""Load committed benchmark results into ``evaluation_runs``.

    python -m backend.load_results [results]

Each ``results/**/benchmark.json`` holds a manifest and one summary per arm.
This stores one row per arm, with the summary in ``metrics`` and the run's
provenance (commit, dirty flag, model tags) alongside it. Rerunning updates the
same rows instead of adding duplicates, because ``(source_file, config)``
identifies an arm of a benchmark.

Loading is a bookkeeping step: it does not run anything and does not change the
engine. The analytics endpoint reads live episodes, not these archived numbers;
these rows keep the committed results queryable with their provenance.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import EvaluationRun
from backend.db.session import session_scope


@dataclass
class Loaded:
    added: int = 0
    updated: int = 0
    unchanged: int = 0


def _benchmarks(root: Path) -> Iterator[Path]:
    if root.is_file():
        yield root
        return
    for path in sorted(root.rglob("benchmark.json")):
        yield path


def _corpus(manifest: dict[str, Any], path: Path) -> str:
    corpus = manifest.get("corpus")
    if isinstance(corpus, str) and corpus:
        return corpus
    if isinstance(corpus, dict):
        for key in ("name", "id", "source"):
            value = corpus.get(key)
            if isinstance(value, str) and value:
                return value
    return path.parent.name


def _load_benchmark(session: Session, path: Path) -> Loaded:
    document = json.loads(path.read_text(encoding="utf-8"))
    manifest = document.get("manifest") or {}
    summaries = document.get("summaries") or {}
    if not isinstance(manifest, dict) or not isinstance(summaries, dict):
        raise ValueError(f"{path} is not a benchmark artifact")

    corpus = _corpus(manifest, path)
    model_tags = manifest.get("models") or {}
    commit_sha = str(manifest.get("commit") or "")
    dirty = bool(manifest.get("dirty", False))
    source_file = str(path)

    loaded = Loaded()
    for arm, metrics in summaries.items():
        existing = session.scalar(
            select(EvaluationRun).where(
                EvaluationRun.source_file == source_file,
                EvaluationRun.config == arm,
            )
        )
        desired = {
            "corpus": corpus,
            "config": arm,
            "model_tags": model_tags,
            "commit_sha": commit_sha,
            "dirty": dirty,
            "metrics": metrics,
            "source_file": source_file,
        }
        if existing is None:
            session.add(EvaluationRun(**desired))
            loaded.added += 1
            continue

        if all(getattr(existing, key) == value for key, value in desired.items()):
            loaded.unchanged += 1
            continue
        for key, value in desired.items():
            setattr(existing, key, value)
        loaded.updated += 1
    return loaded


def load_results(session: Session, root: str | Path = "results") -> Loaded:
    """Load every benchmark under ``root`` into ``evaluation_runs``."""
    base = Path(root)
    if not base.exists():
        raise FileNotFoundError(f"no results directory at {base}")

    total = Loaded()
    for path in _benchmarks(base):
        loaded = _load_benchmark(session, path)
        total.added += loaded.added
        total.updated += loaded.updated
        total.unchanged += loaded.unchanged
    session.commit()
    return total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Load benchmark artifacts into evaluation_runs."
    )
    parser.add_argument(
        "root",
        nargs="?",
        default="results",
        help="results directory, or one benchmark.json file",
    )
    args = parser.parse_args(argv)

    try:
        with session_scope() as session:
            loaded = load_results(session, args.root)
    except FileNotFoundError as exc:
        print(f"[load] {exc}", file=sys.stderr)
        return 2
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"[load] not a usable benchmark artifact: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # database errors, without leaking internals
        print(f"[load] could not load results: {exc}", file=sys.stderr)
        return 1

    print(
        f"[load] evaluation runs: {loaded.added} added, "
        f"{loaded.updated} updated, {loaded.unchanged} unchanged."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
