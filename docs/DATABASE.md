# M8C database design

PostgreSQL 18, SQLAlchemy 2.1 models in `backend/app/models`, Alembic migrations in
`backend/alembic/versions`. A test (`test_models_match_migrations`) fails if a model
changes without a migration.

## Entity relationships

```mermaid
erDiagram
    users ||--o{ workflows : owns
    users ||--o{ tasks : owns
    users ||--o{ tool_executions : owns
    users ||--o{ approval_requests : owns
    users |o--o{ audit_logs : "acted (SET NULL)"
    workflows ||--o{ workflow_steps : "has (CASCADE)"
    workflows ||--o{ workflow_events : "timeline (CASCADE)"
    workflows ||--o{ tool_executions : "ran (CASCADE)"
    workflows ||--o{ approval_requests : "paused on (CASCADE)"
    workflows |o--o{ tasks : "proposed (SET NULL)"
    workflow_steps |o--o{ tool_executions : "called (SET NULL)"
    workflow_steps |o--o{ approval_requests : "needs (SET NULL)"
    tool_executions |o--o| approval_requests : "gated by"
```

## Tables

| Table | Purpose | Key columns and constraints |
|---|---|---|
| `users` | Accounts | `email` unique (stored lower-case), bcrypt `hashed_password`, `role` (user/admin), `is_active` |
| `workflows` | One request and its execution | `owner_id`, `request` (verbatim), `workflow_type`, `status`, `plan`/`result` JSONB, `thread_id` unique (LangGraph thread) |
| `workflow_steps` | Planned steps | unique (`workflow_id`, `position`), `agent`, `tool_name`, `depends_on` JSONB, `status`, `attempts` |
| `workflow_events` | Append-only timeline | BIGINT identity `id` gives strict ordering; index (`workflow_id`, `id`) |
| `tasks` | Business tasks | `priority`, `status`, `due_at`; `workflow_id` SET NULL so tasks outlive the workflow |
| `tool_executions` | Every tool call, including blocked and rejected ones | `arguments`/`result` JSONB, `status`, `attempt`, `duration_ms`, `idempotency_key` unique |
| `approval_requests` | Human-in-the-loop gate | `action`, `reason`, `payload` (exact proposed action), `status`, `decided_by_id`, `decided_at`; partial unique index: one **pending** approval per step |
| `audit_logs` | Security/compliance trail | `action`, `entity_type`/`entity_id` (not a FK, so entries survive deletes), `details`, `ip_address`, `request_id` |

## Status values

| Column | Values |
|---|---|
| `workflows.status` | draft, planning, running, awaiting_approval, completed, failed, cancelled |
| `workflow_steps.status` | pending, running, awaiting_approval, completed, failed, skipped |
| `tool_executions.status` | pending, awaiting_approval, running, succeeded, failed, blocked, rejected |
| `approval_requests.status` | pending, approved, rejected, expired, cancelled |
| `tasks.status` / `priority` | todo, in_progress, done, cancelled / low, medium, high, urgent |

## Decisions

- **UUID primary keys** (except the event timeline): safe to expose in URLs, no
  enumeration of other users' IDs.
- **Statuses as VARCHAR + CHECK**, not PostgreSQL ENUM types: the database still rejects
  unknown values, and adding a value is an ordinary transactional migration.
- **Ownership on every user-facing table** (`owner_id`) so each query filters by owner
  directly, without joins, and composite indexes start with `owner_id`.
- **Deterministic constraint names** via a naming convention, so migrations are stable.
- **Audit rows are written in the same transaction** as the change they describe.
- **Idempotency keys** on tool executions: a retried or resumed side effect runs once.
