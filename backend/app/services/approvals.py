import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    ApprovalRequest,
    ApprovalStatus,
    StepStatus,
    ToolExecution,
    ToolExecutionStatus,
    User,
    Workflow,
    WorkflowStatus,
    WorkflowStep,
)
from app.services import audit
from app.services.events import record_event


def list_pending(db: Session, user: User):
    return list(
        db.scalars(
            select(ApprovalRequest)
            .where(
                ApprovalRequest.owner_id == user.id,
                ApprovalRequest.status == ApprovalStatus.PENDING,
            )
            .order_by(ApprovalRequest.created_at)
        )
    )


def decide(db: Session, user: User, approval_id: uuid.UUID, decision: str, note: str | None):
    approval = db.scalar(
        select(ApprovalRequest)
        .where(ApprovalRequest.id == approval_id, ApprovalRequest.owner_id == user.id)
        .with_for_update()
    )
    if approval is None:
        raise AppError("Approval not found.", status_code=404, code="not_found")
    if approval.status != ApprovalStatus.PENDING:
        raise AppError(
            "This approval has already been decided.", status_code=409, code="invalid_state"
        )
    now = datetime.now(UTC)
    if approval.expires_at and approval.expires_at <= now:
        approval.status = ApprovalStatus.EXPIRED
        db.commit()
        raise AppError("This approval has expired.", status_code=409, code="approval_expired")

    approved = decision == "approve"
    approval.status = ApprovalStatus.APPROVED if approved else ApprovalStatus.REJECTED
    approval.decided_by_id = user.id
    approval.decided_at = now
    approval.decision_note = note
    if approval.tool_execution_id:
        execution = db.get(ToolExecution, approval.tool_execution_id)
        if execution:
            execution.status = (
                ToolExecutionStatus.AWAITING_APPROVAL if approved else ToolExecutionStatus.REJECTED
            )
            if not approved:
                execution.error = "Rejected by the user."
                execution.completed_at = now
    workflow = db.scalar(
        select(Workflow)
        .where(Workflow.id == approval.workflow_id, Workflow.owner_id == user.id)
        .with_for_update()
    )
    if workflow:
        if approval.step_id:
            step = db.get(WorkflowStep, approval.step_id)
            if step:
                if approved:
                    step.status = StepStatus.PENDING
                else:
                    step.status = StepStatus.FAILED
                    step.error = "Action rejected by the user."
        if approved:
            workflow.status = WorkflowStatus.RUNNING
            workflow.error = None
        else:
            workflow.status = WorkflowStatus.FAILED
            workflow.error = "An action requiring approval was rejected."
            workflow.completed_at = now
        record_event(
            db,
            workflow,
            "approval.approved" if approved else "approval.rejected",
            f"You {'approved' if approved else 'rejected'}: {approval.title}",
            data={"approval_id": str(approval.id), "note": note},
            step_id=approval.step_id,
        )
    audit.record(
        db,
        "approval.approved" if approved else "approval.rejected",
        user_id=user.id,
        entity_type="approval_request",
        entity_id=approval.id,
        details={"workflow_id": str(approval.workflow_id), "action": approval.action, "note": note},
    )
    db.commit()
    return approval
