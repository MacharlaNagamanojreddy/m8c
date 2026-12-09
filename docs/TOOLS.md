# M8C tool system

Agents act only through registered tools. The language model proposes a tool name and
arguments; **application code decides** whether the call runs, waits for a person, or is
refused. Code: `backend/app/tools/`.

## The tools

| Tool | Does | Side effect | Approval |
|---|---|---|---|
| `list_tasks` | Lists the user's tasks | none | no |
| `create_task` | Adds a task | internal write | **yes** |
| `update_task` | Changes a task | internal write | **yes** |
| `search_information` | Web search through the configured provider | external read | no |
| `generate_email_draft` | Validates and stores a draft. Never sends | none | no |
| `create_meeting_agenda` | Timed agenda, prep notes, checklist, summary template | none | no |
| `generate_report` | Report with verified findings (must cite a source) separate from assumptions | none | no |
| `request_human_approval` | Opens a pending approval request. Cannot approve | none | no |
| `send_email` | Sends through the configured provider | external write | **yes** |

Tools that "generate" content receive the content as validated arguments from the agent layer
(Milestone 5/8). The tool enforces the schema and business rules and renders the canonical
form; it does not invent content.

## How a call is processed (`executor.py`)

```mermaid
flowchart TD
    A[Agent proposes tool + arguments] --> B[Record a tool_executions row]
    B --> C{Known tool, not disabled,<br/>in workflow toolset,<br/>user has permission?}
    C -- no --> X[BLOCKED + audit + timeline event]
    C -- yes --> D{Arguments valid<br/>against the Pydantic schema?}
    D -- no --> X
    D -- yes --> E{Requires approval?}
    E -- yes --> F[Create approval request<br/>status AWAITING_APPROVAL<br/>nothing runs]
    F --> G[Person approves in the UI<br/>Milestone 7]
    G --> H[execute_approved: re-verify<br/>approval, decider, payload hash]
    H --> I
    E -- no --> I[Run handler in a savepoint]
    I -- ToolError --> Y[FAILED, retryable flag, writes rolled back]
    I -- ok --> Z[SUCCEEDED]
```

Every attempt is stored, including refused ones, so the audit trail shows what the agent
*tried*, not only what worked.

## Guarantees (each covered by tests)

- **Closed set.** Unknown tool names are refused. There is no shell or arbitrary code tool,
  and no HTTP endpoint that runs a tool directly.
- **Strict arguments.** Unknown fields are rejected (`extra="forbid"`), so the model cannot add
  an `approved: true` parameter. Subjects cannot contain line breaks (header injection).
- **Three independent gates:** the kill switch (`DISABLED_TOOLS`), the workflow type's toolset
  (an email workflow cannot create tasks), and the user's permission.
- **Approval is structural, not conversational.** Gated tools cannot run through
  `execute_tool`. `execute_approved` requires an approval that belongs to the user, has status
  `approved` with a recorded decider, is bound to a tool call, and still matches the SHA-256 of
  the exact arguments that were shown. Text from the model or from search results is never
  consulted.
- **At most once.** A succeeded call is returned, never re-run, so a repeated or racing resume
  cannot send an email twice. Idempotency keys are namespaced per user.
- **Honest results.** `send_email` reports `sent` only after the provider confirms. With no
  provider configured it fails with `provider_not_configured` and says nothing was sent. Drafts
  are always `sent: false`.
- **Failures are contained.** A failing handler rolls back its partial writes (savepoint) but
  keeps its execution record. Unexpected exceptions are logged server-side and reported as a
  generic error. Failures carry `retryable` so Milestone 6 can apply retry policy.
- **External content is data.** Search results carry `untrusted_content: true`, are stripped of
  control characters and length-capped, and non-http(s) links are dropped.

## Configuration

All integrations are optional and off by default (`backend/.env.example`):

| Setting | Effect |
|---|---|
| `SEARCH_PROVIDER=tavily` + `TAVILY_API_KEY` | Enables `search_information` |
| `EMAIL_PROVIDER=smtp` + `SMTP_*`, `EMAIL_FROM` | Enables `send_email` |
| `DISABLED_TOOLS=send_email,...` | Refuses those tools for everyone |

Selecting a provider without its settings fails at startup. `GET /api/v1/tools` reports, per
tool, whether it is available to the current user and why not.

## Adding a tool

1. Write a `ToolInput` (strict) and `ToolOutput` model and a handler `(ctx, args) -> output`.
   The handler must not commit; the executor owns the transaction.
2. Declare a `ToolSpec` (permission, side effect, approval reason). `external_write` tools must
   require approval or construction fails.
3. Register it in `registry.py` and add it to the relevant workflow toolsets in `policy.py`.
