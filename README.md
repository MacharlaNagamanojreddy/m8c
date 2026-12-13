<p align="center"><img src="docs/m8c-banner.png" alt="M8C logo" width="560"></p>

# M8C

**An AI agent platform for everyday business work, with a human in charge of every sensitive step.**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
[![CI](https://github.com/MacharlaNagamanojreddy/m8c/actions/workflows/ci.yml/badge.svg)](https://github.com/MacharlaNagamanojreddy/m8c/actions/workflows/ci.yml)

[What it does](#what-it-does) · [Quick start](#quick-start-docker) · [Screenshots](#screenshots) · [Architecture](#architecture) · [API](#api) · [Build log](#build-log)

Type a request in plain language. M8C plans the work, runs it step by step with a small set of
guarded tools, **stops and asks you before anything sensitive happens** (sending an email,
creating a record), then continues from saved state once you decide.

![Agent Workspace](docs/screenshots/agent-workspace.jpg)

## What it does

| Use case | What happens |
|---|---|
| **Research a topic** | Real web search (Tavily), analysis, and a report with source links |
| **Draft and send an email** | Drafts, reviews, then waits for your approval before sending over SMTP |
| **Prepare a meeting** | Builds an agenda, reads your open tasks, creates follow-up tasks after approval |
| **Manage tasks** | Creates and updates tasks from a sentence, after approval |

## Why you can trust it

- **A person approves, never the model.** Sensitive tools pause the workflow. The approval is bound
  to the exact arguments (digest check), runs once, and a rejection runs nothing.
- **The model only proposes.** Code validates every plan and every tool argument. The model cannot
  pick tools that are not allowed or skip an approval.
- **Honest results.** If no provider is configured, a step says so. An email is never reported as
  sent without the provider's confirmation.
- **Private by default.** Every record is owned by its user and other users get 404. Only an admin
  can read another account's data, read-only, and each look is written to the audit log. Web content
  is treated as untrusted data, not instructions.
- **Roles.** `user` works with their own data, `viewer` is strictly read-only, and `admin` manages
  accounts and tools and reads the audit log. The API enforces it; the UI only mirrors it.
- **Durable.** Workflow state is checkpointed in PostgreSQL and can be recovered.

## Quick start (Docker)

```bash
git clone https://github.com/MacharlaNagamanojreddy/m8c.git && cd m8c
cp .env.example .env && cp backend/.env.example backend/.env
# edit backend/.env: set JWT_SECRET_KEY, and optionally the LLM, search and email settings
docker compose up --build
```

Open http://localhost:8080, register, and pick a template in **Agent Workspace**.
No paid key is needed: see [Free LLM setup](#free-llm-setup). Without a model configured, planning
reports "not configured" instead of guessing.

## Tests and status

All 11 milestones are built and were verified end to end through the real UI in Docker: research
(real Tavily search), email (real Gmail SMTP send after approval), meeting prep and task management.
Rejecting an approval runs nothing. The suite has 255+ backend tests, 34 frontend tests and 55 live
API and security checks, and CI (ruff, pytest, tsc, vitest, build) runs on every push.

## Demo walkthrough

1. Start PostgreSQL, run `alembic upgrade head`, start the API and the frontend (see below).
2. Register, then open **Agent Workspace**.
3. Choose *Draft and send an email*, describe the request, press **Plan with agent** (needs
   `LLM_PROVIDER=anthropic` + `ANTHROPIC_API_KEY`, or `LLM_PROVIDER=openrouter` + `OPENROUTER_API_KEY` + an OpenRouter `LLM_MODEL`; without them you get an honest 503).
4. Review the plan; press **Run workflow**. The workflow pauses at the send step.
5. Open **Approval Center**, read the exact payload, approve, then resume. The email is reported
   as sent only if the SMTP provider confirms; otherwise the step shows `provider_not_configured`.
6. Check **Execution History** and the workflow timeline for the audit trail.

## Screenshots

**Dashboard**

![dashboard](docs/screenshots/dashboard.jpg)

**Agent Workspace**

![agent-workspace](docs/screenshots/agent-workspace.jpg)

**Workflows**

![workflows](docs/screenshots/workflows.jpg)

**Approval Center**

![approval-center](docs/screenshots/approval-center.jpg)

**Tasks**

![tasks](docs/screenshots/tasks.jpg)

**Execution History**

![execution-history](docs/screenshots/execution-history.jpg)

**Tools**

![tools](docs/screenshots/tools.jpg)

**Settings**

![settings](docs/screenshots/settings.jpg)

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the diagram, agent responsibilities,
safety boundaries and design decisions.

```
m8c/
├── backend/
│   ├── app/
│   │   ├── api/v1/        # versioned routers
│   │   ├── core/          # settings, logging, errors, middleware
│   │   ├── db/            # engine, sessions, declarative base
│   │   ├── models/        # ORM models (M2)
│   │   ├── schemas/       # Pydantic API schemas
│   │   ├── services/      # business logic
│   │   ├── agents/        # planner, research, execution, reviewer (M5)
│   │   ├── graph/         # LangGraph workflow + checkpointer (M6)
│   │   ├── tools/         # tool registry (M4)
│   │   ├── approvals/     # human-in-the-loop (M7)
│   │   ├── workflows/     # business workflows (M8)
│   │   └── main.py
│   ├── alembic/
│   ├── tests/
│   ├── requirements.txt / requirements-dev.txt
│   └── .env.example
├── frontend/
│   └── src/{components,pages,layouts,services,hooks,types}
├── docs/
├── docker-compose.yml
└── README.md
```

## Tech stack and versions

Resolved together and verified on 2026-12-09.

| Layer | Packages |
|---|---|
| Runtime | Python 3.13, Node 24 (Docker) / Node 23 (dev machine) |
| API | FastAPI 0.166, Uvicorn 0.56, Pydantic 2.14, pydantic-settings 2.16 |
| Data | SQLAlchemy 2.1, psycopg 3.3, Alembic 1.20, PostgreSQL 18, Redis 8 (redis-py 8.2) |
| Auth | PyJWT 2.15, bcrypt 5.1 |
| Integrations | httpx 0.29 (search), stdlib smtplib (email), anthropic 2.18 (LLM) |
| Agents | LangGraph 1.3, langgraph-checkpoint-postgres 3.2, langchain-core 1.9 |
| Frontend | React 19.3, React Router 8.5, Vite 8.4, TypeScript 7.0, Tailwind CSS 4.3, Axios 1.22, three 0.187 + react-three-fiber 9.8 + drei 10.7, motion 15 |
| Testing | pytest 9.2, httpx 0.29, Ruff 0.17, Vitest 5.1, Testing Library 16 |

Exact pins: `backend/requirements*.txt`, `frontend/package-lock.json`.

## Running locally

Prerequisites: Python 3.12+, Node 22+, PostgreSQL 16+ (Redis optional for now).

### 1. Database

`CREATEDB` lets the test suite create its own `agentic_automation_test` database.

```bash
psql -d postgres -c "CREATE ROLE abp_user LOGIN CREATEDB PASSWORD 'abp_password';"
```

```bash
createdb -O abp_user agentic_automation
```

### 2. Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env    # then set JWT_SECRET_KEY
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000/docs for the interactive API docs.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to `http://localhost:8000`
(override with `VITE_PROXY_TARGET`).

### Docker (full stack)

```bash
cp .env.example .env && cp backend/.env.example backend/.env
docker compose up --build
```

App: http://localhost:8080 · API docs: http://localhost:8000/docs (published on 127.0.0.1 only).
nginx forwards the real client address and the backend trusts it only from the compose network, so
per-client rate limits are per person, not shared by everyone behind the proxy.

## Logo and opening animation

M8C opens with a 3D animated intro on every page load and hard refresh: a pearl, colour-shifting **M**,
figure-eight **8** and open **C** draw themselves in as single strokes, a teal light travels around the 8,
and the wordmark fades in before the app appears. It can be skipped with a click or any key press. It loads in its own lazy
chunk (`frontend/src/components/Logo3D.tsx`), and falls back to a short 2D logo animation when WebGL is
unavailable, and is a calm fade (no movement) for people who turned on Reduce motion. The account menu has **Replay intro**.

The app icon (the ribbon "8" tile) is `frontend/public/app-logo.png`; the browser tab icon and the iOS
home-screen icon (`favicon.png`, `apple-touch-icon.png`) are resized from it. Replace those files to rebrand.

## Putting it online

[DEPLOY.md](DEPLOY.md) describes a free setup on Vercel and Neon. It has not been deployed yet.

## Password reset and email verification

Both use the SMTP settings in `backend/.env`.

- **Forgot password** is on the sign-in page. The link works once and expires after 30 minutes, and
  choosing a new password signs out every earlier session. The answer is the same whether or not the
  address has an account.
- **Email verification** is off by default. With `REQUIRE_EMAIL_VERIFICATION=true`, a new account is
  read-only until its owner clicks the emailed link. Accounts created before the upgrade count as
  verified.
- Set `APP_BASE_URL` to the address people open in the browser, because emailed links point there.

## Free LLM setup

No paid key is needed, and M8C refuses to start with a non-free OpenRouter model (anything not ending in
`:free`) unless you set `LLM_ALLOW_PAID_MODELS=true`, so a typo cannot cost you money. In `backend/.env` set `LLM_PROVIDER=openrouter`, your `OPENROUTER_API_KEY`
and a free model that supports JSON-schema output, for example
`LLM_MODEL=meta/muse-ember-1.1:free` (fast and reliable in testing). `openrouter/free` picks a
random model and is often slow or returns invalid JSON. OpenRouter caps most free models at 50 requests a day, so set
`LLM_FALLBACK_MODELS` (comma separated) to try backup models in order when the main one is rate
limited, slow or returns unusable output. Bad credentials and safety refusals never fall through,
and if every model fails the app says so ("The model is rate limited. Tried 3 model(s).") instead of guessing. Every reply is requested
with a strict JSON schema at temperature 0 and validated again in code.

Optional real integrations: `SEARCH_PROVIDER=tavily` + `TAVILY_API_KEY`, and
`EMAIL_PROVIDER=smtp` with `SMTP_*` settings (a Gmail app password works). Secrets live only in
`backend/.env`, which is gitignored. Manual-review steps (`request_human_approval`) also pause the
workflow: approving continues it, rejecting stops it, and the model never counts as an approver.

## Tests and checks

Backend tests need PostgreSQL. They use `TEST_DATABASE_URL` (default
`postgresql+psycopg://abp_user:abp_password@localhost:5432/agentic_automation_test`),
migrate it with Alembic, and run each test in a rolled-back transaction. The fixture
refuses any database whose name does not end in `_test`.

```bash
cd backend && ruff check . && ruff format --check . && pytest
```

```bash
cd frontend && npm run build && npm test
```

## API

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/health` | Liveness: service, version, environment |
| GET | `/api/v1/health/ready` | Readiness: per-dependency status; 503 if a required one fails |
| POST | `/api/v1/auth/register` | Create account → 201 with token and user; 409 duplicate; 422 weak password |
| POST | `/api/v1/auth/login` | Email + password → token and user; 401 on any failure; 429 when rate limited |
| GET | `/api/v1/auth/me` | Current user; 401 without a valid bearer token |
| POST | `/api/v1/auth/forgot-password` | Email a reset link → 202 (same answer for unknown addresses); 503 without SMTP |
| POST | `/api/v1/auth/reset-password` | `token` + new `password` → 204; 400 `invalid_link` |
| POST | `/api/v1/auth/verify-email` | `token` → 204; 400 `invalid_link` |
| POST | `/api/v1/auth/resend-verification` | New verification link for the signed-in user → 202 |
| POST | `/api/v1/tasks` | Create a task → 201 |
| GET | `/api/v1/tasks` | List: `status`, `priority` (repeatable), `q`, `due_before`, `due_after`, `workflow_id`, `sort`, `limit`, `offset` |
| GET | `/api/v1/tasks/{id}` | One task; 404 if missing or not yours |
| PATCH | `/api/v1/tasks/{id}` | Partial update; `null` clears `description`/`due_at` |
| DELETE | `/api/v1/tasks/{id}` | Delete → 204 |
| POST | `/api/v1/workflows` | Create from `request` (+ optional `title`, `workflow_type`) → 201, status `draft` |
| GET | `/api/v1/workflows` | List summaries: `status`, `workflow_type` (repeatable), `q`, `limit`, `offset` |
| GET | `/api/v1/workflows/{id}` | Detail with request, plan, result and ordered steps |
| GET | `/api/v1/workflows/{id}/events` | Timeline, oldest first; `after_id` returns only newer events |
| POST | `/api/v1/workflows/{id}/cancel` | Cancel; 409 `invalid_state` if already finished |
| POST | `/api/v1/workflows/{id}/plan` | Planner agent proposes a plan (stored as steps; nothing runs). 409 not a draft, 503 no model, 502 no valid plan |
| POST | `/api/v1/workflows/{id}/execute` | Run the plan through LangGraph; pauses at approval-gated steps. 409 unless a planned draft |
| POST | `/api/v1/workflows/{id}/recover` | Resume a `running` workflow from its PostgreSQL checkpoint |
| GET | `/api/v1/approvals` | Your pending approvals |
| POST | `/api/v1/approvals/{id}/decision` | `approve` or `reject` (never made by the model) |
| POST | `/api/v1/approvals/{id}/resume` | Execute the approved action once and continue the workflow |
| GET | `/api/v1/workflow-templates` | Starter templates for the four use cases |
| GET | `/api/v1/tools` | Tool catalogue: schema, approval rule, permission, workflow types, availability. There is deliberately no endpoint that runs a tool |

### Roles and admin

| Role | Can do |
|---|---|
| `user` (default) | Everything on their own data; sensitive actions still need their approval |
| `viewer` | Read their own workflows, tasks and approvals. Every change returns 403 `read_only_account` |
| `admin` | Everything a user can, plus the Admin page: role overview, every account and its tasks and workflows (read-only), tool switches and the audit log |

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/admin/users` | List accounts (`q` searches name and email); 403 `admin_required` for anyone else |
| GET | `/api/v1/admin/roles` | Number of accounts per role |
| GET | `/api/v1/admin/users/{id}` | One account with its tasks, workflows and activity, read-only; audited as `admin.user_viewed` |
| PATCH | `/api/v1/admin/users/{id}` | Change `role` and/or `is_active`. An admin cannot change their own account (409), so there is always one |
| GET | `/api/v1/admin/audit-log` | The audit trail, newest first (`action` filter) |
| GET | `/api/v1/admin/tools` | Tool switches |
| PATCH | `/api/v1/admin/tools/{name}` | Switch a tool off or on for everyone (`enabled`). Takes effect at once, even for approved steps. 409 `tool_locked` for the approval safety tool and for tools in `DISABLED_TOOLS` |

Nobody can promote themselves through the API, and sign-up always creates a `user`. Create the first
admin on the server:

```bash
docker compose exec backend python -m app.cli set-role you@example.com admin
```

Role changes and deactivation take effect on the account's next request and are audited.

List endpoints return `{"items": [...], "total", "limit", "offset"}`.

Authenticated requests send `Authorization: Bearer <access_token>`. In `/docs`, use the
**Authorize** button with a token from login.

Errors always use:

```json
{ "error": { "code": "not_found", "message": "Not Found", "request_id": "…" } }
```

## Build log

<details>
<summary>Milestone checklist and what each milestone delivers (click to expand)</summary>

## Completion checklist

- [x] **M1** Project initialization and architecture
- [x] **M2** PostgreSQL models, Alembic migrations, JWT authentication
- [x] **M3** Task management and workflow APIs
- [x] **M4** Tool registry and tool execution framework
- [x] **M5** Planner agent and structured execution plans
- [x] **M6** LangGraph orchestration and persistent state
- [x] **M7** Human approval and workflow resumption
- [x] **M8** Research, email drafting and meeting workflows
- [x] **M9** React dashboard and agent workspace
- [x] **M10** Integration, security, testing and bug fixing
- [x] **M11** Docker, deployment preparation and documentation

### What Milestone 1 delivers

- FastAPI app factory with environment-based settings (`pydantic-settings`); production
  refuses a missing or weak `JWT_SECRET_KEY`.
- Liveness (`GET /api/v1/health`) and readiness (`GET /api/v1/health/ready`) probes;
  readiness checks PostgreSQL (required) and Redis (optional) and returns 503 when a
  required dependency is down.
- One structured error envelope for all errors, request IDs on every response, no
  internal details leaked on 500s.
- SQLAlchemy 2 engine/session setup and Alembic wired to app settings (models arrive in M2).
- React + TypeScript + Vite + Tailwind app shell: responsive sidebar, all planned pages
  routed, dashboard with live system status. Unbuilt pages say so and name their milestone.
- Dockerfiles, `docker-compose.yml` (Postgres, Redis, backend, nginx frontend), GitHub
  Actions CI.

### What Milestone 2 delivers

- **Eight tables** (users, workflows, workflow_steps, workflow_events, tasks,
  tool_executions, approval_requests, audit_logs) with UUID keys, foreign keys with
  deliberate cascade rules, CHECK-constrained statuses, owner-first composite indexes,
  a partial unique index allowing one pending approval per step, and unique idempotency
  keys. See [docs/DATABASE.md](docs/DATABASE.md).
- **One reviewed Alembic migration**, verified to upgrade, downgrade and re-upgrade; a test
  fails if models drift from migrations.
- **JWT authentication**: register, login, `/me`. bcrypt hashing (cost 12), HS256 tokens
  with pinned algorithm and required claims, deactivated or deleted users lose access
  immediately, identical error and timing for unknown email vs wrong password.
- **Audit log** entries for registration, login and failed login (never the password),
  committed with the change and tagged with IP and request ID.
- **Rate limiting** on login (10 per 5 min per IP+email) and register (5 per hour per IP),
  with `Retry-After`. In-process for now; moves to Redis with background workers.
- **Frontend**: login and register pages, client-side validation mirroring the server,
  field-level server errors, protected routes with return-to-page, session restore on
  reload, automatic sign-out when the API rejects the token, account menu.
- Tests: 45 backend (pytest, against a real PostgreSQL test database), 11 frontend.

### What Milestone 3 delivers

- **Task API**: create, list, read, partial update, delete. Filters (status, priority,
  due range, workflow, search), sorting (newest, oldest, due date, priority), pagination
  with totals. `completed_at` follows the status. Search escapes LIKE wildcards.
- **Workflow API**: create from a natural-language request (saved as `draft`, title
  derived when not given), list with filters, detail with ordered steps, cancel (row-locked,
  409 if already finished), and an ordered event timeline with `after_id` for polling.
- **User isolation**: every query filters by owner; another user's record returns the same
  404 as a missing one. Covered by parametrised tests for every endpoint, and checked live.
- **Audit and timeline**: task create/update (with a from/to diff)/delete, workflow create and
  cancel are audited; workflow events are recorded in the same transaction.
- **Frontend**: Tasks page (search, status filter, sort, create/edit dialog, one-click done,
  confirmed delete, overdue highlighting), Workflows page (new-workflow form with examples,
  filtered list) and a workflow detail page (request, plan, timeline, confirmed cancel).
- `POST /workflows/{id}/execute` is intentionally not exposed yet: there is nothing real to
  execute until the agents and LangGraph orchestration land (Milestones 5–6).
- Tests: 73 backend, 22 frontend.

### What Milestone 4 delivers

- **Tool registry** with nine tools: the eight required (`create_task`, `list_tasks`,
  `update_task`, `search_information`, `generate_email_draft`, `create_meeting_agenda`,
  `generate_report`, `request_human_approval`) plus `send_email`. Each has a description, a strict
  Pydantic input schema and a typed output. See [docs/TOOLS.md](docs/TOOLS.md).
- **One execution path** that records every call (including refused ones), enforces a kill switch,
  per-workflow toolsets and user permissions, validates arguments, and contains failures.
- **Approval gating**: `create_task`, `update_task` and `send_email` never run directly. The call is
  parked with a pending approval request; `execute_approved` runs it only for a real, matching,
  user-made approval, and at most once. Tampered arguments are refused.
- **Honest integrations**: web search (Tavily) and email (SMTP) are optional. Unconfigured, they
  fail with "not configured" and nothing is claimed as sent. Search results are flagged untrusted.
- **Tools API and page**: `GET /api/v1/tools` and a Tools page showing each tool's schema, approval
  rule, permission, workflow types and availability.
- **Glass UI refresh**: frosted translucent surfaces over an animated aurora, keycap-style buttons,
  lift-on-hover cards, and a pointer-reactive 3D scene (pure CSS) on the login and dashboard.
  Honours `prefers-reduced-motion` and `prefers-reduced-transparency`.
- Tests: 255+ backend, 34 frontend (see Tests and checks).

### What Milestone 5 delivers

- **LLM layer** behind a small interface (`app/llm/`), with a Claude provider using the official
  Anthropic SDK and structured outputs (`messages.parse` with a Pydantic model). Default model
  `claude-opus-5-5` (`LLM_MODEL`). Off until `LLM_PROVIDER=anthropic`; credentials come from
  `ANTHROPIC_API_KEY` or an `ant auth login` profile. Errors are classified (retryable or not)
  and never leak provider detail.
- **Planner agent** (`app/agents/planner.py`): one responsibility, request to plan. It proposes a
  plan, the code validates it, and on failure the model gets the exact reasons and one retry.
- **Code-side plan validation** (`app/agents/plan.py`). The model cannot decide which tools exist,
  which are allowed, or which need approval: unknown or disallowed tools are rejected, dependencies
  must point at earlier steps (so cycles are impossible), agent roles must match the tool,
  `send_email` must follow a draft step, steps are capped at 12, and `requires_approval` is derived
  from the registry. Tools whose integration is not configured are withheld and explained to the model.
- **Prompt-injection resistance**: the request is passed as delimited data (and cannot close its
  own block); even a model that obeys injected text produces a plan the checks reject.
- **`POST /api/v1/workflows/{id}/plan`**: stores the plan and its steps, records events and audit
  entries with token usage, and replaces the plan on re-plan while nothing has run. The model call
  runs with no transaction or lock open. It is rate limited (20/hour) and reports honest errors:
  503 not configured, 422 refused, 502 unavailable or no valid plan. Cancelling during planning
  wins. **Planning never executes anything**; the workflow stays a `draft`.
- **Frontend**: Generate plan / Re-plan on the workflow page, with the objective, assumptions, open
  questions, ordered steps, agent roles, tool names, dependencies and a lock on every step that
  needs approval.
- **UI redesign**: dark-first aurora glass with a light toggle, real WebGL scenes (three.js, lazy
  loaded: agent core hero and a particle field), motion (tilt cards, staggered entrances, sliding
  nav, count-up stats), with a CSS fallback when WebGL is unavailable.
- The Claude provider is tested against a fake SDK client. The OpenRouter provider (free models)
  was run live end to end; see "Free LLM setup" below.

### What Milestone 6 delivers

- **LangGraph execution** (`app/graph/`) advances persisted workflow steps in order and stores
  checkpoints in PostgreSQL using LangGraph's PostgreSQL saver.
- **Planner-to-tool wiring**: for each selected tool, the execution agent fills that tool's
  Pydantic input schema from the request, step instructions and completed step outputs. The model
  cannot select another tool; the registry validates the arguments and the executor enforces
  permissions and approval gates.
- **Bounded retries**: retryable tool failures are retried up to three attempts; terminal failures
  mark the step and workflow failed and are recorded in the event timeline.
- **Recovery**: `POST /api/v1/workflows/{id}/recover` resumes a running workflow on its persisted
  thread. A PostgreSQL-backed test interrupts execution after a committed step and verifies that
  recovery completes the remaining work.
- Tests cover retry success, retry exhaustion, ordered execution, checkpoints, and recovery. The
  recovery test simulates interruption at a committed step boundary; it does not kill a process
  during an external provider call.

### What Milestone 7 delivers

- **Approval API**: list pending approvals, record an authenticated approve/reject decision, and
  resume an approved action. Decisions and workflow transitions are persisted and audited.
- **Safety**: sensitive tools pause before their side effect; rejected actions fail without running;
  approved actions execute once, update the step result, then resume the remaining graph steps.
- **Frontend**: Approval Center displays pending actions with approve/resume and reject controls.
- The end-to-end API test covers create → plan → execute → approval pause → approve → resume, using
  deterministic model and email providers. The fake model supplies both the plan and schema-typed
  tool arguments; no real external email is sent.

### What Milestone 8 delivers

- **Reviewer and research agents** (`backend/app/agents/analysis.py`): plan steps assigned to
  these agents now run a real structured LLM analysis (`ReviewResult` verdict/issues/unsupported
  claims; `ResearchFindings` with sources, confidence and gaps). They read earlier step outputs as
  untrusted data, cannot call tools, and can never count as an approval. With no model configured
  the step records `performed: false` instead of pretending to review.
- **Four use cases** end to end through the same guarded path: research (search → report), email
  (draft → review → approval → send), meeting prep (agenda → tasks) and task management.
  `GET /api/v1/workflow-templates` supplies the starter templates.

### What Milestone 9 delivers

- **Agent Workspace**: pick a template, plan with the agent, review the plan, run, see per-step
  results and jump to the Approval Center when paused.
- **Dashboard** with live counts (workflows, pending approvals, completed runs, open tasks) and
  recent workflows, **Execution History** (filter by outcome), **Settings** (profile, theme,
  system health, which integrations are really configured) and step **Results** on workflow detail.

### What Milestone 10 delivers

- Security headers on every response, a per-user rate limit on `/execute` (60/h) beside the plan
  limit, and tests for double execution (409, nothing sent twice), cross-user approval
  decision/resume (404, approval untouched), rate limiting and unauthenticated access.
- Previously delivered and covered by tests: ownership in every query, approval digest binding,
  untrusted search results, request delimiting in the planner, tool-allowlist per workflow type.

### What Milestone 11 delivers

- This documentation, `docs/` (architecture with Mermaid diagrams, database, tools), the demo
  walkthrough below, Dockerfiles, `docker-compose.yml` and CI config. Docker Compose was run
  end to end (db, redis, backend, nginx frontend) and CI (ruff, pytest, tsc, vitest, build) passes
  on GitHub Actions.


</details>

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Macharla Naga Manoj Reddy.
