"""Sensitive tools never run without a person's approval of the exact payload."""

from dataclasses import replace

import pytest
from sqlalchemy import func, select

from app.core.errors import AppError
from app.models import (
    ApprovalRequest,
    ApprovalStatus,
    AuditLog,
    Task,
    ToolExecution,
    WorkflowEvent,
)
from app.models import (
    ToolExecutionStatus as ES,
)
from app.tools.base import Providers
from app.tools.context import build_context
from app.tools.errors import ProviderError
from app.tools.executor import execute_approved, execute_tool
from app.tools.registry import build_default_registry
from tests.factories import make_user
from tests.tools_support import EMAIL_ARGS, FakeEmail, approve, make_workflow

REGISTRY = build_default_registry()


@pytest.fixture
def user(db):
    return make_user(db)


@pytest.fixture
def email():
    return FakeEmail()


@pytest.fixture
def ctx(db, user, email):
    return build_context(db, user, make_workflow(db, user), providers=Providers(email=email))


def request_send(ctx, **kw):
    result = execute_tool(REGISTRY, ctx, "send_email", EMAIL_ARGS, **kw)
    approval = ctx.db.get(ApprovalRequest, result.approval_id)
    return result, approval


def task_count(db):
    return db.scalar(select(func.count()).select_from(Task))


# --- the call is parked, not executed -----------------------------------------------------


def test_send_email_is_parked_and_nothing_is_sent(db, ctx, email):
    result, approval = request_send(ctx)
    assert result.status == ES.AWAITING_APPROVAL and not result.succeeded
    assert email.sent == []
    assert approval.status == ApprovalStatus.PENDING
    assert approval.action == "send_email"
    assert approval.payload["arguments"]["to"] == ["Client@example.com"]  # domain normalised
    assert approval.payload["arguments_sha256"] and approval.decided_by_id is None
    assert "cannot be recalled" in approval.reason


def test_create_and_update_task_are_also_parked(db, ctx, user):
    created = execute_tool(REGISTRY, ctx, "create_task", {"title": "Renew contract"})
    assert created.status == ES.AWAITING_APPROVAL and task_count(db) == 0

    task = Task(owner_id=user.id, title="Existing")
    db.add(task)
    db.flush()
    updated = execute_tool(
        REGISTRY, ctx, "update_task", {"task_id": str(task.id), "status": "done"}
    )
    assert updated.status == ES.AWAITING_APPROVAL
    db.refresh(task)
    assert task.status.value == "todo"


def test_repeated_request_for_the_same_step_does_not_stack_approvals(db, user, email):
    wf = make_workflow(db, user)
    from app.models import AgentRole, WorkflowStep

    step = WorkflowStep(workflow_id=wf.id, position=0, name="Send", agent=AgentRole.EXECUTION)
    db.add(step)
    db.flush()
    c = replace(build_context(db, user, wf, providers=Providers(email=email)), step_id=step.id)
    first = execute_tool(REGISTRY, c, "send_email", EMAIL_ARGS)
    second = execute_tool(REGISTRY, c, "send_email", {**EMAIL_ARGS, "subject": "Other"})
    assert first.approval_id == second.approval_id
    assert db.scalar(select(func.count()).select_from(ApprovalRequest)) == 1


def test_approval_request_is_audited_and_on_the_timeline(db, ctx):
    request_send(ctx)
    assert db.scalar(select(AuditLog).where(AuditLog.action == "approval.requested"))
    kinds = list(db.scalars(select(WorkflowEvent.event_type)))
    assert "approval.requested" in kinds and "tool.awaiting_approval" in kinds


def test_gated_tool_outside_a_workflow_is_refused(db, user, email):
    ctx = build_context(db, user, None, providers=Providers(email=email))
    result = execute_tool(REGISTRY, ctx, "send_email", EMAIL_ARGS)
    assert result.status == ES.BLOCKED and result.error_code == "approval_needs_workflow"


# --- only a real approval releases it ------------------------------------------------------


@pytest.mark.parametrize(
    "status",
    [
        ApprovalStatus.PENDING,
        ApprovalStatus.REJECTED,
        ApprovalStatus.EXPIRED,
        ApprovalStatus.CANCELLED,
    ],
)
def test_unapproved_states_never_execute(db, ctx, email, user, status):
    result, approval = request_send(ctx)
    approval.status = status
    approval.decided_by_id = user.id if status != ApprovalStatus.PENDING else None
    db.flush()
    with pytest.raises(AppError) as exc:
        execute_approved(REGISTRY, ctx, approval.id)
    assert exc.value.code == "not_approved" and email.sent == []


def test_approved_status_without_a_recorded_decider_does_not_execute(db, ctx, email):
    _, approval = request_send(ctx)
    approval.status = ApprovalStatus.APPROVED  # status flipped, but nobody decided
    db.flush()
    with pytest.raises(AppError) as exc:
        execute_approved(REGISTRY, ctx, approval.id)
    assert exc.value.code == "not_approved" and email.sent == []


def test_approved_send_email_runs_once_with_provider_confirmation(db, ctx, email, user):
    result, approval = request_send(ctx)
    approve(db, approval, user)

    done = execute_approved(REGISTRY, ctx, approval.id)
    assert done.succeeded and done.result["sent"] is True
    assert done.result["provider_message_id"] == "<msg-1@fake>"
    assert len(email.sent) == 1 and email.sent[0].to == ["Client@example.com"]

    again = execute_approved(REGISTRY, ctx, approval.id)  # a repeated or racing resume
    assert again.succeeded and again.execution_id == done.execution_id
    assert len(email.sent) == 1  # still exactly one email

    actions = list(
        db.scalars(select(AuditLog.action).where(AuditLog.entity_type == "tool_execution"))
    )
    assert "tool.executed" in actions


def test_approved_create_task_writes_the_task_linked_to_the_workflow(db, ctx, user):
    result = execute_tool(
        REGISTRY, ctx, "create_task", {"title": "Renew contract", "priority": "high"}
    )
    approval = db.get(ApprovalRequest, result.approval_id)
    assert task_count(db) == 0
    approve(db, approval, user)
    done = execute_approved(REGISTRY, ctx, approval.id)
    assert done.succeeded
    task = db.scalar(select(Task))
    assert task.title == "Renew contract" and task.priority.value == "high"
    assert task.workflow_id == ctx.workflow_id and task.owner_id == user.id


def test_tampered_arguments_are_refused_even_when_approved(db, ctx, email, user):
    _, approval = request_send(ctx)
    approve(db, approval, user)
    # Someone swaps the recipient after the person approved the original.
    approval.payload = {
        **approval.payload,
        "arguments": {**approval.payload["arguments"], "to": ["attacker@evil.test"]},
    }
    db.flush()
    with pytest.raises(AppError) as exc:
        execute_approved(REGISTRY, ctx, approval.id)
    assert exc.value.code == "payload_mismatch" and email.sent == []
    assert db.scalar(select(AuditLog).where(AuditLog.action == "tool.payload_mismatch"))


def test_another_users_approval_cannot_be_executed(db, ctx, user):
    _, approval = request_send(ctx)
    approve(db, approval, user)
    intruder = make_user(db, "intruder@example.com")
    intruder_ctx = build_context(db, intruder, None, providers=Providers(email=FakeEmail()))
    with pytest.raises(AppError) as exc:
        execute_approved(REGISTRY, intruder_ctx, approval.id)
    assert exc.value.status_code == 404


def test_manual_review_approval_is_not_executable(db, ctx, user):
    result = execute_tool(
        REGISTRY,
        ctx,
        "request_human_approval",
        {"title": "Send it?", "reason": "Unsure", "proposed_action": "Email the client"},
    )
    assert result.succeeded and result.result["status"] == "pending"
    approval = db.get(ApprovalRequest, result.result["approval_id"])
    assert approval.status == ApprovalStatus.PENDING and approval.decided_by_id is None
    approve(db, approval, user)
    with pytest.raises(AppError) as exc:
        execute_approved(REGISTRY, ctx, approval.id)
    assert exc.value.code == "not_executable"


def test_approved_but_permission_removed_is_blocked(db, ctx, email, user):
    _, approval = request_send(ctx)
    approve(db, approval, user)
    result = execute_approved(REGISTRY, replace(ctx, permissions=frozenset()), approval.id)
    assert result.status == ES.BLOCKED and result.error_code == "permission_denied"
    assert email.sent == []


# --- honest reporting ---------------------------------------------------------------------------


def test_no_email_provider_means_not_sent(db, user):
    ctx = build_context(db, user, make_workflow(db, user), providers=Providers())
    _, approval = request_send(ctx)
    approve(db, approval, user)
    result = execute_approved(REGISTRY, ctx, approval.id)
    assert result.status == ES.FAILED and result.error_code == "provider_not_configured"
    assert result.result is None and "nothing was sent" in result.error
    assert not result.succeeded


def test_retryable_send_failure_can_be_retried_without_a_new_approval(db, ctx, email, user):
    _, approval = request_send(ctx)
    approve(db, approval, user)
    email.error = ProviderError("mail server unreachable", retryable=True)

    failed = execute_approved(REGISTRY, ctx, approval.id)
    assert failed.status == ES.FAILED and failed.retryable and email.sent == []

    email.error = None
    retried = execute_approved(REGISTRY, ctx, approval.id)
    assert retried.succeeded and retried.attempt == 2 and len(email.sent) == 1


def test_non_retryable_failure_is_not_silently_retried(db, ctx, email, user):
    _, approval = request_send(ctx)
    approve(db, approval, user)
    email.error = ProviderError("credentials rejected", retryable=False)
    assert execute_approved(REGISTRY, ctx, approval.id).status == ES.FAILED
    email.error = None
    with pytest.raises(AppError) as exc:
        execute_approved(REGISTRY, ctx, approval.id)
    assert exc.value.code == "invalid_state" and email.sent == []


def test_execution_row_keeps_awaiting_status_until_approved(db, ctx):
    result, _ = request_send(ctx)
    assert db.get(ToolExecution, result.execution_id).status == ES.AWAITING_APPROVAL
