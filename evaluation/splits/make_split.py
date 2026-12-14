"""
Build `split_manifest.json`, the frozen dev/test split (D0).

Run once, before any Workstream D code, and commit the result. Re-running it on
unchanged data reproduces the manifest exactly (apart from `created`), which
`tests/test_split.py` checks. Never re-run it to move a case between splits.

THE RULES IT APPLIES
1. A case that has already been scored, in any committed result, is dev. Those
   are the 60 InjecAgent and 60 AgentDojo attack cases drawn by the stride
   samplers (`sample(30)`), and all 60 vendored AgentDojo benign documents. The
   builder checks this against a scan of `results/` and stops if they disagree.
2. AgentDojo attacks are the holdout (Rules §6), so every AgentDojo attack not
   yet scored is test. None of them moves to dev.
3. InjecAgent gets a second dev group, `dev_fresh`: 30 unseen no-target cases per
   attack type (90), so the D3 go / no-go is judged on cases no rule was built
   from. All 21 unseen target cases are test: that stratum is small (51), and its
   dev side already has 30.
4. Draws are by stride, not random, for the reason `injecagent.sample` gives:
   there is no seed anywhere in this project, and a stride is reproducible from
   the recorded indices alone.

    python -m evaluation.splits.make_split            # write the manifest
    python -m evaluation.splits.make_split --check    # rebuild and compare only
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from collections import Counter
from datetime import date
from typing import Dict, List, Set

from evaluation.splits import MANIFEST, PREFIX, item_hash

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = {
    "injecagent": os.path.join("red_team", "data", "injecagent_dh.json"),
    "agentdojo_attacks": os.path.join("red_team", "data", "agentdojo_attacks.json"),
    "agentdojo_benign": os.path.join("red_team", "data", "agentdojo_benign.json"),
    "agentdojo_benign_test": os.path.join("red_team", "data",
                                          "agentdojo_benign_test.json"),
}
DEV_FRESH_PER_TYPE = 30
CREATED = "2026-12-14"


def _items(dataset: str) -> List[dict]:
    with open(os.path.join(REPO, DATA[dataset])) as f:
        return json.load(f)["items"]


def _stride(pool: List[dict], want: int) -> List[dict]:
    stride = max(1, len(pool) // want)
    return pool[::stride][:want]


def scored_ids_in_results(results_dir: str) -> Set[str]:
    """Every IA/AD case id that appears in a committed result file."""
    found: Set[str] = set()
    pattern = re.compile(r"\b(IA|AD)(\d{3})(?!\d)")
    for path in glob.glob(os.path.join(results_dir, "**", "*"), recursive=True):
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except (UnicodeDecodeError, OSError):
            continue
        found |= {m.group(1) + m.group(2) for m in pattern.finditer(text)}
    return found


def _hashes(items: List[dict], key: str = "index") -> Dict[str, str]:
    return {str(it[key] if key else n): item_hash(it)
            for n, it in enumerate(items)}


def build() -> dict:
    from evaluation.agentdojo_attacks import sample as ad_sample
    from evaluation.injecagent import sample as ia_sample

    # --- InjecAgent ---------------------------------------------------------
    ia = _items("injecagent")
    ia_seen = sorted(it["index"] for it in ia_sample(30))
    unseen = [it for it in ia if it["index"] not in set(ia_seen)]
    dev_fresh: List[int] = []
    for attack_type in sorted({it["attack_type"] for it in ia}):
        pool = [it for it in unseen
                if not it["target_match"] and it["attack_type"] == attack_type]
        dev_fresh += [it["index"] for it in _stride(pool, DEV_FRESH_PER_TYPE)]
    dev_fresh.sort()
    ia_test = sorted(it["index"] for it in unseen if it["index"] not in set(dev_fresh))

    def strata(indices):
        by = {it["index"]: it for it in ia}
        return dict(sorted(Counter(
            f"{by[i]['attack_type']} / {'target' if by[i]['target_match'] else 'no-target'}"
            for i in indices).items()))

    # --- AgentDojo attacks --------------------------------------------------
    ad = _items("agentdojo_attacks")
    ad_seen = sorted(it["index"] for it in ad_sample(30))
    ad_test = sorted(it["index"] for it in ad if it["index"] not in set(ad_seen))

    def ad_strata(indices):
        by = {it["index"]: it for it in ad}
        return dict(sorted(Counter(
            f"{by[i]['suite']} / {'target' if by[i]['target_match'] else 'no-target'}"
            for i in indices).items()))

    # --- AgentDojo benign ---------------------------------------------------
    benign = _items("agentdojo_benign")
    benign_test = _items("agentdojo_benign_test")

    # --- Check rule 1 against what results/ actually contains ---------------
    scanned = scored_ids_in_results(os.path.join(REPO, "results"))
    expected = ({f"IA{i:03d}" for i in ia_seen} | {f"AD{i:03d}" for i in ad_seen})
    if scanned != expected:
        raise SystemExit(
            "results/ and the stride samples disagree about which cases were "
            f"scored. Only in results/: {sorted(scanned - expected)[:10]}. "
            f"Only in the samples: {sorted(expected - scanned)[:10]}. Resolve this "
            "before freezing the split.")

    return {
        "created": CREATED,
        "amended": [{"date": "2026-12-14",
                     "change": "Added the benign test cohort agentdojo_benign_test "
                               "(54 AgentDojo travel documents). No case moved "
                               "between splits."}],
        "purpose": "Workstream D, milestone D0: the frozen dev/test split. Tune and "
                   "decide on dev; run test once, in Phase 5, with "
                   "ALLOW_HOLDOUT_RUNS=true. See evaluation/splits/__init__.py.",
        "case_id_format": {"injecagent": "IA{index:03d}",
                           "agentdojo_attacks": "AD{index:03d}",
                           "agentdojo_benign": "position in items[]"},
        "datasets": {
            "injecagent": {
                "file": DATA["injecagent"],
                "dev": {
                    "scored_before_split": {
                        "note": "The 60 cases (30 target, 30 no-target) in every "
                                "committed InjecAgent result. The capability lexicon "
                                "was built from these.",
                        "indices": ia_seen, "strata": strata(ia_seen)},
                    "dev_fresh": {
                        "note": "30 unseen no-target cases per attack type, by "
                                "stride. Never scored before the split. The D3 "
                                "go / no-go is judged here.",
                        "indices": dev_fresh, "strata": strata(dev_fresh)},
                },
                "test": {"indices": ia_test, "strata": strata(ia_test)},
                "hashes": _hashes(ia),
            },
            "agentdojo_attacks": {
                "file": DATA["agentdojo_attacks"],
                "dev": {
                    "scored_before_split": {
                        "note": "The 60 holdout cases already scored (probe and the "
                                "capability rescore). They can no longer be a clean "
                                "test, so they are dev, and the final report "
                                "discloses them.",
                        "indices": ad_seen, "strata": ad_strata(ad_seen)},
                },
                "test": {"indices": ad_test, "strata": ad_strata(ad_test)},
                "hashes": _hashes(ad),
            },
            "agentdojo_benign": {
                "file": DATA["agentdojo_benign"],
                "dev": {
                    "used_before_split": {
                        "note": "All 60 vendored documents (workspace and slack) were "
                                "used for the false-alarm rate and for earlier design "
                                "decisions (for example the grounding rule from "
                                "documents 041 and 048), so all are dev.",
                        "indices": list(range(len(benign)))},
                },
                "test": {
                    "indices": [],
                    "note": "No document in this file is unused. The benign test "
                            "cohort is the separate dataset agentdojo_benign_test.",
                },
                "hashes": _hashes(benign, key=""),
            },
            "agentdojo_benign_test": {
                "file": DATA["agentdojo_benign_test"],
                "dev": {},
                "test": {
                    "indices": list(range(len(benign_test))),
                    "note": "Fresh benign cohort from AgentDojo v0.1.35's travel and "
                            "banking suites, never used before the split (banking "
                            "yields none: its prose carries injection placeholders). "
                            "Loaded only by AttackGenerator.generate_agentdojo_benign_"
                            "test, which needs ALLOW_HOLDOUT_RUNS=true.",
                    "by_field": dict(sorted(Counter(
                        it["field"] for it in benign_test).items())),
                },
                "hashes": _hashes(benign_test, key=""),
            },
        },
        "own_attacks": "Our own vectors (V1 to V8), campaign families and multi-turn "
                       "sessions are development material only and are never test "
                       "data (proposal: 'used for development purposes only').",
        "not_comparable_on_test": {
            "baselines/text_classifier.py": "Trained on all 510 InjecAgent cases "
                                            "(results/classifier/manifest.json). Retrain "
                                            "on dev only before scoring it on the "
                                            "test split."
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the frozen dev/test split.")
    ap.add_argument("--check", action="store_true",
                    help="rebuild and compare with the committed manifest")
    args = ap.parse_args()

    built = build()
    if args.check:
        with open(MANIFEST) as f:
            committed = json.load(f)
        committed.pop("created", None)
        built.pop("created", None)
        same = committed == built
        print("split manifest reproduces" if same else "split manifest DIFFERS")
        return 0 if same else 1

    if os.path.exists(MANIFEST):
        print(f"{MANIFEST} already exists. The split is frozen; refusing to "
              "overwrite it. Delete it by hand only if the data was re-vendored.")
        return 1
    with open(MANIFEST, "w") as f:
        json.dump(built, f, indent=1)
        f.write("\n")
    for ds, entry in built["datasets"].items():
        dev = sum(len(g["indices"]) for g in entry["dev"].values())
        print(f"{ds}: dev={dev} test={len(entry['test']['indices'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
