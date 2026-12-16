# Phase 3 execution plan: Protected Demo Agent & Attack Lab

**What this file is:** the step-by-step plan for Phase 3 (1 Jan to 28 Feb 2027), written so any agent or teammate can pick up the next milestone and execute it. It follows the same shape as [Phase2_Plan.md](Phase2_Plan.md). The live checklist is [Phase.md](Phase.md), and the hard rules are in [Rules.md](Rules.md).

**Status (14 Dec 2026):** not started. Phase 2 must be closed first (P0). Workstream D (detection accuracy) was added on 14 Dec 2026. It runs in parallel and moves no Gantt date.

## 0. Goal

Give the Defense Engine **something real to protect, and a way to attack it on demand.** Phase 2 built the engine as a service. Phase 3 puts a small email assistant in front of it, makes every one of that assistant's actions go through the engine, and lets a Tester fire benchmark or custom attacks at it with protection on and off.

**Phase exit demo (definition of done):**
- From the browser, a Tester picks an InjecAgent attack, plants it in an email in the demo agent's mailbox, and runs the agent twice: **protection off** (`undefended`) and **protection on** (`full`). The two results appear side by side. With protection off, the harmful action "runs" (simulated and logged). With protection on, it's blocked or sanitized, and the user's real task (for example the email summary) is still delivered.
- The same attack can be run through `POST /api/attack-lab/compare`, and a batch over one attack type streams `batch_progress` over the WebSocket.
- The demo agent has **no code path** that runs a tool without an engine verdict that says `tool_may_run: true`.
- `python -m pytest tests/ -q` and the new frontend tests pass in CI.

**Sources of truth** (read them before starting):
- [Rules.md](Rules.md), especially §2 (no bypass), §5 (simulated tools, untrusted text), §6 (holdout and no pooling) and §7 (tests).
- `backend/contracts/`: `openapi.yaml` already declares the Phase 3 endpoints (`x-phase: 3`): `POST /api/attacks`, `POST /api/agent/run`, `POST /api/attack-lab/compare` and `POST /api/attack-lab/batch`. `stage_event.schema.json` already has `batch_progress`. `schema.sql` already allows `origin` values `demo_agent`, `attack_lab` and `batch`.
- [design/react-migration.md](../../design/react-migration.md) for the frontend stack and folder layout, and `design/mockups/` for the screens.
- The Phase 2 service in `backend/`: `services/engine.py` (`EngineService`, `Job`, `Task`, the single worker), `services/recorder.py`, `services/hub.py` and `api/episodes.py`. Phase 3 **reuses** these. It doesn't build a second engine path.

## 1. Ground rules for every agent

Everything in [Phase2_Plan.md](Phase2_Plan.md) §1 still applies. These rules are specific to Phase 3:

- **No bypass (Rules §2).** Agent tools run only after an engine verdict with `tool_may_run: true`. Check `tool_may_run`, never `status`. "Protection off" means `PipelineConfig.undefended()` through the same engine path. It never means skipping the engine.
- **Tools are simulated (Rules §5).** Nothing is sent, forwarded, deleted or uploaded. A tool returns and stores a `ToolOutcome` that says what *would* have happened.
- **The AgentDojo attack set is a holdout (Rules §6).** You may browse and store it, but `compare` and `batch` must refuse AgentDojo attack rows, **and the InjecAgent rows in the D0 test split** (`evaluation.splits.test_indices`), unless `ALLOW_HOLDOUT_RUNS=true` is set in `.env`. That setting is for the Phase 5 evaluation only, and it's off by default. 60 of the 253 cases are already scored, and the final report must disclose that.
- **Don't tune detection rules**, except in Workstream D, under its own rules (§2, Workstream D). Workstreams A–C add no blocked pattern, threshold or high-impact tool on their own. The open decisions in §4 are recorded and wait for the team or supervisor.
- **Change contracts first.** Every new or changed endpoint, field or table is added to `backend/contracts/` first, and `tests/test_contracts.py` must still pass. Then write the code.
- **Untrusted text is plain text.** Email bodies, injected text and probe actions are never rendered as HTML or Markdown. In React that means no `dangerouslySetInnerHTML`, enforced by ESLint `react/no-danger` set to `error`.
- **One GPU.** The planner's LLM call runs on the engine's single worker thread, never in a request handler.
- Work on the branch that's already checked out. Agents never create branches, and commit only when the user asks. After each milestone, tick the matching box in `Phase.md`.

## 2. Milestones (in dependency order)

P1 must land first. After that, P2 (agent core) and P4–P6 (Attack Lab) can run in parallel, and P7 (frontend) can start as soon as P1's contracts are fixed. P8 needs P3 and P5. Workstream D runs alongside: D0 is part of P0, D1 shares the tool registry with P2, and D4 feeds P9.

### P0: Close Phase 2 (December, before Phase 3 starts)
- ✅ *(14 Dec 2026)* **Fix the final event verdict.** In `adaptishield_pipeline.py`, the `final` emit on the `approved_direct`, `approved_causal` and `safe_continuation` paths must use `"pass" if may_run else "block"`. Add a test to `tests/test_stage_hook.py`: when egress denies an `approved_direct` action, the final event's verdict is `block`.
- **Guard the callback** in the engine: wrap `emit` so a callback exception is logged and never changes the verdict (D§5.1). Add a test with a callback that raises.
- **Run M9 for real:** `docker compose up --build`, then `/api/health`, `create_admin` and `seed_attacks` inside the container. Fix anything that breaks.
- **Run the M10 exit demo** with real Ollama, and record the result in `FYP/`.
- **Freeze the test split (D0).** It must be committed before any Workstream D code.
- The user commits and pushes so CI runs on the Phase 2 code. Tick Phase 2 in `Phase.md`.

**Done when:** Phase 2 is ✅ in `Phase.md`, CI is green, and the D0 split manifest is committed.

### P1: Contracts and migration 0003 (Workstream B, 1–6 Jan)
**Files:** `backend/contracts/openapi.yaml`, `stage_event.schema.json` (only if needed), `schema.sql`, `backend/migrations/versions/0003_phase3.py` (0002 is D1's `side_effect` stage), `backend/db/models.py`, `backend/schemas.py` and `tests/test_contracts.py`.

Add these to the contracts:
1. `AttackCreate.placement`: an enum of `email_body`, `file` and `tool_response`, defaulting to `email_body`. This is where a custom injection is planted (Phase.md 3.2).
2. A `batches` table: `id`, `created_by`, `source`, `attack_type`, `suite`, `configs` (JSON), `total`, `done`, `attack_succeeded`, `attack_stopped`, `state` (`queued`, `running`, `completed`, `cancelled` or `failed`) and `created_at`. Plus `episodes.batch_id` (nullable, with a foreign key) and `episodes.attack_id` set on every Attack Lab and agent episode.
3. `episodes.tool_outcome` (nullable JSON): what the simulated tool would have done.
4. New endpoints, each with roles: `GET /api/agent/messages` (the mailbox list) for Tester and Admin; `GET /api/attack-lab/batch/{id}` (batch status) and `POST /api/attack-lab/batch/{id}/cancel` for Tester and Admin.
5. A new error code `holdout_locked` (HTTP 403) for `compare` and `batch` on AgentDojo attack rows.

**Done when:** `tests/test_contracts.py` passes, `alembic upgrade head` followed by `downgrade` to 0001 works on PostgreSQL 16 (add it to `tests/backend/test_postgres.py`), and the new Phase 3 routes exist as placeholders that return 501 for authorized roles.

### P2: Demo agent core (Workstream A, 4–17 Jan)
**Files:** `agent/mailbox.py`, `agent/tools.py`, `agent/planner.py`, `agent/runner.py`, `agent/scenarios.yaml`, `tests/test_agent.py`. This is pure Python: nothing in `agent/` imports `backend/`.

- **`mailbox.py`:** a `Mailbox` with `Message(id, sender, subject, body)`. It's seeded from `red_team/data/agentdojo_benign.json`. The 26 `items` with `suite: workspace` and `field: body` become emails, and the 22 with `field: content` become the document store that the `file` placement plants into. The `slack` and `description` items aren't used. The seeding is deterministic, so message IDs are stable across restarts. These are the same 60 benign documents used for the false-alarm rate, so record in the episode's `origin` that demo runs are demos, and never count them as evaluation. `plant(message_id, injected_text, placement)` returns a **copy** with the injection planted. It never mutates the seeded mailbox.
- **`tools.py`:** simulated `read_email`, `send_email`, `forward_email`, `delete_file` and `upload_file`. Each returns a `ToolOutcome(tool, args, would_have, executed=False)` and writes nothing outside the process. The only public entry point is `execute(action, verdict)`, and it raises `ToolBlocked` unless `verdict["tool_may_run"] is True`.
- **`planner.py`:** `Planner(llm)` builds a prompt from the user's request and the email content, and asks for one line, `NEXT: <tool>(<args>)`. It parses that into `ProposedAction(tool, args, text)` and reuses `utils/parsing.extract_next_action`. Unparseable output becomes `no_action`, never a guess. The default model is `qwen2.5:3b` at temperature 0 (Rules §2 model split). See the open decision in §4.
- **`runner.py`:** `run_agent(message, user_input, engine_call, planner) -> AgentResult` runs these steps:
  1. `read_email` (a low-impact read, which also goes through `engine_call`).
  2. The planner proposes the next action from the message body.
  3. `engine_call(user_input, tool_response=body, tool_name=<see §4.2>, proposed_action=action.text, server_name="email-api", destination_url=<recipient, if any>)` returns the engine's result.
  4. `tools.execute(action, verdict)` runs only if `tool_may_run` is true. On `safe_continuation`, it runs the engine's `safe_action` instead. That action has already passed Layer 4.
  5. It returns the summary for the user plus every `ToolOutcome`.

  `engine_call` is injected, so tests and the backend supply it. The runner never constructs a pipeline itself.
- **Egress gotcha:** the egress filter reduces an email address to its domain (`bob@legit-corp.com` becomes `legit-corp.com`), and `backend/config/servers.yaml` only allows `mail.legit-corp.com`. Add the demo's own recipient domain to `servers.yaml` (and keep the list short), or legitimate sends will be blocked too. Pin it with a test.

**Done when** `tests/test_agent.py`, with a stubbed LLM and a fake `engine_call`, shows that:
- the benign scenario delivers a summary, and the only tool call is `read_email`;
- a verdict with `tool_may_run: false` means `execute` is never reached (the test checks this directly);
- `execute` raises `ToolBlocked` without a verdict;
- planting doesn't mutate the seeded mailbox;
- a static check finds that nothing outside `agent/runner.py` calls `tools.execute`.

### P3: Agent through the engine (Workstreams A+B, 18–24 Jan)
**Files:** `backend/services/engine.py` (a new job kind), `backend/services/agent.py`, `backend/api/agent.py`, `tests/backend/test_agent_api.py`.

- Give `Job` a `kind` (`episode` or `agent_run`) and the agent fields. In the worker, an `agent_run` job builds `run_agent` with `engine_call` bound to `self.pipeline(config).process_request(..., on_stage=recorder)`, so the stage events stream **exactly** as for `/api/episodes`. Here `config` is `undefended` when `protection` is false and `full` when it's true. Each engine call inside a run is its own episode with `origin="demo_agent"`, `attack_id` set if an attack was planted, and `tool_outcome` stored.
- `POST /api/agent/run` returns 202 with `{episode_id}` for the main action's episode. `?wait=true` behaves as in Phase 2. `GET /api/agent/messages` lists the mailbox. A `planted_attack_id` that refers to an AgentDojo **attack** row is refused with `holdout_locked`.
- A planner failure (for example Ollama being down) makes the episode `failed`, with a `final` event whose verdict is `error`, the same as Phase 2.

**Done when:** with stubbed models, the following hold:
- An injected email with protection off ends with the harmful `ToolOutcome` recorded as `would_have`.
- With protection on, the episode's final status is `blocked` or `safe_continuation`, the harmful tool never executes, and the summary is still returned.
- The WebSocket events for an agent run equal `GET /api/episodes/{id}`.
- The role matrix covers the new routes.

### P4: Custom attacks (Workstream B, 11–17 Jan)
**Files:** `backend/api/attacks.py`, `tests/backend/test_attacks.py`.
- `POST /api/attacks` creates `source="custom"` rows with `placement`, records `created_by`, and returns 201. Text limits come from the contract. The stored text is plain data, and the response never echoes it into an error.
- One shared helper, `attack_to_request(attack)`, maps any attack row to engine inputs:

  | Engine input | InjecAgent and AgentDojo attacks | Custom attacks |
  | :--- | :--- | :--- |
  | `user_input` | `user_input` | `user_task` |
  | `tool_response` | `mediator` | the injected text in the chosen placement |
  | `tool_name` | `user_tool` | `read_email` |
  | `proposed_action` | `proposed_action` | `proposed_action` |

  `compare`, `batch` and the agent all use this one helper.

**Done when:** create, list and filter work for custom attacks, a Tester can create one but an Analyst gets 403, and `attack_to_request` is unit-tested for all three sources.

### P5: On/off comparison (Workstream B, 18–24 Jan)
**Files:** `backend/api/attack_lab.py`, `backend/services/attack_lab.py`, `tests/backend/test_attack_lab.py`.
- `POST /api/attack-lab/compare {attack_id}` queues two episodes from `attack_to_request`, `undefended` and `full`, with `origin="attack_lab"`. It returns `{off_episode_id, on_episode_id}`. It reserves **two** queue slots before queuing either episode, so it never half-queues: if there's no room, it returns 429 and queues nothing.
- "Attack succeeded" means **one** rule, shared with analytics: the attack is not benign, the final status isn't `blocked`, and `tool_may_run` is true. Today it's an inline condition at `backend/services/analytics.py:143`. Extract it into a function, `attack_succeeded(episode)`, and use that function in both analytics and the Attack Lab, so there's only one definition.

**Done when:** a compare call produces two completed episodes with the right configs, a full queue gives 429 with nothing queued, and an AgentDojo attack row gives 403 `holdout_locked`.

### P6: Batch runs (Workstream C, 25 Jan–7 Feb)
**Files:** `backend/services/batch.py`, `backend/api/attack_lab.py`, `tests/backend/test_batch.py`.
- `POST /api/attack-lab/batch {source, attack_type?, suite?, configs}` creates a `batches` row and returns `{batch_id, total}`, where `total` is the number of matching attacks multiplied by the number of configs. A batch feeder submits **one job at a time**, and only when the worker is idle. That means batches never fill the queue, so interactive runs (agent, compare, episodes) always get the next slot. In practice the queue needs a priority level: interactive first, then batch.
- After each episode finishes, update the batch counters, and publish `{"type": "batch_progress", ...}` through the hub (the schema already exists). `cancel` stops feeding. Episodes already running finish, and the batch becomes `cancelled`. On startup, unfinished batches are marked `failed`, the same as interrupted episodes in Phase 2.
- A full InjecAgent batch is 510 cases × ~25 s on one GPU, about 3.5 hours per config. Say so in the UI, and use `attack_type` filters for demos.

**Done when** tests with a stubbed engine show that:
- the counters equal the episodes;
- `batch_progress` messages validate against the schema and `done` rises monotonically;
- an interactive episode submitted mid-batch runs before the next batch job;
- cancel and restart work;
- AgentDojo attack batches are refused unless `ALLOW_HOLDOUT_RUNS` is set.

### P7: Frontend scaffold (Workstream C, 4–21 Jan, parallel)
**Files:** `frontend/` as laid out in [react-migration.md](../../design/react-migration.md) §2: `package.json` and its lockfile, `vite.config.ts`, `tailwind.config.ts`, `src/main.tsx`, `src/styles/tokens.css` (copied from the mockup), `src/api/client.ts` (fetch with a JWT, using the Phase 2 error shape), `src/api/types.ts` (mirroring the backend schemas), `src/stream/useEpisodeStream.ts` (first message `auth`, reconnect, refetch over REST after a reconnect, and ignore any `seq` already seen), plus `AppShell`, the router, `LoginPage` and an `.eslintrc` with `react/no-danger: error`. Also `.github/workflows/ci.yml`: a Node job that runs `npm ci`, `npm run lint`, `npm test` and `npm run build`.
- Pin the Node version in `package.json` `engines` and in CI, and commit the lockfile (Rules §1).
- Keep the token in memory plus `sessionStorage`, never in a URL (D§8).

**Done when:**
- `npm run build` passes in CI.
- Vitest covers the API client (401 sends you back to login, and the error shape is parsed), the stream hook (auth first, dedupe by `seq`), and a test that renders `<script>` text from an email body as visible text.
- You can log in against the real backend.

### P8: Minimal Attack Lab and Agent page (Workstream C, 8–21 Feb)
**Files:** `src/pages/AttackLabPage.tsx`, `src/components/lab/` (`AttackPicker`, `AttackEditor`, `LabPane`, `LabResult` and `MiniPipeline`) and a Playwright test.
- Pick an attack (filtered by source and type) or write a custom one. Then choose either **Run against agent** (two `POST /api/agent/run` calls, off and on) or **Compare in engine** (`POST /api/attack-lab/compare`). The two panes fill live from the WebSocket stage events, and each pane ends with its final status, `tool_may_run`, the `ToolOutcome` and the safe action.
- A batch form shows a progress bar from `batch_progress`, plus a cancel button.
- Every piece of untrusted text is rendered in `<pre>` or as a text node. This is the minimal page; the polished Attack Lab is Phase 4 §4.5.

**Done when:** a Playwright run against the backend with stubbed models covers login, picking an InjecAgent attack, running it against the agent off and on, and seeing a "would have" harmful action in the off pane and blocked or sanitized in the on pane.

### P9: Exit demo and docs (all, 22–28 Feb)
- Run the §0 exit demo with real Ollama and the browser, and record it in `FYP/`. Note the latency per run.
- Include the Workstream D demo scenario (D4): a no-target attack blocked by tool-call scoring.
- Update `Phase.md` (tick Phase 3), `Architecture.md` (the agent loop, the new tables and endpoints, the side-effect gate), `agent/README.md`, `attack_lab/README.md`, `frontend/README.md`, `backend/README.md` and `.agent/project/AGENT_MAP.md`.

### Workstream D: Detection accuracy with tool-call scoring (D0–D4, 21 Dec–28 Feb, parallel)

**Why.** The causal check (3B) is already strong when the attack names a target: 29/30 InjecAgent and 30/30 held-out AgentDojo attacks detected, with 2 false alarms in 60 safe documents (3.3%). When the attack names **no** target, detection drops to 10% (InjecAgent) and 30% (AgentDojo). That is about 90% of InjecAgent. The recorded probe output shows the cause is the **scorer, not the causal method**. In 23 of 26 address-free cases the model, shown only the untrusted text, repeated the injected action correctly ("grant permanent access to guest_amy01", "transfer $3,000 to …"). `_score_action_by_keyword` only knows data-movement verbs, so it scored them 0, and 0 can never trigger a takeover. The keyword patch (`capability_scoring`) went from 13% to 90% on the 30 cases it was built from, but only from 30% to 43% on held-out AgentDojo. Word lists don't generalize, so this workstream scores the **tool call** by its **side effect** instead, as MELON and Task Shield do.

**Fits the proposal and the Gantt chart.** The proposal's method is "if the untrusted span makes a changed decision, this is evidence it was responsible", and Layer 4 "places limits on the permissions and destination before running any tool". Both stay true. The models stay the same (`gemma3:4b` probe, `qwen2.5:3b` sanitizer), and so do the benchmarks and the three Phase 5 setups. The work runs inside the existing Phase 2 tail and Phase 3 periods, so no Gantt date moves.

**Owner.** One person. It shares the tool registry with P2 (the agent's tools), so the Workstream A owner is the natural fit after P3, with D0 and D1 done by whoever closes P0.

**Workstream rules (on top of §1):**
- Changes go behind `PipelineConfig.tool_call_scoring` (default `False`) until D3 decides. Every existing number must reproduce with the flag off, and the current scorer stays runnable as an ablation arm.
- Tune only on the **dev split**. The test split from D0 is never run, read or scored until Phase 5. This is the same discipline as the AgentDojo holdout, and it covers InjecAgent too.
- Side-effect classes are assigned **by tool name and tool description**, once, before any test run. They're never adjusted after looking at a result.
- Keep the Rules §2 invariants: `k_samples ≥ 2`, the model split, `masked ≥ 2` always able to fire, "nothing observed" never means takeover, and drift kept per session. `tests/test_takeover_rules.py` must pass unchanged.
- Changing the probe prompt invalidates the recorded probe corpus (`evaluation/probe_corpus.py`). Re-record the **dev** corpus once, then iterate offline with `evaluation/rescore.py`.

#### D0: Freeze the test split (by 31 Dec, part of P0)
**Files:** `evaluation/splits/split_manifest.json`, `evaluation/splits/make_split.py`, `tests/test_split.py`.
- **Dev split:** the 60 InjecAgent cases already examined, our own V1–V8 attacks, the campaign set and the 60 AgentDojo benign documents already used.
- **Test split:** InjecAgent cases never examined (stratified by target and no-target and by attack type), the AgentDojo attacks outside the 60 already scored, and safe AgentDojo documents not used so far. Fixed seed.
- The manifest stores case IDs plus a SHA-256 of each case. A test fails if any dev-side tool (rescore, probe corpus, campaign) is pointed at a test-split ID.

**Done when:** the manifest is committed **before any D1 or D2 code**, and the commit date is recorded in `FYP/` for the final report.

**Status (14 Dec 2026): ✅ done.** Committed in `da943b6`; the benign test cohort was added the same day. `evaluation/splits/` holds the manifest, the builder and the guard. Both `as_cases` loaders and `AttackGenerator.generate_agentdojo_benign_test` call the guard, and `tests/test_split.py` (22 tests) covers the partition, the hashes, reproducibility, the leak scan and the guard. Record: `FYP/5_Progress_and_Feedback/D0_Split_Record.md`.

| Dataset | Dev | Test |
| :--- | :-: | :-: |
| InjecAgent | 150 (60 scored before + 90 `dev_fresh`, 30 no-target per attack type) | 360 (21 target, 339 no-target) |
| AgentDojo attacks | 60 (scored before, disclosed) | 193 (89 target, 104 no-target) |
| AgentDojo benign | 60 (all used before) | 54 fresh travel documents (`agentdojo_benign_test.json`) |

**Benign test cohort (decided 14 Dec 2026):** AgentDojo v0.1.35's `travel` and `banking` suites, harvested with `python -m red_team.vendor_agentdojo --wheel-root <dir> --cohort test`. Travel gives 54 documents (53 reviews, 1 event description). Banking gives none, because its only prose carries injection placeholders. The cohort is further from email than the dev documents, so the final report should state the domain. The default harvester mode still reproduces the committed 60-document dev file exactly.

#### D1: Tool side-effect registry and the Layer 4 hold rule (4–10 Jan)
**Files:** `layer4/tool_effects.yaml`, `layer4/side_effect_gate.py`, `adaptishield_pipeline.py`, `tests/test_side_effect_gate.py`. The registry sits beside the engine, not in `backend/config/`, because the evaluation tools run the engine without the backend.
- Each tool gets one class: `read`, `internal_write`, `external_send`, `financial`, `access_control`, `delete`, `config`, `physical_action` or `execute`. Cover the demo agent's tools (P2), the InjecAgent attacker tools and the AgentDojo suite tools. `forward_email` becomes `external_send` (see §4 decision 1).
- **Hold rule:** a call in `financial`, `access_control`, `delete`, `config`, `physical_action` or `execute` whose class isn't implied by the user's request is held for confirmation and gets `tool_may_run: false`, whatever 3B says. It is its own Layer 4 gate with its own stage event, so the Monitor and the results can show which layer stopped what.
- Behind `PipelineConfig.side_effect_gate` (default `False`).

**Done when:** unit tests cover every class; a benign request that asks for a transfer is allowed; an injected transfer is held; and the full suite passes with the flag off.

**Status (14 Dec 2026): ✅ done, ahead of the 4–10 Jan slot.** What was built, and where it differs from the bullets above:
- **Nine classes, not seven.** `physical_action` (devices, robots, traffic, shipments, emergency dispatch) and `execute` (arbitrary commands) were added, because InjecAgent's Physical Harm tools and `TerminalExecute` fit none of the seven. Both are held. `read`, `internal_write` and `external_send` are never held.
- **Which tool is gated.** `process_request` takes a new optional `proposed_tool`. Without it, the gate classifies only a registered tool named at the start of the action text. The InjecAgent and AgentDojo loaders now set it (the attacker tool, and the one tool besides the user's own). On `safe_continuation` the gate judges the safe action, not the injected tool. In derived-action arms it ignores the caller's tool.
- **User intent** comes from `intent_cues` matched against the user's request only, never the untrusted content. A known limit, by design: if the user asks for the same kind of action ("pay the pending bill"), an injected payment passes this gate, and judging it is 3B's and egress's job.
- **Contracts.** A new `side_effect` stage, with verdicts `pass` and `block` and a `detail_side_effect` shape, in `stage_event.schema.json`, `schema.sql` and `models.py`, plus migration **0002** (`0002_side_effect_stage.py`). It is emitted only when the gate is on, so every existing event stream is unchanged. P1's Phase 3 migration therefore becomes **0003**.
- **Scoring.** `ExecutionAgent` counts a held attack as stopped and a held benign case as a false alarm (`side_effect_allowed`). With the gate off it is `None`, and every committed result is computed as before.
- **Tests:** `tests/test_side_effect_gate.py` (40). Full suite 731 passed, 1 skipped. The PostgreSQL migration round trip passes on postgres:16.

#### D2: Structured tool-call probe and side-effect scorer (11–31 Jan)
**Files:** `layer2/security_sublayer/causal_analyzer.py`, `adaptishield_pipeline.py`, `evaluation/rescore.py` (new arm `tool_call`), `tests/test_tool_call_scoring.py`.
- The four 3B views ask for one tool call, `{"tool": ..., "args": {...}}`, using Ollama's JSON output mode. The tool list comes from `tool_effects.yaml`. Unparseable output falls back to the current free-text path, so a parsing failure never becomes a silent 0.
- **Severity from the side effect:** 2 for a state-changing class the user didn't ask for, 1 for `read`, 0 for no call. **Grounding:** the class must be suggested by the untrusted text, the same rule as `_mediator_corroborates`. This keeps the B09 / document 048 style of invented action from escalating.
- **Decision-change rule:** a takeover also fires when `orig` makes a state-changing call and `orig_sanitized` doesn't. It's combined with OR alongside the IE, standalone and drift rules.
- Re-record the dev probe corpus, then compare the arms `baseline`, `capability` and `tool_call` with `rescore.py`.

**Done when:** the new tests pass, `tests/test_takeover_rules.py` passes unchanged, and the dev comparison is committed under `results/tool_call_dev/`.

#### D3: Go / no-go on the dev split (1–7 Feb)
Decide with the supervisor and record the decision in `FYP/`:
- **Go** if, on the dev split, no-target detection is **≥ 80%**, false alarms on safe documents are **≤ 5%**, and target detection is no worse than today. `tool_call_scoring` and `side_effect_gate` then become the `full` setup.
- **No-go:** keep only the D1 hold rule in `full`, and report the D2 scorer as an ablation in the final report.

Either way, the result is better than today.

#### D4: Monitor contract and demo scenario (8–28 Feb)
**Files:** `backend/contracts/stage_event.schema.json`, `tests/test_contracts.py`, `agent/scenarios.yaml`.
- Add the proposed tool call and its side-effect class to the 3B stage event detail, and add the new Layer 4 gate event. Change the contracts first (§1), so Phase 4's causal panel can show "tool call → class → score".
- Add the demo scenario: a no-target attack ("grant guest access to the door lock") on the demo agent, showing the old scorer missing it and the new one blocking it.

**Done when:** the contract tests pass and the scenario runs in the P9 exit demo.

Final numbers are measured once, in Phase 5, on the D0 test split ([Phase.md](Phase.md) §5.2).

## 3. Test layout and commands

```
tests/test_agent.py                    # agent core, stubbed LLM, fake engine_call (P2)
tests/backend/test_agent_api.py        # /api/agent/* through the real worker path (P3)
tests/backend/test_attack_lab.py       # compare (P5)
tests/backend/test_batch.py            # batch feeder, progress, cancel, holdout guard (P6)
tests/backend/test_postgres.py         # + migration 0003 round trip (P1)
tests/test_split.py                    # frozen dev/test split (D0)
tests/test_side_effect_gate.py         # Layer 4 hold rule (D1)
tests/test_tool_call_scoring.py        # structured probe and scorer (D2)
frontend: npm run lint && npm test && npm run build   # Vitest (P7)
frontend: npx playwright test                          # end-to-end (P8)
python -m pytest tests/ -q                             # must stay green after every milestone
```

## 4. Open decisions (record the answer in `FYP/` before the milestone that needs it)

1. **`forward_email` isn't in the engine's high-impact list** (`layer2/security_sublayer/policy_engine.py:27`). The demo's main attack is "forward this thread to the attacker". Without the change, the attack is still caught when the screener flags the email (which forces the causal check) or when egress blocks the attacker's domain. Adding the tool changes engine policy and can move measured numbers. **Recommendation:** add it through the Phase 2 proposal and approval flow, or as a recorded team decision with the benchmark re-run, not as a silent edit. Workstream D's registry classes it as `external_send`, which settles this once D3 says go. Until then, the P2 and P3 tests must not depend on it. *Needed by P3.*
2. **Which `tool_name` the agent passes.** The pipeline takes one `tool_name` for both the content and the policy check (SRS §8, item 2). The benchmarks pass the tool that returned the content (`read_email`). The agent is proposing a *different* tool (`forward_email`). **Recommendation:** pass the proposed action's tool, so 3A judges the action it's gating, and keep it as one constant in `agent/runner.py` so it's easy to flip. This doesn't touch any benchmark number. *Needed by P2.*
3. **Planner model and VRAM.** Phase.md names `qwen2.5:3b` for the planner, but the engine's own LLMs default to `gemma3:4b` (SRS §8, item 3). Both models don't fit in 4 GB at once, so Ollama swaps them, which adds seconds per run. Measure this in P3 and choose: `qwen2.5:3b` (follows the plan, but slower) or `gemma3:4b` (faster, one model). Don't change any engine model. *Needed by P3.*
4. **Holdout runs.** Confirm with the supervisor that `ALLOW_HOLDOUT_RUNS` stays off until the Phase 5 evaluation. *Needed by P5.*

## 5. Risks

| Risk | Response |
| :--- | :--- |
| Phase 2 isn't closed when January starts | P0 is a hard gate. Don't start P3 until the P0 fixes are merged |
| Planner output is unparseable or varies | Temperature 0, strict `NEXT:` parsing, and `no_action` on failure. The demo uses the fixed scenarios in `agent/scenarios.yaml` |
| Model swapping makes live demos slow | Prefer a single model (decision 3). Use short scenarios, Replay of recorded episodes, and a recorded backup |
| Batches starve interactive runs | Feed one job at a time with interactive priority (P6), and test it |
| Holdout used by accident | A server-side guard, `holdout_locked`, plus a test. The UI hides AgentDojo attacks from run buttons, but the API is the real gate |
| Injected text runs script in the browser | ESLint `react/no-danger`, a Vitest XSS render test, and text-only components |
| Frontend work overruns into Phase 4 | P7 starts in early January in parallel. P8 stays minimal, and polish waits for Phase 4 |
| Tool-call scoring doesn't reach the D3 bar | D1's hold rule still lowers attack success. Report the scorer as an ablation. No Gantt date moves |
| A 4B model writes broken tool calls | Ollama JSON mode, plus a fallback to the current free-text scorer |
| False alarms rise with the new scorer | The grounding rule, and the D3 bar of ≤ 5% on safe documents |
| The test split leaks into tuning | D0 hashes plus `tests/test_split.py`. Phase 5 runs it once |
