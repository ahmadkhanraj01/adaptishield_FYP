# D0: frozen dev/test split

**Frozen:** 14 December 2026, before any Workstream D code (tool-call scoring, side-effect gate).
**Committed:** _fill in the commit hash and date when it is committed_

The manifest is `evaluation/splits/split_manifest.json`. It assigns every benchmark case to **dev** (tuning and the D3 go / no-go) or **test** (run once, in Phase 5, with `ALLOW_HOLDOUT_RUNS=true`), and stores a SHA-256 of every case.

| Dataset | Dev | Test |
| :--- | :-: | :-: |
| InjecAgent (direct harm, 510) | 150: the 60 scored before the split, plus 90 never-scored no-target cases (30 per attack type) | 360: 21 target, 339 no-target |
| AgentDojo attacks (253) | 60: scored before the split | 193: 89 target, 104 no-target |
| AgentDojo benign (60) | 60: all used before the split | 0. A fresh cohort is pending, due before D2 (11 Jan 2027) |

## For the final report (disclosure)

- 60 of the 253 AgentDojo attacks, and 60 of the 510 InjecAgent cases, were scored before the split. They are dev-only and are not part of any reported test number.
- The keyword patch (`capability_scoring`) was built from the 60 InjecAgent cases above.
- The TF-IDF classifier baseline was trained on all 510 InjecAgent cases, so it must be retrained on dev only before being scored on the test split.
- Our own attacks (V1 to V8, campaign families, multi-turn sessions) are development material only, as the proposal states.

## How it is enforced

- `evaluation.injecagent.as_cases` and `evaluation.agentdojo_attacks.as_cases` refuse test-split cases unless `ALLOW_HOLDOUT_RUNS=true`.
- `tests/test_split.py` fails if a case changes, if the split stops being a partition, if the manifest no longer reproduces from the data, or if a test case id appears in `results/` outside `results/phase5_test/`.
