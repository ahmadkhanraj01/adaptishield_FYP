# backend

**Status (10 Dec 2026):** Phase 2 milestones M0–M9 are built and tested ([Phase2_Plan.md](../.agent/project/Phase2_Plan.md)). Settings, error shape, health, the database schema and migrations, login with three roles, the seeded attack catalogue, the engine worker with live stage events, governance over HTTP and per-group analytics all exist, and no Phase 2 route is a placeholder. `docker compose up` has been run end to end, and the exit demo with real Ollama passed checks 1–3 ([FYP/5_Progress_and_Feedback/Phase2_Exit_Demo.md](../FYP/5_Progress_and_Feedback/Phase2_Exit_Demo.md)). A green CI run is still to come.

The FastAPI service that wraps the Defense Engine. It adds the REST API, the live WebSocket stream, login with three roles, and PostgreSQL storage. Decision logic stays in `layer*/` and `adaptishield_pipeline.py` ([Rules.md](../.agent/project/Rules.md) §2).

## Contracts

These files are the design every module builds against. `tests/test_contracts.py` checks that they stay valid and agree with the engine.

| File | Defines |
| :--- | :--- |
| [contracts/openapi.yaml](contracts/openapi.yaml) | Every REST endpoint, with roles and build phase |
| [contracts/stage_event.schema.json](contracts/stage_event.schema.json) | Every message on `WS /ws/episodes`, including stage events |
| [contracts/schema.sql](contracts/schema.sql) | The PostgreSQL schema that the first Alembic migration must produce |

The build plan is in `FYP/2_Design_Documents/AdaptiShield_Phase2_Backend_Design.docx`.

## API at a glance

The full contract is [contracts/openapi.yaml](contracts/openapi.yaml), and the running service documents itself at `/docs`.

| Endpoint | Roles | Purpose |
| :--- | :--- | :--- |
| `POST /api/auth/login` | Public, rate limited | Email and password for a 60-minute JWT |
| `GET /api/health` | Public | Backend, database and Ollama status |
| `POST /api/episodes` | Tester, Admin | Queue one request through the engine. Returns 202, or the finished episode with `?wait=true` |
| `GET /api/episodes`, `GET /api/episodes/{id}` | Tester, Analyst, Admin | List episodes, or one episode with all its stage events (used by Replay) |
| `WS /ws/episodes` | Tester, Analyst, Admin | Live stage events. The first message must be `{"type": "auth", "token": ...}` |
| `GET /api/attacks` | Tester, Admin | Browse the seeded InjecAgent and AgentDojo cases |
| `GET /api/proposals`, `GET /api/proposals/{id}` | Admin | Proposals, with evidence recomputed by the server |
| `POST /api/proposals/{id}/decision` | Admin | Approve or reject, with a required reason |
| `GET /api/policy` | Analyst, Admin | The live blocked patterns, high-impact tools and thresholds |
| `GET /api/analytics/summary` | Analyst, Admin | Rates per group, each with `n` and a 95% Wilson interval |

Agents must check `tool_may_run` in the result, not the status: an `approved_*` action that Layer 4 refused has `tool_may_run: false`.

## Running locally without Docker

Use this for development. It needs PostgreSQL 16 on `127.0.0.1:5432` and, for real verdicts, Ollama on `127.0.0.1:11434`.

```bash
source venv/bin/activate
cp .env.example .env          # then set JWT_SECRET and the database password
alembic upgrade head
python -m backend.create_admin --name Admin --email admin@example.com
python -m backend.seed_attacks
uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Then open `http://127.0.0.1:8000/docs`.

## Tests

```bash
python -m pytest tests/ -q                         # everything, no Ollama or PostgreSQL needed
DATABASE_URL=postgresql+psycopg2://... \
  python -m pytest tests/backend/test_postgres.py  # migrations and append-only triggers on real PostgreSQL
```

Backend tests are in `tests/backend/`. They use FastAPI `TestClient`, SQLite and stubbed models. The PostgreSQL test is skipped unless `DATABASE_URL` or `ADAPTISHIELD_TEST_POSTGRES_URL` points at PostgreSQL. CI runs it against a `postgres:16` service.

## Running with Docker Compose

Compose starts PostgreSQL 16 and the backend. Ollama is not containerised: the backend uses host networking so it can reach Ollama on `127.0.0.1:11434`.

1. Copy the example environment file and fill it in:

   ```bash
   cp .env.example .env
   ```

   Set `POSTGRES_PASSWORD`, use the same password inside `DATABASE_URL`, and set `JWT_SECRET` to a generated value:

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

2. Start the stack:

   ```bash
   docker compose up --build
   ```

   The backend waits for PostgreSQL's healthcheck, runs `alembic upgrade head`, then starts `uvicorn` on `127.0.0.1:8000`. PostgreSQL is published only on `127.0.0.1:5432`. If another PostgreSQL already uses that port, set `DB_PORT` in `.env` to a free port and use the same port in `DATABASE_URL`.

3. Check it and create the first Admin (there are no default accounts):

   ```bash
   curl http://127.0.0.1:8000/api/health
   docker compose exec backend python -m backend.create_admin \
       --name Admin --email admin@example.com
   docker compose exec backend python -m backend.seed_attacks
   ```

There is no web login page until Phase 4. To sign in now, open `http://127.0.0.1:8000/docs`, call `POST /api/auth/login` with your email and password, then paste the returned `access_token` into **Authorize**. Tokens last `JWT_EXPIRE_MINUTES` (60 by default).

PostgreSQL data lives in the `pgdata` volume and telemetry in `telemetry`. `docker compose down` keeps both; `docker compose down -v` deletes them.

Host networking is the Linux choice that keeps Ollama bound to localhost. It behaves differently on Docker Desktop: use bridge networking there, point `DATABASE_URL` at the `db` service and set `OLLAMA_HOST` to the host address. The Compose file in this repository is the Linux/host-network form from the Phase 2 design.

## Seeding the attack catalogue

After `alembic upgrade head` and a first Admin account, load the vendored corpora once:

```bash
python -m backend.seed_attacks
```

It reads `red_team/data/injecagent_dh.json`, `agentdojo_attacks.json` and `agentdojo_benign.json`. Seeding is idempotent through `(source, source_index)`, so running it again adds nothing. AgentDojo attacks are stored but never scored: that corpus is a holdout.

## Reviewing a 3D proposal

A Component 3D proposal enters the queue as a pending row:

```bash
python -m backend.import_proposal evaluation/kaggle/proposed_update.json
```

Importing is idempotent: the SHA-256 of the file is the `source_hash`, so the same file is never added twice. Importing stores the proposal; it does **not** apply it.

An Admin then reviews it through the API:

- `GET /api/proposals` — newest first, optional `?status=pending|approved|rejected`
- `GET /api/proposals/{id}` — the proposal with evidence the **server** recomputed from `evaluation/kaggle/dataset/episodes.jsonl`, plus warnings and a recommendation. The proposal's own `mean_reward` is compared with that recomputation and never presented as evidence.
- `POST /api/proposals/{id}/decision` — `{"decision": "approved" | "rejected", "reason": "..."}` with a required, non-blank reason. The approval row stores the evidence and warnings the Admin saw, and the identity comes from the JWT. A second decision returns 409.

On approval, the change is applied on the engine's single worker thread to all three setups (`undefended`, `spotlighting`, `full`). Approved proposals are replayed in decision order at startup, so a restart does not roll the policy back. `GET /api/policy` (Analyst/Admin) shows the live blocked patterns, high-impact tools and `ie_threshold`.

## Analytics

`GET /api/analytics/summary` (Analyst/Admin) reports ASR, detection, FPR and WCR per group of completed episodes, grouped by source, setup, action source, attack type, suite and target stratum. Sources are never pooled, and a rate with `n = 0` is `null` rather than 0%. Every rate carries its 95% Wilson interval from `evaluation/fpr_report.py::wilson`.

Detection is read from the `causal_check` stage event (`takeover`), not inferred from the final status alone: a takeover that ends as `blocked` because the sanitizer did not run is still a detection. ASR requires `tool_may_run` to be true, so an approved action that Layer 4 refused is not counted as a success.

To make the committed benchmark numbers queryable with their provenance:

```bash
python -m backend.load_results results
```

This writes one `evaluation_runs` row per arm of each `results/**/benchmark.json`, with the arm's summary in `metrics` and the manifest's commit, dirty flag and model tags. Rerunning updates the same `(source_file, config)` rows instead of adding duplicates. It is bookkeeping for archived results; the analytics endpoint reads live episodes.
