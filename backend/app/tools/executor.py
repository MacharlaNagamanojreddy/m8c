"""Tool execution: the single path by which any tool call runs.

For every call, in order:
 1. record it (a ``tool_executions`` row) so even refused attempts are visible;
 2. refuse it if the tool is unknown, disabled, outside the workflow's toolset, or the
    user lacks the permission;
 3. validate the arguments against the tool's Pydantic schema;
 4. if the tool is sensitive, do NOT run it: create an approval request and stop;
 5. otherwise run the handler inside a savepoint, so a failure undoes its partial writes
    while the execution record survives.

Sensitive tools can only run through ``execute_approved``, which re-checks that a real
person approved this exact payload.
"""

import logging
import time
import uuid
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import select

from app.approvals.manager import arguments_digest, create_approval_request
from app.core.errors import AppError
from app.models import ApprovalRequest, ApprovalStatus, ToolExecution, ToolExecutionStatus
from app.services import audit
from app.services.events import record_event
from app.services.workflows import get_owned_workflow
from app.tools.base import ToolContext, ToolError, ToolSpec
from app.tools.registry import ToolRegistry
from app.tools.switches import disabled_tool_names

logger = logging.getLogger(__name__)

ES = ToolExecutionStatus


class ToolResult(BaseModel):
    """What the caller (the workflow engine) gets back. ``status`` is the truth: only
    ``succeeded`` means the tool ran and finished."""

    execution_id: uuid.UUID
    tool_name: str
    status: ToolExecutionStatus
    result: dict[str, Any] | None = None
    error: str | None = None
    error_code: str | None = None
    retryable: bool = False
    approval_id: uuid.UUID | None = None
    attempt: int = 1

    @property
    def succeeded(self) -> bool:
        return self.status == ES.SUCCEEDED


# --- helpers --------------------------------------------------------------------------


def _stored_key(ctx: ToolContext, key: str) -> str:
    # Namespaced by user: another user's identical key can never collide with, or read, ours.
    return f"{ctx.user.id}:{key}"


def _to_result(row: ToolExecution, approval_id: uuid.UUID | None = None) -> ToolResult:
    info = row.result if row.status in (ES.FAILED, ES.BLOCKED, ES.REJECTED) else None
    return ToolResult(
        execution_id=row.id,
        tool_name=row.tool_name,
        status=row.status,
        result=row.result if row.status == ES.SUCCEEDED else None,
        error=row.error,
        error_code=(info or {}).get("error_code"),
        retryable=bool((info or {}).get("retryable", False)),
        approval_id=approval_id,
        attempt=row.attempt,
    )


def _finish(
    row: ToolExecution,
    status: ToolExecutionStatus,
    *,
    result: dict[str, Any] | None = None,
    error: str | None = None,
    started: float | None = None,
) -> None:
    row.status = status
    row.result = result
    row.error = error
    row.completed_at = datetime.now(UTC)
    if started is not None:
        row.duration_ms = int((time.perf_counter() - started) * 1000)


def _failure(code: str, retryable: bool = False, details: Any = None) -> dict[str, Any]:
    out: dict[str, Any] = {"error_code": code, "retryable": retryable}
    if details:
        out["details"] = details
    return out


def _timeline(ctx: ToolContext, row: ToolExecution, event: str, message: str) -> None:
    if ctx.workflow_id is not None:
        record_event(
            ctx.db,
            ctx.workflow_id,
            event,
            message,
            data={"tool": row.tool_name, "execution_id": str(row.id), "status": row.status.value},
            step_id=ctx.step_id,
        )


def _check_context(ctx: ToolContext) -> None:
    """A tool call may only reference this user's own workflow and one of its steps."""
    if ctx.workflow_id is None:
        if ctx.step_id is not None:
            raise AppError("A step needs a workflow.", status_code=400, code="bad_request")
        return
    workflow = get_owned_workflow(ctx.db, ctx.user, ctx.workflow_id, with_steps=True)
    if ctx.step_id is not None and ctx.step_id not in {s.id for s in workflow.steps}:
        raise AppError("Step not found.", status_code=404, code="not_found")


def _get_or_create_execution(
    ctx: ToolContext, tool_name: str, arguments: Any, key: str | None
) -> tuple[ToolExecution, bool]:
    """Returns (row, already_done). Reuses the row of a failed call with the same key so a
    retry is the same logical action (attempt + 1), not a new one."""
    safe_args = arguments if isinstance(arguments, dict) else {"_invalid": repr(arguments)[:200]}
    stored = _stored_key(ctx, key) if key else None

    if stored:
        existing = ctx.db.scalar(
            select(ToolExecution).where(ToolExecution.idempotency_key == stored).with_for_update()
        )
        if existing is not None:
            same_call = existing.tool_name == tool_name and arguments_digest(
                existing.arguments
            ) == arguments_digest(safe_args)
            if existing.status in (ES.SUCCEEDED, ES.AWAITING_APPROVAL, ES.RUNNING):
                if not same_call:
                    raise AppError(
                        "This idempotency key was already used for a different call.",
                        status_code=409,
                        code="idempotency_conflict",
                    )
                return existing, True
            if existing.tool_name != tool_name:
                raise AppError(
                    "This idempotency key was already used for a different tool.",
                    status_code=409,
                    code="idempotency_conflict",
                )
            # Failed or blocked earlier: run again as the next attempt of the same action.
            existing.attempt += 1
            existing.status = ES.PENDING
            existing.result = None
            existing.error = None
            existing.arguments = safe_args
            ctx.db.flush()
            return existing, False

    row = ToolExecution(
        owner_id=ctx.user.id,
        workflow_id=ctx.workflow_id,
        step_id=ctx.step_id,
        tool_name=tool_name[:64],
        arguments=safe_args,
        status=ES.PENDING,
        idempotency_key=stored,
    )
    ctx.db.add(row)
    ctx.db.flush()
    return row, False


def _refusal(spec: ToolSpec | None, ctx: ToolContext, tool_name: str) -> tuple[str, str] | None:
    """(code, message) if this call must not run, else None."""
    if spec is None:
        return "unknown_tool", f"There is no tool named {tool_name!r}."
    if spec.name in disabled_tool_names(ctx.db):
        return "tool_disabled", f"The {spec.name} tool is disabled by the administrator."
    if ctx.allowed_tools is not None and spec.name not in ctx.allowed_tools:
        return "tool_not_allowed", f"{spec.name} is not available in this kind of workflow."
    if spec.permission not in ctx.permissions:
        return "permission_denied", f"You do not have permission to use {spec.name}."
    if spec.requires_approval and ctx.workflow_id is None:
        return "approval_needs_workflow", f"{spec.name} can only run inside a workflow."
    return None


def _block(
    ctx: ToolContext, row: ToolExecution, code: str, message: str, details: Any = None
) -> ToolResult:
    _finish(row, ES.BLOCKED, result=_failure(code, False, details), error=message)
    audit.record(
        ctx.db,
        "tool.blocked",
        user_id=ctx.user.id,
        entity_type="tool_execution",
        entity_id=row.id,
        details={"tool": row.tool_name, "code": code},
    )
    _timeline(ctx, row, "tool.blocked", f"{row.tool_name} was refused: {message}")
    ctx.db.commit()
    return _to_result(row)


def _run(
    spec: ToolSpec,
    ctx: ToolContext,
    row: ToolExecution,
    parsed: BaseModel,
    *,
    approval_id: uuid.UUID | None = None,
) -> ToolResult:
    row.status = ES.RUNNING
    ctx.db.flush()
    started = time.perf_counter()
    try:
        with ctx.db.begin_nested():  # savepoint: a failing handler leaves no partial writes
            output = spec.handler(ctx, parsed)
            if not isinstance(output, spec.output_model):
                raise TypeError(f"{spec.name} returned {type(output).__name__}")
            data = output.model_dump(mode="json")
        _finish(row, ES.SUCCEEDED, result=data, started=started)
        event, message = "tool.succeeded", f"{spec.name} completed."
    except ToolError as exc:
        _finish(
            row,
            ES.FAILED,
            result=_failure(exc.code, exc.retryable, exc.details),
            error=exc.message,
            started=started,
        )
        event, message = "tool.failed", f"{spec.name} failed: {exc.message}"
    except Exception:  # noqa: BLE001 - recorded, never shown to the user in detail
        logger.exception("Tool %s crashed", spec.name)
        _finish(
            row,
            ES.FAILED,
            result=_failure("internal_error"),
            error="The tool failed unexpectedly.",
            started=started,
        )
        event, message = "tool.failed", f"{spec.name} failed unexpectedly."

    if spec.side_effect != "none":
        audit.record(
            ctx.db,
            "tool.executed" if row.status == ES.SUCCEEDED else "tool.failed",
            user_id=ctx.user.id,
            entity_type="tool_execution",
            entity_id=row.id,
            details={
                "tool": spec.name,
                "side_effect": spec.side_effect,
                "approval_id": str(approval_id) if approval_id else None,
            },
        )
    _timeline(ctx, row, event, message)
    ctx.db.commit()
    return _to_result(row, approval_id)


# --- public API -----------------------------------------------------------------------


def execute_tool(
    registry: ToolRegistry,
    ctx: ToolContext,
    tool_name: str,
    arguments: Any,
    *,
    idempotency_key: str | None = None,
) -> ToolResult:
    """Run (or refuse, or park for approval) one tool call proposed by the agent."""
    _check_context(ctx)
    row, already = _get_or_create_execution(ctx, tool_name, arguments, idempotency_key)
    if already:
        ctx.db.commit()
        return _to_result(row)

    spec = registry.get(tool_name)
    refusal = _refusal(spec, ctx, tool_name)
    if refusal:
        return _block(ctx, row, *refusal)
    assert spec is not None

    try:
        parsed = spec.input_model.model_validate(arguments)
    except ValidationError as exc:
        issues = [
            {"field": ".".join(str(p) for p in e["loc"]), "problem": e["msg"]}
            for e in exc.errors(include_input=False, include_url=False)
        ]
        summary = "; ".join(f"{i['field'] or 'arguments'}: {i['problem']}" for i in issues[:5])
        return _block(ctx, row, "invalid_arguments", f"Invalid arguments. {summary}", issues)

    if spec.requires_approval:
        normalised = parsed.model_dump(mode="json")
        approval = create_approval_request(
            ctx.db,
            ctx.user,
            workflow_id=ctx.workflow_id,  # type: ignore[arg-type]  # checked in _refusal
            step_id=ctx.step_id,
            tool_execution_id=row.id,
            action=spec.name,
            title=f"Approve: {spec.name}",
            reason=spec.approval_reason,
            payload={
                "tool": spec.name,
                "side_effect": spec.side_effect,
                "arguments": normalised,
                "arguments_sha256": arguments_digest(normalised),
            },
        )
        _finish(row, ES.AWAITING_APPROVAL)
        row.result = None
        _timeline(ctx, row, "tool.awaiting_approval", f"{spec.name} is waiting for your approval.")
        ctx.db.commit()
        return _to_result(row, approval.id)

    return _run(spec, ctx, row, parsed)


def execute_approved(
    registry: ToolRegistry, ctx: ToolContext, approval_id: uuid.UUID
) -> ToolResult:
    """Run a parked tool call after a person approved it.

    The approval must belong to this user, be in the ``approved`` state with a recorded
    decider, be bound to a tool call, and still match the fingerprint of the arguments that
    were shown for approval. A call that already succeeded is returned, never re-run, so a
    repeated or racing resume cannot send an email twice.
    """
    approval = ctx.db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.id == approval_id, ApprovalRequest.owner_id == ctx.user.id
        )
    )
    if approval is None:
        raise AppError("Approval not found.", status_code=404, code="not_found")
    if approval.status != ApprovalStatus.APPROVED or approval.decided_by_id != ctx.user.id:
        raise AppError(
            f"This action is not approved (status: {approval.status.value}).",
            status_code=409,
            code="not_approved",
        )
    if approval.tool_execution_id is None or "tool" not in approval.payload:
        raise AppError(
            "This approval is not bound to a tool call.", status_code=409, code="not_executable"
        )

    row = ctx.db.scalar(
        select(ToolExecution)
        .where(
            ToolExecution.id == approval.tool_execution_id,
            ToolExecution.owner_id == ctx.user.id,
        )
        .with_for_update()
    )
    if row is None or row.tool_name != approval.payload["tool"]:
        raise AppError("Approved call not found.", status_code=409, code="not_executable")
    if row.status == ES.SUCCEEDED:
        ctx.db.commit()
        return _to_result(row, approval.id)
    retryable_failure = row.status == ES.FAILED and bool((row.result or {}).get("retryable"))
    if row.status != ES.AWAITING_APPROVAL and not retryable_failure:
        raise AppError(
            f"This call cannot run now (status: {row.status.value}).",
            status_code=409,
            code="invalid_state",
        )

    approved_args = approval.payload.get("arguments")
    if not isinstance(approved_args, dict) or arguments_digest(
        approved_args
    ) != approval.payload.get("arguments_sha256"):
        audit.record(
            ctx.db,
            "tool.payload_mismatch",
            user_id=ctx.user.id,
            entity_type="approval_request",
            entity_id=approval.id,
            details={"tool": row.tool_name},
        )
        ctx.db.commit()
        raise AppError(
            "The arguments no longer match what was approved.",
            status_code=409,
            code="payload_mismatch",
        )

    run_ctx = replace(ctx, workflow_id=row.workflow_id, step_id=row.step_id)
    spec = registry.get(row.tool_name)
    refusal = _refusal(spec, replace(run_ctx, allowed_tools=None), row.tool_name)
    if refusal:
        return _block(run_ctx, row, *refusal)
    assert spec is not None
    try:
        parsed = spec.input_model.model_validate(approved_args)
    except ValidationError:
        return _block(
            run_ctx, row, "invalid_arguments", "The approved arguments are no longer valid."
        )

    if retryable_failure:
        row.attempt += 1
    return _run(spec, run_ctx, row, parsed, approval_id=approval.id)
