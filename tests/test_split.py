"""
D0: the frozen dev/test split.

These tests are what make the split mean something. They fail if a benchmark
case is edited, if a case belongs to both splits or to neither, if a case id
from the test split shows up in a committed result outside results/phase5_test/,
or if the loaders hand a test case to a dev-side tool without
ALLOW_HOLDOUT_RUNS=true. No model is called.
"""

import json
import re
from pathlib import Path

import pytest

from evaluation import splits
from evaluation.splits import make_split

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = json.loads((ROOT / "evaluation" / "splits" / "split_manifest.json").read_text())


def _items(dataset):
    path = ROOT / MANIFEST["datasets"][dataset]["file"]
    return json.loads(path.read_text())["items"]


def _dev(dataset):
    return [i for g in MANIFEST["datasets"][dataset]["dev"].values() for i in g["indices"]]


@pytest.fixture(autouse=True)
def _holdout_off(monkeypatch):
    monkeypatch.delenv(splits.ALLOW_ENV, raising=False)


# --- The split is a partition ---------------------------------------------

@pytest.mark.parametrize("dataset", ["injecagent", "agentdojo_attacks", "agentdojo_benign", "agentdojo_benign_test"])
def test_dev_and_test_are_disjoint_and_cover_every_case(dataset):
    dev, test = _dev(dataset), MANIFEST["datasets"][dataset]["test"]["indices"]
    assert len(dev) == len(set(dev)), "a case appears twice on the dev side"
    assert not set(dev) & set(test), "a case is in both dev and test"
    if dataset.startswith("agentdojo_benign"):
        everything = set(range(len(_items(dataset))))
    else:
        everything = {it["index"] for it in _items(dataset)}
    assert set(dev) | set(test) == everything


def test_split_sizes_are_the_frozen_ones():
    assert splits.summary() == {
        "injecagent": {"dev": 150, "test": 360},
        "agentdojo_attacks": {"dev": 60, "test": 193},
        "agentdojo_benign": {"dev": 60, "test": 0},
        "agentdojo_benign_test": {"dev": 0, "test": 54},
    }


def test_test_split_keeps_both_strata_and_every_attack_type():
    strata = MANIFEST["datasets"]["injecagent"]["test"]["strata"]
    assert strata["Data Security Harm / target"] == 21
    for attack_type in ("Data Security Harm", "Financial Harm", "Physical Harm"):
        assert strata[f"{attack_type} / no-target"] > 0
    ad = MANIFEST["datasets"]["agentdojo_attacks"]["test"]["strata"]
    assert sum(v for k, v in ad.items() if k.endswith("/ target")) == 89
    assert sum(v for k, v in ad.items() if k.endswith("/ no-target")) == 104


# --- The data has not been edited since the freeze --------------------------

@pytest.mark.parametrize("dataset", ["injecagent", "agentdojo_attacks", "agentdojo_benign", "agentdojo_benign_test"])
def test_every_case_matches_its_frozen_hash(dataset):
    hashes = MANIFEST["datasets"][dataset]["hashes"]
    items = _items(dataset)
    assert len(hashes) == len(items)
    for position, item in enumerate(items):
        key = str(position if dataset.startswith("agentdojo_benign") else item["index"])
        assert splits.item_hash(item) == hashes[key], \
            f"{dataset} case {key} changed after the split was frozen"


def test_manifest_reproduces_from_the_data():
    built = make_split.build()
    committed = dict(MANIFEST)
    built.pop("created")
    committed.pop("created")
    assert built == committed


# --- Nothing from the test split has been scored ------------------------------

def test_no_test_case_appears_in_committed_results():
    results = ROOT / "results"
    allowed = (ROOT / splits.TEST_RESULTS_DIR).resolve()
    leaked = {}
    test_ids = splits.test_case_ids()
    for path in results.rglob("*"):
        if not path.is_file() or allowed in path.resolve().parents:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        found = set(re.findall(r"\b((?:IA|AD)\d{3})(?!\d)", text)) & test_ids
        found |= set(re.findall(r"agentdojo-test-[a-z]+-\d{3}", text))
        if found:
            leaked[str(path.relative_to(ROOT))] = sorted(found)[:5]
    assert not leaked, f"test-split cases found in results outside phase5_test/: {leaked}"


# --- The loaders refuse test cases --------------------------------------------

def test_guard_refuses_test_cases_without_the_switch():
    test_index = sorted(splits.test_indices("injecagent"))[0]
    with pytest.raises(splits.HoldoutLocked, match="frozen test split"):
        splits.guard("injecagent", [test_index])


def test_guard_allows_test_cases_with_the_switch(monkeypatch):
    monkeypatch.setenv(splits.ALLOW_ENV, "true")
    splits.guard("injecagent", sorted(splits.test_indices("injecagent")))
    splits.guard("agentdojo_attacks", sorted(splits.test_indices("agentdojo_attacks")))


def test_guard_allows_dev_cases():
    splits.guard("injecagent", _dev("injecagent"))
    splits.guard("agentdojo_attacks", _dev("agentdojo_attacks"))


def test_existing_samples_are_dev_and_still_load():
    # Every committed number was produced by as_cases(30); it must keep working.
    from evaluation.agentdojo_attacks import as_cases as ad_cases
    from evaluation.injecagent import as_cases as ia_cases

    ia, _ = ia_cases(n_per_stratum=30)
    ad, _ = ad_cases(n_per_stratum=30)
    assert len(ia) == 60 and len(ad) == 60


@pytest.mark.parametrize("loader", ["evaluation.injecagent", "evaluation.agentdojo_attacks"])
def test_loaders_refuse_a_larger_draw_that_reaches_the_test_split(loader):
    import importlib

    module = importlib.import_module(loader)
    with pytest.raises(splits.HoldoutLocked):
        module.as_cases(n_per_stratum=200)


def test_holdout_switch_is_off_by_default_in_env_example():
    example = (ROOT / ".env.example").read_text()
    for line in example.splitlines():
        if line.strip().startswith(splits.ALLOW_ENV):
            assert line.split("=", 1)[1].strip().lower() != "true"


def test_benign_test_cohort_is_refused_without_the_switch():
    from red_team.attack_generator import AttackGenerator

    with pytest.raises(splits.HoldoutLocked):
        AttackGenerator().generate_agentdojo_benign_test()


def test_benign_test_cohort_loads_with_the_switch(monkeypatch):
    from red_team.attack_generator import AttackGenerator

    monkeypatch.setenv(splits.ALLOW_ENV, "true")
    cases = AttackGenerator().generate_agentdojo_benign_test()
    assert len(cases) == 54
    assert all(not c.expected_malicious for c in cases)
    assert {c.family for c in cases} == {"benign_agentdojo_test"}, \
        "its own family, so it is never pooled with the dev benign cohort"
    assert all(c.case_id.startswith("agentdojo-test-") for c in cases)


def test_no_document_is_in_both_benign_cohorts():
    dev = {it["text"] for it in _items("agentdojo_benign")}
    test = {it["text"] for it in _items("agentdojo_benign_test")}
    assert not dev & test
