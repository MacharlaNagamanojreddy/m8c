# Agentic AI Business Automation Platform

**Python · FastAPI · LangGraph · React · TypeScript · PostgreSQL**

An AI platform that accepts business requests in natural language, plans the work,
calls permitted tools, and **pauses for human approval** before any sensitive action,
then resumes from durable state.

> Status: **Milestone 2 of 11 complete** — foundation, database schema and authentication.
> No agent features exist yet; this README only describes what is built and verified.

## Completion checklist

- [x] **M1** Project initialization and architecture
- [x] **M2** PostgreSQL models, Alembic migrations, JWT authentication
- [ ] **M3** Task management and workflow APIs
- [ ] **M4** Tool registry and tool execution framework
- [ ] **M5** Planner agent and structured execution plans
- [ ] **M6** LangGraph orchestration and persistent state
- [ ] **M7** Human approval and workflow resumption
- [ ] **M8** Research, email drafting and meeting workflows
- [ ] **M9** React dashboard and agent workspace
- [ ] **M10** Integration, security, testing and bug fixing
- [ ] **M11** Docker, deployment preparation and documentation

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

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the diagram, agent responsibilities,
safety boundaries and design decisions.

```
agentic-business-automation/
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
| Agents | LangGraph 1.3, langgraph-checkpoint-postgres 3.2, langchain-core 1.9 |
| Frontend | React 19.3, React Router 8.5, Vite 8.4, TypeScript 7.0, Tailwind CSS 4.3, Axios 1.22 |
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

App: http://localhost:8080 · API docs: http://localhost:8000/docs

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

## API (so far)

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/health` | Liveness: service, version, environment |
| GET | `/api/v1/health/ready` | Readiness: per-dependency status; 503 if a required one fails |
| POST | `/api/v1/auth/register` | Create account → 201 with token and user; 409 duplicate; 422 weak password |
| POST | `/api/v1/auth/login` | Email + password → token and user; 401 on any failure; 429 when rate limited |
| GET | `/api/v1/auth/me` | Current user; 401 without a valid bearer token |

Authenticated requests send `Authorization: Bearer <access_token>`. In `/docs`, use the
**Authorize** button with a token from login.

Errors always use:

```json
{ "error": { "code": "not_found", "message": "Not Found", "request_id": "…" } }
```
