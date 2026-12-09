# M8C architecture

This document describes the target architecture and marks what exists today. It is
updated at the end of every milestone.

## System overview

```mermaid
flowchart LR
    U[User · React SPA] -->|REST /api/v1, JWT| API[FastAPI]
    API --> SVC[Application services]
    SVC --> DB[(PostgreSQL)]
    SVC --> G[LangGraph workflow engine]
    G --> P[Planner agent]
    G --> R[Research agent]
    G --> E[Execution agent]
    G --> RV[Reviewer agent]
    E --> TR[Tool registry]
    TR -->|sensitive tool| AM[Approval manager]
    AM -->|interrupt: workflow paused| DB
    U -->|approve / reject| API
    API -->|resume with decision| G
    G <-->|checkpoints| CP[(Postgres checkpointer)]
    SVC -.->|jobs, rate limits| RD[(Redis)]
    P & R & RV -->|structured output| LLM[LLM provider]
    R --> S[Search provider]
```

## Request lifecycle (target)

1. The user submits a natural-language request; a `workflow` row is created.
2. The **Planner** returns a plan as a Pydantic model (steps, tool names, arguments,
   dependencies). Invalid plans are rejected and retried, never executed.
3. LangGraph walks the plan. Each step goes through the **tool registry**, which validates
   arguments against the tool's schema and checks the user's permissions.
4. A tool marked `requires_approval` never runs directly. The **Approval Manager** stores
   an `approval_request`, and the graph calls `interrupt()`. State is checkpointed in
   PostgreSQL, so the pause survives restarts.
5. Only `POST /approvals/{id}/approve` from the owning user resumes the graph with an
   approval. Text produced by the LLM, or found in external content, is never treated
   as approval.
6. The **Reviewer** checks outputs for completeness and can request a bounded retry.
7. Every step, tool call, approval decision and failure is written to `workflow_events`
   and `audit_logs`.

## Agent responsibilities

| Agent | Responsibility | Output |
|---|---|---|
| Planner | Turn a request into ordered, dependency-aware steps | `ExecutionPlan` (validated) |
| Research | Gather information through the search tool, keep sources | Findings with source URLs, verified vs assumed |
| Execution | Call the selected tool for each permitted step | `ToolExecution` records |
| Reviewer | Validate results, flag gaps, recommend retries | `ReviewResult` |
| Approval Manager | Not an LLM: pauses, stores, resumes, audits | `ApprovalRequest` |

## Safety boundaries

- The LLM chooses only from registered tools; application code decides whether a call is
  allowed. There is no arbitrary code or shell execution.
- Tool arguments are validated by Pydantic before execution.
- Content from search results or documents is passed to models as data, delimited, and
  cannot change permissions or approval requirements.
- External actions (email send) report success only on provider confirmation; with no
  provider configured, the result is a saved draft, stated as such.

## Backend layout

| Package | Role | Status |
|---|---|---|
| `app/core` | Settings, logging, error envelope, request-ID middleware, security, rate limits | Milestone 1–2 ✅ |
| `app/api/v1` | Versioned routers: health, auth, tasks, workflows, tools | Milestone 1–4 ✅ |
| `app/db` | Engine, sessions, declarative base with naming convention | Milestone 1 ✅ |
| `app/services` | Business logic: health, auth, audit, tasks, workflows, events | Milestone 1–3 ✅ |
| `app/models`, `app/schemas` | ORM models ([docs/DATABASE.md](DATABASE.md)) and API schemas | Milestone 2 ✅ |
| `app/tools` | Tool registry, policy, executor, providers ([docs/TOOLS.md](TOOLS.md)) | Milestone 4 ✅ |
| `app/agents` | Planner agent, plan schema and validation (research/execution/reviewer in M6+) | Milestone 5 ✅ |
| `app/llm` | Provider-neutral model interface and the Claude provider | Milestone 5 ✅ |
| `app/graph` | LangGraph state machine and checkpointer | Milestone 6 |
| `app/approvals` | Approval requests (created in M4); decide/resume in Milestone 7 | Milestone 4 / 7 |
| `app/workflows` | Email, meeting, research, task workflows | Milestone 8 |

## Key decisions

- **Synchronous SQLAlchemy + psycopg 3.** Simple, well understood, and FastAPI runs sync
  endpoints in a thread pool. LangGraph's `PostgresSaver` uses the same driver.
- **Durable state in PostgreSQL.** Workflow checkpoints live next to business data, so
  one backup covers both and a paused approval survives a restart.
- **Redis is optional until it is needed** (background jobs, rate limiting). The readiness
  probe reports it as `not_configured` rather than failing.
- **One error envelope** (`{"error": {code, message, details, request_id}}`) for every
  failure; unexpected exceptions are logged with a request ID and never leaked.
- **Same-origin API.** Vite proxies `/api` in development and nginx does in Docker, so the
  SPA uses relative URLs and CORS is a fallback, not a requirement.
- **Authentication is stateless JWT with a database check.** The token proves identity,
  but every request also loads the user, so deactivation takes effect immediately.
- **Login failures are indistinguishable.** Unknown email and wrong password return the
  same message and cost the same bcrypt time.
- **Ownership is enforced in the service layer, in the query itself** (`WHERE owner_id = :user`),
  not by loading a row and checking afterwards. A foreign record and a missing record are
  indistinguishable (both 404).
- **Direct edits vs agent actions.** A person editing their own task in the UI is the
  authorisation. When an agent proposes the same change, it goes through the tool registry
  and, where required, the approval flow (Milestones 4 and 7).
- **Approval is enforced where the tool runs, not where the model talks.** The executor cannot run a
  gated tool at all; only `execute_approved` can, and it re-checks the stored decision and a hash of
  the exact arguments. See [docs/TOOLS.md](TOOLS.md).
- **The model proposes, code disposes.** A plan is untrusted input until `validate_draft` accepts it:
  tool names, toolsets, dependencies, agent roles and approval flags are all checked or derived in
  code. The same rule that guards tool execution (M4) guards planning.
- **Long model calls hold no database transaction.** Planning marks the workflow `planning`,
  commits, calls the model, then writes the result in a new transaction; a stale `planning` state
  (crashed server) expires after five minutes.


## Approval pause and resume

```mermaid
sequenceDiagram
    participant U as User (React)
    participant A as FastAPI
    participant G as LangGraph + PostgreSQL checkpoint
    participant T as Tool executor
    participant P as Provider (SMTP / search)
    U->>A: POST /workflows/{id}/execute
    A->>G: run graph
    G->>T: step: send_email
    T-->>G: parked, approval request created (nothing sent)
    G-->>A: stop: awaiting_approval
    A-->>U: workflow awaiting_approval
    U->>A: POST /approvals/{id}/decision (approve)
    U->>A: POST /approvals/{id}/resume
    A->>T: execute_approved (verify status, decider, argument digest)
    T->>P: send once
    P-->>T: provider confirmation
    T-->>A: sent (only on confirmation)
    A->>G: continue remaining steps
```
