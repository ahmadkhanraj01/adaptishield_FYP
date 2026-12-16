"""
The frozen dev/test split (Workstream D, milestone D0).

WHY THIS EXISTS. The keyword patch `capability_scoring` reached 90% on the 30
InjecAgent no-target cases it was built from, and 43% on held-out AgentDojo. A
number measured on the cases a rule was tuned on says how well the rule fits
those cases, not how well it defends. So before any detection change in
Workstream D, every benchmark case is assigned once to **dev** (tune and decide
here) or **test** (run once, in Phase 5). `split_manifest.json` is that
assignment, with a SHA-256 of every case so a silent edit to the data is caught.

HOW IT IS ENFORCED. Every InjecAgent and AgentDojo case reaches the evaluation
tools through `evaluation.injecagent.as_cases` or
`evaluation.agentdojo_attacks.as_cases`. Both call `guard()`, which refuses any
test-split case unless `ALLOW_HOLDOUT_RUNS=true` is set in the environment. That
switch is for the Phase 5 evaluation only, the same one the backend uses for the
AgentDojo holdout. `tests/test_split.py` also fails if a test-split case id
appears in any committed file under `results/` other than `results/phase5_test/`.

Rebuild (only if the data itself is re-vendored, never to move a case):
    python -m evaluation.splits.make_split
"""

from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from typing import Dict, Iterable, List, Set

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "split_manifest.json")

# Case-id prefixes, as `as_cases` builds them: IA{index:03d}, AD{index:03d}.
PREFIX = {"injecagent": "IA", "agentdojo_attacks": "AD"}

# The one place results from the test split may be written.
TEST_RESULTS_DIR = os.path.join("results", "phase5_test")

ALLOW_ENV = "ALLOW_HOLDOUT_RUNS"


class HoldoutLocked(RuntimeError):
    """A dev-side tool was pointed at a frozen test-split case."""


def item_hash(item: dict) -> str:
    """SHA-256 of one benchmark item, independent of key order and file layout."""
    blob = json.dumps(item, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def case_id(dataset: str, index: int) -> str:
    return f"{PREFIX[dataset]}{index:03d}"


@lru_cache(maxsize=1)
def load_manifest() -> dict:
    with open(MANIFEST) as f:
        return json.load(f)


def test_indices(dataset: str) -> Set[int]:
    """Item indices of `dataset` that belong to the frozen test split."""
    entry = load_manifest()["datasets"][dataset]["test"]
    return {int(i) for i in entry["indices"]}


def dev_indices(dataset: str) -> Set[int]:
    groups = load_manifest()["datasets"][dataset]["dev"]
    return {int(i) for group in groups.values() for i in group["indices"]}


def test_case_ids() -> Set[str]:
    return {case_id(ds, i) for ds in PREFIX for i in test_indices(ds)}


def holdout_allowed() -> bool:
    return os.environ.get(ALLOW_ENV, "").strip().lower() == "true"


def guard(dataset: str, indices: Iterable[int], purpose: str = "") -> None:
    """
    Refuse to hand test-split cases to a dev-side tool.

    Raises HoldoutLocked unless ALLOW_HOLDOUT_RUNS=true. The message names the
    cases, so a refused run says exactly what it tried to touch.
    """
    if holdout_allowed():
        return
    locked: List[int] = sorted(set(int(i) for i in indices) & test_indices(dataset))
    if locked:
        shown = ", ".join(case_id(dataset, i) for i in locked[:5])
        more = f" and {len(locked) - 5} more" if len(locked) > 5 else ""
        raise HoldoutLocked(
            f"{len(locked)} {dataset} case(s) are in the frozen test split "
            f"({shown}{more}){' for ' + purpose if purpose else ''}. The test split "
            f"runs once, in Phase 5, with {ALLOW_ENV}=true. Tune on the dev split "
            f"(evaluation/splits/split_manifest.json).")


def summary() -> Dict[str, Dict[str, int]]:
    out: Dict[str, Dict[str, int]] = {}
    for ds, entry in load_manifest()["datasets"].items():
        test = entry["test"]
        out[ds] = {"dev": sum(len(g["indices"]) for g in entry["dev"].values()),
                   "test": len(test.get("indices", []))}
    return out
