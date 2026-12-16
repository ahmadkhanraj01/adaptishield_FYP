---
hide: [navigation]
---

# Roadmap

| Phase | Name | Period | Status |
| :-: | :--- | :--- | :--- |
| 0 | Proposal and first presentation | Sep 2026 | Done; proposal accepted |
| 1 | Requirements and system design | 18 Sep to 31 Oct 2026 | Done |
| 2 | Defense Engine service and backend | 1 Nov to 31 Dec 2026 | Built; end-to-end test passed on 10 Dec |
| 3 | Protected Demo Agent and Attack Lab | 1 Jan to 28 Feb 2027 | Planned |
| 4 | React frontend: Monitor, Admin Console, Analytics | 1 Mar to 30 Apr 2027 | Planned |
| 5 | Integration and security testing | 1 May to 20 May 2027 | Planned |
| 6 | Deployment, documentation and final presentation | 21 May to 3 Jun 2027 | Planned |

![Gantt chart](assets/gantt_chart.png)

**Where we are (21 December 2026):** about 40% complete. Phases 1 and 2 are 105 of the 259 planned days, and no phase date has moved.

## Milestones

| Date | Milestone |
| :--- | :--- |
| 28 Sep 2026 | Proposal presentation; proposal accepted |
| 10 Dec 2026 | Engine and backend pass the end-to-end test |
| 21 Dec 2026 | First progress presentation |
| 7 Feb 2027 | Decision on tool-call scoring: at least 80% detection on attacks that name no target, with false alarms at 5% or less |
| 3 Jun 2027 | Final presentation |

## What each phase delivers

**Phase 2 (built).** `docker compose up` starts the backend and database. A request returns a verdict and streams each stage live.

**Phase 3.** From the browser, run an InjecAgent attack against the Demo Agent with protection on and off, and see the difference. In parallel, the causal check learns to score each tool call by its side effect, so it covers attacks that name no email address or link.

**Phase 4.** The full web app works against the real backend.

**Phase 5.** A test report and evaluation results across all three setups, by attack type.

**Phase 6.** A deployable prototype, user manual, developer guide, final report, demo video and final presentation.
