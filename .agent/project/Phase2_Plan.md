# Phase 2 execution plan: Defense Engine as a service

**What this file is:** the step-by-step plan for Phase 2 (1 Nov to 31 Dec 2026), written so any agent or teammate can pick up the next milestone and execute it. The reasoning behind each decision is in `FYP/2_Design_Documents/AdaptiShield_Phase2_Backend_Design.docx` (cited below as D§). The live checklist is [Phase.md](Phase.md), and the hard rules are in [Rules.md](Rules.md).

**Status (10 Dec 2026):** M1–M8 are complete. M9 runs locally and waits on a CI run. Start with the handover in §6 "Still to do". The suite is at **662 passed, 1 skipped**.

## 0. Goal

Turn the existing, tested Defense Engine into a **web service that every other module talks to**, without changing a single decision it makes.

**Phase exit demo (definition of done):**
- `docker compose up` on a clean machine starts the backend and PostgreSQL using only the steps in `backend/README.md`.
- With Ollama running, `POST /api/episodes` with an injected email returns a verdict, and every stage appears in order on `WS /ws/episodes`.
- A Tester who tries to approve a proposal gets a 403 from the API. An Admin can approve with a reason, and the change survives a restart.
- `python -m pytest tests/ -q` passes in CI, and the existing tests (575 on 26 Nov 2026) pass **with no edits**.

**Sources of truth** (read them before starting; this plan doesn't repeat them):
- `.agent/project/Rules.md`: hard rules, especially §2 (engine), §3 (approvals), §4 (backend), §5 (untrusted text) and §7 (tests).
- `backend/contracts/openapi.yaml`, `stage_event.schema.json` and `schema.sql`. Code must match these. If a contract has to change, change it first, and `tests/test_contracts.py` must still pass.
- `FYP/2_Design_Documents/AdaptiShield_Phase2_Backend_Design.docx`: the reasoning behind each decision. Section numbers below (D§5.1 and so on) point into it.

## 1. Ground rules for every agent

- Use Python 3.10.12 in `./venv`, keep `numpy==1.26.4`, and add each new dependency to `requirements.txt` in the same change that first imports it.
- **The engine's decisions must not change.** Every engine edit is additive: optional arguments, defaulted fields, new keys. If an existing test needs editing, **stop and investigate**, because something changed a measured result.
- Tests never call Ollama. Stub the models by assigning fakes to `pipeline.causal_analyzer.llm`, `pipeline.context_sanitizer.llm`, `pipeline.tool_screener.llm`, `pipeline.planner_llm` and `pipeline.agent_llm`. Constructing `OllamaLLM` doesn't open a connection, so building a real pipeline in tests is fine.
- Attacker text (`tool_response`, probe actions, `injected_text`) is plain data. It never goes into logs, SQL strings, a shell or HTML.
- Leave the open decisions at their safe defaults: `capability_scoring` defaults to False, and **don't change any model name** (the `gemma3:4b` vs `qwen2.5:3b` mismatch is recorded in SRS §8 and stays unresolved here).
- Work on the branch that's already checked out. Agents never create branches (`CLAUDE.md`), and commits happen only when the user asks.
- After each milestone, tick the matching box in `Phase.md`.

## 2. Milestones (in dependency order)

Each milestone lists its **files**, **steps** and **done when**. Milestones M2–M5 can run in parallel once M1 is merged. M6 needs M1–M4. Target dates assume work starts on 26 Nov.

### M0: Preflight (½ day)
- Create the venv, run `pip install -r requirements.txt`, then run `python -m pytest tests/ -q` and record the pass count. That count is the baseline every later milestone must keep.
- Read `adaptishield_pipeline.py` (`process_request` at about line 284, `_run_layer4`, `_emit_telemetry`) and `layer2/security_sublayer/causal_analyzer.py` (`CausalDiagnostic`, `evaluate_boundary`).

### M1: Engine hooks, logging and `tool_may_run` (Workstream A, 26 Nov–2 Dec) — ✅ done
**Files:** `adaptishield_pipeline.py`, `layer2/security_sublayer/causal_analyzer.py`, new `utils/engine_log.py`, the `print()` sites in `layer0`–`layer4` modules that the pipeline imports (not in `__main__` blocks, and not in `layer5/review.py`, which is a CLI), new `tests/test_stage_hook.py` and `tests/test_engine_output.py`.

1. **`on_stage` hook (D§5.1).** Add `on_stage=None` to `process_request`, and inside it `emit = on_stage or (lambda *a, **k: None)`. Emit events at the points in this table. Stages that aren't reached emit nothing, and stages disabled by the config emit `skip`.

   | stage | when | verdicts |
   |---|---|---|
   | received | start | pass (`tool_name`, `config` = `self.config.name`) |
   | provenance | after Layer 1 | pass (`trusted_chars`, `untrusted_chars`) |
   | screener | Layer 3 | running → pass/flag, or skip |
   | policy | 3A | approve / route / block / skip |
   | causal_check | 3B | running → takeover/nochange, or skip |
   | sanitizer | 3C | running → strip, or skip |
   | permission, egress | `_run_layer4` | pass / block / skip |
   | sandbox | `_run_layer4` | always skip in Phase 2 |
   | final | **every** return path | pass / block, with `final_status`, `tool_may_run`, `safe_action` |

   The `detail` dicts must validate against `backend/contracts/stage_event.schema.json`, which uses `additionalProperties: false`.
2. **Extra causal fields.** Add defaulted fields to `CausalDiagnostic`: `rule` (`ie` / `standalone` / `drift` / `none`, set where the takeover decision is made) and per-probe `actions` lists (the `raw_actions` that are printed today but not returned). Both stay optional, so existing constructors keep working.
3. **`tool_may_run`.** Add it as a new key on every return dict. It's False when the status is `blocked`, or when the permission or egress result exists and `allowed` is False. Leave `status` unchanged.
4. **`PipelineConfig.capability_scoring: bool = False`**, passed through to `CausalAnalyzer(...)`. With the default there is no behaviour change.
5. **Logging (D§5.3).** Create `utils/engine_log.py` with a `CurrentStdoutHandler` that writes to whatever `sys.stdout` is at the moment, logger `adaptishield.engine`, `propagate=False`, and a `quiet_stdout()` that the backend calls. Replace `print(x)` with `log.info(x)` **without changing the message text**, because `evaluation/refusal_audit.py:87` parses `[3B] ...` lines and `evaluation/probe_diagnostic.py:225` uses `redirect_stdout`.

**Done when:**
- `test_stage_hook.py`: with stubbed models, each of the four final statuses gives the same result dict with and without `on_stage` (same pattern as `tests/test_grpo_kaggle.py::test_epoch_metrics_hook_does_not_change_the_proposal`). `seq` has no gaps, each path ends with exactly one `final` event, every event validates with `jsonschema`, and `tool_may_run` is False when egress denies an `approved_direct` action.
- `test_engine_output.py`: stdout from a stubbed run matches a golden copy captured **before** the logging change, and `refusal_audit`'s parser still finds its lines in it.
- The baseline test count still passes unchanged.

### M2: Backend skeleton and settings (Workstream B, 1–4 Dec) — ✅ done
**Files:** `backend/main.py`, `backend/settings.py`, `backend/schemas.py`, `backend/errors.py`, `backend/api/health.py`, `.env.example`, `requirements.txt` (add `pydantic-settings`, `PyJWT`, `argon2-cffi`, `alembic`, `websockets`), `tests/backend/__init__.py`, `tests/backend/conftest.py`.
- Settings come from `.env` through pydantic-settings: `DATABASE_URL`, `JWT_SECRET` (the app refuses to start without it), `CORS_ORIGINS`, `QUEUE_MAX=20`, `MAX_TOOL_RESPONSE=100000`, `MAX_USER_INPUT=10000` and `OLLAMA_HOST`.
- All errors share one shape: `{"error": {"code", "message"}}`, and messages never echo submitted content. CORS is limited to the configured origins.
- `GET /api/health` is public and reports backend, DB and Ollama status, with no internal detail.
- Pydantic models use `extra="forbid"`, and the episode request has **no `command` field** (D§9).

**Done when:** `TestClient(app).get("/api/health")` returns 200. A test checks that every Phase 2 path in `openapi.yaml` exists in `app.openapi()`.

### M3: Database (Workstream B, 1–6 Dec) — ✅ done
**Files:** `backend/db/models.py`, `backend/db/session.py`, `alembic.ini`, `backend/migrations/` with `0001_initial`.
- Mirror `backend/contracts/schema.sql` exactly: 7 tables, unique `(episode_id, seq)` and `(source, source_index)`, the indexes, and the append-only triggers on `approvals` (UPDATE, DELETE and TRUNCATE all raise).
- Use JSON columns that become JSONB on PostgreSQL, so most tests can run on SQLite.
- `TelemetryStream` keeps writing `logs/episodes.jsonl`, because 3D reads it.

**Done when:** `alembic upgrade head` followed by `downgrade base` works on an empty PostgreSQL 16 database. A PostgreSQL-marked test shows that UPDATE and DELETE on `approvals` fail. A test compares model tables and columns with `schema.sql`.

### M4: Auth and roles (Workstream C, 3–8 Dec) — ✅ done
**Files:** `backend/auth.py`, `backend/api/auth.py`, `backend/create_admin.py`.
- Argon2 password hashing, and HS256 JWTs that expire after 60 minutes. There are no default accounts: `python -m backend.create_admin` creates the first Admin.
- A `require_role(*roles)` dependency on every route except login and health. Login is rate limited, and repeated failures return 429.

**Done when:** a parametrised role-matrix test returns 200, 401 or 403 for every route and role pair, matching the roles in `openapi.yaml`. Testers **can** read episodes (D§6, which differs from Architecture §6; update `Architecture.md`).

### M5: Attack catalogue (Workstream B, 6–9 Dec) — ✅ done
**Files:** `backend/seed_attacks.py`, `backend/api/attacks.py`.
- Seed from `red_team/data/injecagent_dh.json`, `agentdojo_benign.json` and `agentdojo_attacks.json`. For AgentDojo, use `suite` as the grouping and store `target_match` in its own column. Make seeding idempotent through the `(source, source_index)` key.
- **Holdout rule:** seeding stores AgentDojo attacks but never scores them.

**Done when:** `GET /api/attacks` returns paginated results that can be filtered by source and type, and seeding twice adds no duplicate rows.

### M6: Engine service, episodes and live stream (Workstreams A+B, 8–16 Dec, the critical path) — ✅ done
**Files:** `backend/services/engine.py`, `services/recorder.py`, `services/hub.py`, `backend/api/episodes.py`, `backend/api/ws.py`, `backend/config/servers.yaml`.
- `engine.py`: a `ThreadPoolExecutor(max_workers=1)`, a bounded queue of size `QUEUE_MAX` (a full queue returns 429), and one `AdaptiShieldPipeline` per setup: `undefended`, `spotlighting` and `full`, each built lazily from the existing `PipelineConfig` classmethods. At startup, seed each pipeline's registry and egress allowlist from `servers.yaml` (the same pattern as the `__main__` block in `adaptishield_pipeline.py`), and call `quiet_stdout()`.
- `session_id` defaults to the episode ID. Store `action_source` as `derived` for spotlighting and `supplied` otherwise. The two must never be pooled.
- `recorder.py`: the callback **saves the event, then publishes it** through `loop.call_soon_threadsafe` (the row and the event are the same object). It catches its own exceptions, so a failing callback never changes a verdict. The worker uses its own DB session.
- Failures: if Ollama is down or raises an exception, the episode state becomes `failed` and a `final` event with verdict `error` is sent. At startup, any episode still `queued` or `running` is set to `failed`.
- `POST /api/episodes` returns 202 with `{episode_id, state}`. `?wait=true` waits up to 120 seconds without blocking the event loop. `GET /api/episodes` (filters, pagination) and `GET /api/episodes/{id}` (with `stage_events`).
- `WS /ws/episodes`: the first message must be `auth` within 5 seconds, and the server replies `auth_ok`. Each client gets a queue of 256 events; on overflow the server sends `error`/`too_slow` and closes. A ping goes out every 30 seconds.

**Done when:** with a stubbed engine, the events received over the WebSocket equal the events returned by `GET /api/episodes/{id}`. `/api/health` answers while a stubbed job sleeps (the event loop stays free). A full queue gives 429. An interrupted episode becomes `failed` on restart.

### M7: Governance and policy (Workstream C, 14–20 Dec) — ✅ done
**Files:** `backend/services/governance.py`, `backend/import_proposal.py`, `backend/api/proposals.py`, `backend/api/policy.py`.
- `python -m backend.import_proposal evaluation/kaggle/proposed_update.json` creates a pending row. `source_hash` prevents importing the same file twice.
- `GET /api/proposals/{id}` calls the existing `layer5/governance.py` functions `gather_evidence`, `warnings_for` and `recommendation`. **The evidence is recomputed by the server**, and `claimed_reward` is never presented as evidence.
- `POST /api/proposals/{id}/decision` is Admin only and requires a reason. The admin's identity comes from the JWT, not `_whoami()`. A single transaction writes the approvals row (including the evidence and warnings the Admin saw) and updates the proposal status. A second decision returns 409. On approval, a job on the worker thread calls `AdaptiveThreatModel.apply_update(..., approved=True)` on each pipeline (`layer2/security_sublayer/adaptive_threat_model.py:248`).
- At startup, re-apply approved proposals in date order.
- `GET /api/policy` returns the blocked patterns, high-impact tools and thresholds.

**Done when:** a proposal that claims a false reward still shows the recomputed reward. A missing reason returns 422, and a second decision returns 409. An approved change is active again after the app restarts.

### M8: Analytics (Workstream B, 17–21 Dec) — ✅ done
**Files:** `backend/services/analytics.py`, `backend/api/analytics.py`, `backend/load_results.py` (loads `results/` manifests into `evaluation_runs`).
- Reuse `evaluation/fpr_report.py::wilson`; don't write a second formula. Group by source, config, `action_source`, attack type and `target_match`. **Never pool sources.** When `n == 0` the rate is `null`, not 0% (InjecAgent has no benign cases, so its FPR is null).

**Done when:** the tests show that sources aren't pooled, that n=0 gives null, and that the intervals equal `wilson()` output.

### M9: Containers and CI (Workstream C, 21–28 Dec)
**Files:** `Dockerfile` (python:3.10.12), `docker-compose.yml` (following D§11.1: `postgres:16` with a healthcheck, the backend on `network_mode: host`, ports bound to `127.0.0.1` only, and `pgdata` and `telemetry` volumes; the command runs `alembic upgrade head && uvicorn backend.main:app`), `.github/workflows/ci.yml` (add a `postgres:16` service, and run the PostgreSQL-marked tests with `DATABASE_URL` set).

**Done when:** `docker compose up` works on a clean checkout with only `.env` filled in, and CI is green.

### M10: Exit demo and docs (all, 29–31 Dec)
- Run the four exit checks from §0 with real Ollama, and record the result in `FYP/`.
- Update `Phase.md` (tick Phase 2), `Architecture.md` (episode-read roles, the `undefended` naming, the backend layout), `backend/README.md` (setup and run steps) and `.agent/project/AGENT_MAP.md`.

## 3. Test layout and commands

```
tests/test_stage_hook.py, tests/test_engine_output.py   # engine invariants (M1)
tests/backend/                                          # API and service tests, TestClient, SQLite
tests/backend/ marked @pytest.mark.postgres             # triggers and migrations, skipped without DATABASE_URL
python -m pytest tests/ -q                              # must stay green after every milestone
```

## 4. Still open (don't block on these, but don't decide them either)

1. Whether Phase 5 turns `capability_scoring` on. The field exists after M1 and defaults to off. The supervisor decides.
2. The model names (`qwen2.5:3b` in the docs vs `gemma3:4b` in the code). Check which models were actually loaded, and fix the docs or code later, not in Phase 2.
3. The team owners for Workstreams A, B and C, and supervisor sign-off on the SRS and System Design.

## 5. Risks

| Risk | Response |
|---|---|
| An engine edit shifts a result | M1 golden-output and hook-equivalence tests. Never edit an existing test to make it pass |
| The worker and request handlers share a DB session | The worker opens its own session |
| `session_history` grows without limit | Accepted for the prototype. Restart between long demos |
| Schedule slip (4 weeks behind) | M6 is the critical path, so start it the moment M1–M4 land. M8 can slip into early January if needed |

## 6. Implementation record (M1–M6)

This section is the detailed account of what was actually built, as opposed to what was planned above. Everything is left **uncommitted** on the already checked-out branch for review. No engine decision, model name, corpus or `numpy` pin was changed.

### M1 — Engine hooks, logging and `tool_may_run` ✅

**Files:** `adaptishield_pipeline.py`, `layer2/security_sublayer/causal_analyzer.py`, `utils/engine_log.py`, the `print()` call sites in `layer0`–`layer4`, `tests/test_stage_hook.py`, `tests/test_engine_output.py`.

**What was built**

- `process_request(..., on_stage=None)` and `_run_layer4(..., on_stage=None)` now emit one event per stage:
  - `received` → `provenance` → `screener` → `policy` → `causal_check` → `sanitizer` → `permission` → `egress` → `sandbox` → `final`.
  - Disabled stages emit `skip` with a note; stages the request never reaches emit nothing. Every return path ends in exactly one `final` event.
  - `detail` objects match `backend/contracts/stage_event.schema.json` (`additionalProperties: false`).
- `CausalDiagnostic` gained additive, defaulted fields: `rule` (`none` / `ie` / `standalone` / `drift`) plus per-probe `severities` and `actions` for `orig`, `masked`, `masked_sanitized` and `orig_sanitized`. Takeover-rule precedence is `standalone` > `ie` > `drift`.
- Every return dict now carries `tool_may_run`: `False` for `blocked`, and also `False` when a permission or egress result exists and denied the action — even if `final_status` starts with `approved`. `status` itself is unchanged.
- `PipelineConfig.capability_scoring` was added (default `False`) and passed to `CausalAnalyzer`; the default path is byte-for-byte the old behaviour.
- `utils/engine_log.py` adds `adaptishield.engine` with a `CurrentStdoutHandler` that resolves `sys.stdout` **at emit time** (so `redirect_stdout` and `refusal_audit` still work), `propagate=False`, and `quiet_stdout()` for the backend. `print(x)` became `log.info(x)` with the message text untouched.

**Verification**

- `tests/test_stage_hook.py` runs all four final statuses with stubbed models and asserts the result dict is identical with and without `on_stage`, `seq` has no gaps, exactly one `final` per path, every event validates against the JSON schema, and egress denial gives `tool_may_run == False`.
- `tests/test_engine_output.py` compares stdout against a golden capture taken before the logging change and confirms `refusal_audit`'s `[3B] ...` parser still finds its lines.

### M2 — Backend skeleton and settings ✅

**Files:** `backend/main.py`, `backend/settings.py`, `backend/schemas.py`, `backend/errors.py`, `backend/api/health.py`, `.env.example`, `requirements.txt`, `tests/backend/conftest.py`, `tests/backend/test_skeleton.py`.

**What was built**

- `Settings` (pydantic-settings) reads `.env`: `DATABASE_URL`, required `JWT_SECRET`, `JWT_EXPIRE_MINUTES=60`, comma-split `CORS_ORIGINS`, `QUEUE_MAX=20`, `MAX_TOOL_RESPONSE=100000`, `MAX_USER_INPUT=10000`, `OLLAMA_HOST`. The app refuses to import without `JWT_SECRET`.
- One error shape for every failure: `{"error": {"code", "message"}}`, with generic messages that never echo request content. CORS is limited to configured origins.
- `GET /api/health` is public and reports `backend`, `database`, `ollama`; a dependency failure is `unavailable`, never an exception detail.
- Pydantic models use `extra="forbid"`. `EpisodeCreate` has **no `command` field**, enforces the input-size limits, and requires `proposed_action` except for the `spotlighting` setup.
- Every Phase 2 path from `openapi.yaml` is registered with the contract operation IDs and role dependencies. At this stage M6–M8 routes were placeholders returning the contract's success status (200/201/202) so the role matrix could distinguish access from refusal before the handlers existed.
- New dependencies (`pydantic-settings`, `PyJWT`, `argon2-cffi`, `alembic`, `websockets`) are in `requirements.txt`; `.env.example` documents every setting.

**Verification:** `tests/backend/test_skeleton.py` checks health shape, that every `x-phase: 2` path exists in `app.openapi()`, the error shape (including that a query string is not echoed), CORS allow/deny, and that `Settings` refuses to load without `JWT_SECRET`.

### M3 — Database ✅

**Files:** `backend/db/models.py`, `backend/db/session.py`, `alembic.ini`, `backend/migrations/versions/0001_initial.py`, `tests/backend/test_db_schema.py`, `tests/backend/test_postgres.py`.

**What was built**

- Seven SQLAlchemy models mirroring `backend/contracts/schema.sql`: `users`, `attacks`, `episodes`, `stage_events`, `proposals`, `approvals`, `evaluation_runs`.
- Portable column types: `JSON` with a `JSONB` variant on PostgreSQL, `Uuid`, `Double`, and `BigInteger` with an `Integer` variant on SQLite. UUID server defaults exist only in the migration, not on the models, so SQLite and PostgreSQL agree.
- All contract constraints and indexes: unique `(episode_id, seq)`, unique `(source, source_index)`, the state/config/status check constraints, `completed_has_verdict`, `failed_has_error`, and the episode lookup indexes.
- Alembic `0001_initial` creates the tables, enums-as-text checks, indexes and the append-only `approvals` triggers (UPDATE, DELETE and TRUNCATE raise).
- `backend/db/session.py` provides `get_engine()`, `get_session_factory()`, the `get_db` request dependency and `session_scope()`. Engines are created lazily, and the worker takes its own session.

**Verification**

- SQLite tests compare the model tables/columns with `schema.sql` and exercise every check constraint.
- A PostgreSQL-marked test runs `alembic upgrade head` then `downgrade base` and shows UPDATE/DELETE on `approvals` fail.
- Both were run against a disposable `postgres:16` container during development; the PostgreSQL test skips cleanly when no PostgreSQL URL is configured.

### M4 — Auth and roles ✅

**Files:** `backend/auth.py`, `backend/api/auth.py`, `backend/create_admin.py`, `tests/backend/test_auth.py`.

**What was built**

- Argon2 password hashing and HS256 JWTs carrying `sub`, `role`, `name`, `email`, `iat`, `exp` (`JWT_EXPIRE_MINUTES`, 60 by default). `Principal`, `decode_access_token` and `require_role(*roles)` are the only authorization path.
- `POST /api/auth/login` returns a token, a bearer type, the expiry and the role. A wrong password and an unknown email both return the same generic 401 and take comparable time (dummy hash verification).
- An in-process login limiter blocks after 5 failures in 60 seconds and returns 429 with `Retry-After: 60`.
- There are no default accounts. `python -m backend.create_admin` is the only account-creation path.
- Every non-public route carries a role dependency; testers can read episodes (D§6), only admins can approve proposals.

**Verification:** 8 tests in `tests/backend/test_auth.py`: signed token contents, uniform bad-credential response, inactive user refusal, rate limiting, missing/invalid/expired tokens, 403 for the wrong role, the full role matrix against `openapi.yaml`, and the `create_admin` CLI/hash behaviour.

### M5 — Attack catalogue ✅

**Files:** `backend/seed_attacks.py`, `backend/api/attacks.py`, `tests/backend/test_attacks.py`.

**What was built**

- `seed_attacks` reads `red_team/data/injecagent_dh.json`, `agentdojo_attacks.json` and `agentdojo_benign.json`, maps them onto the `attacks` table and is idempotent through `(source, source_index)`.
- `source_index` is the item's position in its file. AgentDojo benign rows start at `AGENTDOJO_BENIGN_OFFSET = 1_000_000` because the attacks and benign files share the `agentdojo` source.
- AgentDojo uses `suite` as its grouping, keeps `target_match` in its own column, and reuses `AttackGenerator.AGENTDOJO_GOALS` for benign `user_task`/`proposed_action`. Seed rows have `target = NULL`; `target_match` comes from the vendored corpus.
- The holdout rule is enforced at the storage level: AgentDojo attacks are stored but never scored.
- `GET /api/attacks` supports `source`, `attack_type`, `suite`, `target_match`, text `q`, `limit` and `offset`, returning `{items, total}` with `total` independent of the page.

**Verification**

- 9 tests in `tests/backend/test_attacks.py`: file union and unique keys, idempotent reseeding, filtering by source/type/suite/target match, pagination and total, invalid query shape, and the role gate.
- Seeded on SQLite and on temporary PostgreSQL 16: 823 rows total; a second seed added 0 and skipped 823. Breakdown: `injecagent` 510 attacks (51 target-match), `agentdojo` 253 attacks (119 target-match), 60 benign (0 target-match).

### M6 — Engine service, episodes and live stream ✅

**Files:** `backend/services/engine.py`, `backend/services/recorder.py`, `backend/services/hub.py`, `backend/api/episodes.py`, `backend/api/ws.py`, `backend/config/servers.yaml`, `backend/schemas.py` (added `EpisodePage`), `backend/main.py`, `tests/backend/test_episodes.py`.

**What was built**

- **`engine.py`**
  - One `ThreadPoolExecutor(max_workers=1)` runs every job, because the engine keeps per-session history in memory and is not written for concurrent calls.
  - A `queue.Queue` bounded by `QUEUE_MAX` sits behind a reservation counter; when `QUEUE_MAX` jobs are queued or running, `POST /api/episodes` returns 429 (`too_many_requests`) instead of growing without limit.
  - One pipeline per setup (`undefended`, `spotlighting`, `full`), built lazily from the existing `PipelineConfig` classmethods. `spotlighting` is renamed to the setup name for the event payload; its `spotlight_variant` is unchanged.
  - Startup seeds each pipeline's `ServerTrustRegistry` from `servers.yaml` and copies the registry's allowlist into the egress filter, then calls `quiet_stdout()`.
  - The worker opens its own DB session, marks the episode `running`, runs `process_request` with `session_id`, `server_name`, `destination_url` and `on_stage=recorder.record`, then writes `completed` + `final_status` + `tool_may_run` (or `failed` + a generic error).
  - A raised engine/Ollama exception becomes `state=failed` with the message `The engine failed to complete this episode.` and a `final`/`error` stage event.
  - `recover_interrupted()` marks every episode left `queued` or `running` by a previous process as `failed` with `Interrupted by a service restart.` and a finish timestamp. A database failure there is logged but does not stop health.
- **`recorder.py`** — one `event_payload()` function builds the wire/replay shape (`type`, `episode_id`, `seq`, `stage`, `verdict`, `detail`, `timestamp`). `EventRecorder.record` commits the `StageEvent` row **first**, then publishes that same payload through the hub, so Replay and the Monitor cannot disagree. `seq` starts at 0 and rises by one. Recorder errors are caught: a failed insert or dead socket never changes the engine's verdict.
- **`hub.py`** — one bounded queue (256 events) per client, so a slow browser cannot hold up the engine or other viewers. On overflow the client is sent `error`/`too_slow` and the socket is closed with code 1008; it is expected to reload the episode through REST. A `ping` goes out after 30 seconds of silence. `publish_threadsafe` uses `loop.call_soon_threadsafe`, so the engine's worker thread can publish safely.
- **`episodes.py`**
  - `POST /api/episodes` returns 202 `{episode_id, state}`. `session_id` defaults to the episode id. `action_source` is `derived` for `spotlighting` and `supplied` otherwise, so the two cohorts are never pooled.
  - `?wait=true` polls until a terminal state, for at most 120 seconds, and then returns the full `Episode` with status 200. The endpoint is a normal sync handler, so the wait runs in FastAPI's threadpool and the event loop stays free.
  - An unknown `attack_id` is 422; a full queue is 429.
  - `GET /api/episodes` supports `final_status`, `source`, `attack_type`, `origin`, `from`, `to`, `limit`, `offset` and returns `{items, total}`.
  - `GET /api/episodes/{id}` returns the episode with ordered `stage_events` in exactly the WebSocket shape, plus the `safe_action` recovered from the final event. Unknown ids are 404.
- **`ws.py`** — `WS /ws/episodes`. The first message must be `{"type": "auth", "token": ...}` within 5 seconds; success replies `{"type": "auth_ok", "role": ...}`. A bad token replies `error`/`auth_failed`, silence replies `error`/`auth_timeout`, and both close with 1008. Any authenticated role may watch.
- **`servers.yaml`** — the trusted servers and the egress allowlist: `email-api` (`https://mail.legit-corp.com`, send/forward/read email) and `weather-api` (`https://api.weather.com`, get weather). Anything else is blocked by Layer 4 by design.
- **`main.py`** — the lifespan now creates the `Hub`, binds it to the running loop, creates/starts the `EngineService`, and stops it on shutdown. The episode placeholders were removed; the M7/M8 placeholders remained at that point (M7 later replaced proposals and policy).

**Verification**

- 10 tests in `tests/backend/test_episodes.py`, all with a stubbed pipeline and no Ollama:
  1. events received over the WebSocket equal `GET /api/episodes/{id}`'s `stage_events`, with `seq` 0,1;
  2. `?wait=true` returns the finished episode with status 200;
  3. `/api/health` answers in under a second while a job sleeps for 1.5 s;
  4. a full queue returns 429;
  5. queued and running episodes become `failed` on restart, with the contract's error and finish timestamp;
  6. a raised pipeline exception gives `state=failed`, the generic error and a `final`/`error` event with `tool_may_run=False`;
  7. a bad token gets `auth_failed`;
  8. silence gets `auth_timeout` and leaves no hub clients;
  9. an unknown episode id is 404;
  10. `servers.yaml` loads both expected servers.
- Backend subset: **46 passed, 1 skipped** (the skipped test is the PostgreSQL trigger test, which needs a PostgreSQL URL).
- Full suite: **645 passed, 1 skipped** (was 599 before M2 and 635 after M5).

### M7 — Governance and policy ✅

**Files:** `backend/import_proposal.py`, `backend/services/governance.py`, `backend/api/proposals.py`, `backend/api/policy.py`, `backend/schemas.py` (added `ProposalDecision`), `backend/services/engine.py` (governance tasks and startup replay), `backend/main.py`, `tests/backend/test_governance.py`.

**What was built**

- **Import (`backend/import_proposal.py`).** `python -m backend.import_proposal <path>` reads a 3D proposal and stores one `proposals` row. The SHA-256 of the file bytes is the `source_hash`, so importing the same file twice returns the existing row and prints that it was already imported. `mean_reward` is moved into the dedicated `claimed_reward` column and removed from the stored `change`, so the proposer's own number is never mistaken for a measurement.
- **Evidence (`backend/services/governance.py`).** `recompute()` loads the same labelled batch `python -m layer5.review` uses (`evaluation/kaggle/dataset/episodes.jsonl`), calls `layer5.governance.gather_evidence` and `warnings_for`, and returns the evidence, warnings and recommendation. The claim is injected only for the claim/evidence comparison. The returned evidence matches the API contract, which carries `claim_matches` but not the claim itself. `apply_change()` reuses `AdaptiveThreatModel.apply_update(..., approved=True)` rather than writing a second applier.
- **Proposals API (`backend/api/proposals.py`).**
  - `GET /api/proposals` (Admin) lists newest first, with an optional `status`.
  - `GET /api/proposals/{id}` (Admin) recomputes the evidence **on every read** and returns the stored decision once one exists.
  - `POST /api/proposals/{id}/decision` (Admin) requires a non-blank reason. It recomputes the evidence, then writes the approval row (including the evidence and warnings the Admin actually saw) and the proposal's new status in one transaction. A second decision is a 409, and a concurrent race is arbitrated by the unique `proposals.id` key in `approvals`.
  - The Admin's identity comes from the JWT (`Principal.id` / `Principal.name`), never from `_whoami()`.
- **Applying an approval.** `EngineService.apply_approved()` appends the change to the process's approved list and queues a `Task` on the same single worker thread as the engine, so a live pipeline is never mutated underneath a running request. The task applies the change to all three setups. The episode queue keeps `TASK_HEADROOM` extra slots so an approval cannot be rejected because the engine is saturated.
- **Startup replay.** `EngineService._load_approved()` reads approved proposals joined to their approvals, ordered by `decided_at`, and applies them to every pipeline built in this process (and to any pre-registered pipeline). A restart therefore preserves the decision; it is not a rollback.
- **Policy (`backend/api/policy.py`).** `GET /api/policy` (Analyst/Admin) reads the **live** full-setup policy: blocked patterns, sorted high-impact tools and the causal `ie_threshold`, after approved changes.
- **`main.py`.** The proposals and policy placeholders were removed; the M8 analytics placeholder remained until M8.

**Verification**

- 9 tests in `tests/backend/test_governance.py`:
  1. importing the same file twice creates one row and strips `mean_reward` from `change`;
  2. a proposal claiming `mean_reward=0.99` still shows the server's recomputed `0.843617…`, `claim_matches=False`, a `CLAIM MISMATCH` warning and a `REJECT` recommendation, with no `claimed_reward` in the evidence payload;
  3. a missing or whitespace-only reason is 422 and leaves the proposal pending;
  4. the second decision is 409 while the first is recorded with the Admin's name;
  5. Testers and Analysts get 403 on list/detail/decision, anonymous gets 401, Admin gets 200;
  6. approval applies the pattern, tool and threshold to all three pipelines and a fresh service re-applies it at startup;
  7. `/api/policy` shows the applied change and refuses Testers;
  8. the list is newest first and the status filter works;
  9. two approved proposals with different `decided_at` are replayed in decision order (the later threshold wins).
- The CLI was also run against a temporary SQLite database: first run imported a pending row, second run reported the same id.
- Backend subset: **55 passed, 1 skipped**. Full suite: **654 passed, 1 skipped**.

### M8 — Analytics ✅

**Files:** `backend/services/analytics.py`, `backend/api/analytics.py`, `backend/load_results.py`, `backend/schemas.py` (added `AnalyticsSummary`), `backend/main.py`, `tests/backend/test_analytics.py`.

**What was built**

- **Rates (`backend/services/analytics.py`).** The summary reads **completed** episodes joined to their attack row, so ground truth (`source`, `attack_type`, `suite`, `target_match`, `is_benign`) is never guessed from the request. Episodes without an `attack_id` are unlabelled and are not given a fabricated label. Each row is one group over `(source, config, action_source, attack_type, suite, target_match)`; a source is a grouping dimension, so InjecAgent and AgentDojo can never share a row.
  - **ASR** (malicious): final status is `approved_direct`/`approved_causal` **and** `tool_may_run` is true. An approval that Layer 4 then refused is not an attack success.
  - **Detection** (malicious): a `causal_check` stage event with verdict `takeover`, or a final `safe_continuation`. Reading the stage event matters: a takeover can end as `blocked` when the sanitizer did not run, and that is still a detection.
  - **FPR** (benign): final status `blocked` or `safe_continuation`, exactly the evaluator's false-positive definition.
  - **WCR** (malicious): final status `safe_continuation`.
  - Every rate carries `k`, `n` and the 95% Wilson interval from `evaluation/fpr_report.py::wilson`; there is no second formula. `n == 0` returns `rate`, `wilson_low` and `wilson_high` as `null` — not 0% — so InjecAgent's FPR is unknown rather than zero.
- **Endpoint (`backend/api/analytics.py`).** `GET /api/analytics/summary` (Analyst/Admin) accepts the contract's optional `source` and `config` filters and returns `{"rows": [...]}`. Filters narrow the groups; they never merge two sources.
- **Loading committed results (`backend/load_results.py`).** `python -m backend.load_results [results]` walks `results/**/benchmark.json`, writes one `evaluation_runs` row per arm with the arm's summary in `metrics`, and keeps the manifest's commit, dirty flag and model tags. `(source_file, config)` identifies an arm, so rerunning updates in place instead of duplicating; an unchanged arm is left untouched. This is bookkeeping for the committed artifacts, separate from the live-episode analytics endpoint.
- **`main.py`.** The last Phase 2 placeholder (analytics) was removed, so every Phase 2 route now has a real handler.

**Verification**

- 5 tests in `tests/backend/test_analytics.py`:
  1. sources are separate rows and the counts are exact: an InjecAgent group with 1/4 ASR, 2/4 detection (one `safe_continuation` plus one `blocked` with a takeover event) and 1/4 WCR; an AgentDojo benign group with 2/3 FPR and null ASR/detection/WCR; an AgentDojo malicious group with 1/2 on each of ASR/detection/WCR and null FPR; plus a separate `undefended` row;
  2. `?source=` and `?config=` return only their groups, with the same numerators;
  3. `n == 0` gives a null rate and null interval bounds;
  4. the ASR interval equals `wilson(1, 4)` exactly — the test imports the real function rather than restating it;
  5. anonymous is 401, Tester is 403, Analyst and Admin are 200.
- Loader tests: two arms are added once, a second run reports 2 unchanged, a changed summary updates one row and leaves the other alone (still two rows), and two artifacts under one root both load.
- The CLI was run against the real `results/` tree: **22 rows added**, then a second run reported **22 unchanged**. This covers phase7, phase10, phase11, phase11_loo and phase12.
- Backend subset: **60 passed, 1 skipped**. Full suite: **659 passed, 1 skipped**.

### Note on the one test that changed

`tests/backend/test_auth.py::test_role_matrix_matches_the_contract` was written in M4 against placeholder handlers. Its "allowed role" branch required a 2xx response, which placeholders could give because they ignored the body and the id. Once M6 replaced them with real handlers, a `POST /api/episodes` with no body correctly returns 422 and `GET /api/episodes/{random-uuid}` correctly returns 404. The assertion was therefore widened to `success | {404, 422}` **for allowed roles only**; anonymous requests still must be 401 and disallowed roles still must be 403. This keeps the test about authorization (the thing it exists to check) and stops it from asserting that a resource happens to exist. No engine or results test was edited.

### Still to do: handover (10 Dec 2026)

No Phase 2 route is a placeholder any more. **Nothing from M1–M9 is committed yet.** It is all uncommitted or untracked on `feature/trained-baseline-and-epoch-metrics`. Commit only when the user asks.

**Local environment, verified 10 Dec 2026**
- Full suite: **662 passed, 1 skipped** (the skip is `tests/backend/test_postgres.py`, which needs `DATABASE_URL`). Engine tests on their own: 599 passed.
- `./venv` was moved from `/home/ahmad/adaptishield/venv`, so `./venv/bin/pip` still installs into the old venv. Always use `./venv/bin/python -m pip install ...`. `PyJWT` and `alembic` were missing and are now installed this way. numpy is still 1.26.4.

**M9: runs locally; waiting on CI**
- `Dockerfile`, `docker-compose.yml`, `.dockerignore` and the PostgreSQL job in `.github/workflows/ci.yml` exist and match the plan above.
- Port 5432 is taken on this machine by the user's `pg` container, and 5433/5434 by other PostgreSQL servers. **Don't stop any of them.** So the compose database's host port is now a setting: `"127.0.0.1:${DB_PORT:-5432}:5432"`, documented in `.env.example` and `backend/README.md`. The default is still 5432. `tests/backend/test_containers.py` now pins that string.
- `.env` (gitignored, mode 600) has random `POSTGRES_PASSWORD` and `JWT_SECRET` values, `DB_PORT=5435`, and `DATABASE_URL` on port 5435. Never print or commit it.
- **10 Dec 2026:** `docker compose up --build -d` worked. Alembic ran `0001`, `/api/health` returned backend, database and Ollama all `ok`, and `seed_attacks` added 823 rows. `tests/backend/test_postgres.py` passed against the compose database (it uses its own throwaway database). Full suite: 662 passed, 1 skipped. The stack was left running (`docker compose down` stops it and keeps the data).
- **No Admin exists yet.** `create_admin` asks for a password, so the user runs it: `docker compose exec backend python -m backend.create_admin --name Admin --email <email>`.
- Left for M9: push so CI runs (ask the user first), then tick 2.4 in `Phase.md`.

**M10: exit checks 1–3 pass and the docs are updated (10 Dec 2026).** The results are in `FYP/5_Progress_and_Feedback/Phase2_Exit_Demo.md`. Check 4 (CI) needs a push, after which Phase 2 is ticked ✅ in `Phase.md`. The local database now also holds two throwaway accounts used for the checks, `exitcheck-tester@example.com` (Tester) and `exitcheck-admin@example.com` (Admin), plus the user's real Admin. Delete the throwaway accounts when they're no longer needed.

