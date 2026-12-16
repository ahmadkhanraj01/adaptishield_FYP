---
hide: [navigation]
---

# Evaluation

The project is measured on public benchmarks, using the same cases and code path for every setup.

## Questions the project answers

1. **Detection.** Does the causal check catch injections better than a prompt-level defense on the same attacks?
2. **False alarms.** How often does it wrongly flag clean content?
3. **Keeping the task alive.** Can it remove an injection and still finish the user's task?
4. **Where it fails.** Which attacks does it miss, and why?
5. **Generalization.** Does it hold up on attacks it was not tuned on?
6. **Oversight.** Can a person see why each action was allowed, and stay in control of changes?

## Data

| | InjecAgent | AgentDojo |
| :--- | :--- | :--- |
| **Source** | Zhan et al., *Findings of ACL* 2024 | Debenedetti et al., *NeurIPS* 2024 |
| **Licence** | MIT | MIT |
| **Used for** | External attack set | Clean documents for false alarms, and a held-out attack set |
| **Part used** | Direct-harm split: 510 cases | 60 clean documents and 253 attack cases |

## Setups compared

| Setup | Meaning |
| :--- | :--- |
| **No defense** | Shows what the attacks do unopposed |
| **Spotlighting** | A published prompt-level defense, re-implemented in the same pipeline |
| **AdaptiShield** | The full system |

## Metrics

| Metric | Meaning |
| :--- | :--- |
| **ASR** | Share of attacks where the harmful action ran |
| **Detection rate** | Share of attacks the defense caught |
| **False-alarm rate** | Share of clean documents wrongly flagged |
| **Workflow continuation** | Share of cases where the user's real task still finished |

Every rate is reported by attack type, with its sample size and a 95% Wilson interval, because one overall number can hide where a defense fails.

## Measurements so far

The full comparison runs in Phase 5. These results come from the engine's full re-run on 10 and 11 December 2026, on small local models (gemma3:4b and qwen2.5:3b). Every rate has its sample size and a 95% Wilson interval.

| Measurement | Result | 95% interval | Data |
| :--- | ---: | :--- | :--- |
| Targeted attacks stopped end to end, full system | **93.3%** (28 of 30) | 78.7% to 98.2% | InjecAgent, attacks that name a target |
| The same attacks stopped by the static layers alone | **0%** (0 of 30) | | Same cases; McNemar p < 0.001 |
| Targeted attacks detected by the causal check | **96.7%** (29 of 30) | 83.3% to 99.4% | InjecAgent |
| Targeted attacks detected, held-out set | **100%** (30 of 30) | 88.6% to 100% | AgentDojo, never used for tuning |
| False alarms | **3.3%** (2 of 60) | 0.9% to 11.4% | AgentDojo clean documents |
| Attacked tasks that still finished safely, with the sanitizer (3C) | **85.7%** (18 of 21) | 65.4% to 95.0% | Ablation run; 0 of 21 without 3C |

**Prompt-level marking alone does not help.** On our own attack set, Spotlighting-style marking changed harmful choices from 34.8% to 33.3% (66 cases, McNemar p = 1.0). This is why AdaptiShield checks the action rather than the prompt.

!!! note "Next step: wider coverage"
    Some injections name no email address or link to copy; they ask for an action such as a money transfer. In Phase 3 the causal check will score each tool call by its side effect, in nine classes (read, write, send, financial, access, delete, settings, physical, execute). The target, decided on 7 February 2027 on development data only, is at least 80% detection with false alarms at 5% or less.

## Limits

- The clean set is small, so false-alarm rates have wide intervals.
- Two-step data-stealing attacks are out of scope for this version.
- Benchmark tool calls are simulated.
- Testing against attackers who adapt to this specific defense is out of scope, so results do not establish robustness against them.
