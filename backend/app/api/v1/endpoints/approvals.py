import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, get_tool_providers
from app.core.errors import AppError
from app.llm.base import LLMClient
from app.llm.factory import get_llm
from app.models import ApprovalRequest, ApprovalStatus, StepStatus, WorkflowStatus, WorkflowStep
from app.schemas.approval import ApprovalDecision, ApprovalRead
from app.schemas.workflow import WorkflowRead
from app.services import approvals as service
from app.services import execution
from app.services.events import record_event
from app.services.workflows import get_owned_workflow
from app.tools.context import build_context
from app.tools.executor import execute_approved
from app.tools.registry import get_registry

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("", response_model=list[ApprovalRead], summary="List your pending approvals")
def list_approvals(db: DbSession, user: CurrentUser):
    return service.list_pending(db, user)


@router.post("/{approval_id}/decision", response_model=ApprovalRead)
def decide_approval(
    approval_id: uuid.UUID, data: ApprovalDecision, db: DbSession, user: CurrentUser
):
    return service.decide(db, user, approval_id, data.decision, data.note)


@router.post("/{approval_id}/resume", response_model=WorkflowRead)
def resume_approved(
    approval_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    providers=Depends(get_tool_providers),
    llm: LLMClient | None = Depends(get_llm),
):
    approval = db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.id == approval_id, ApprovalRequest.owner_id == user.id
        )
    )
    if approval is None:
        raise AppError("Approval not found.", status_code=404, code="not_found")
    if approval.status != ApprovalStatus.APPROVED or approval.decided_by_id != user.id:
        raise AppError("Approve this action before resuming.", status_code=409, code="not_approved")
    wf = get_owned_workflow(db, user, approval.workflow_id, with_steps=True)
    if approval.tool_execution_id is None and "tool" not in approval.payload:
        # Manual review (request_human_approval): a person decided, nothing is executed.
        # Record that decision on the step and continue with the remaining steps.
        step = db.get(WorkflowStep, approval.step_id) if approval.step_id else None
        if step is not None and step.status != StepStatus.COMPLETED:
            step.status = StepStatus.COMPLETED
            step.output = {
                "decision": "approved",
                "approval_id": str(approval.id),
                "note": "A person approved this manual review. No tool was run by this approval.",
            }
            step.error = None
            step.completed_at = datetime.now(UTC)
            record_event(
                db, wf, "step.completed", f"Step completed: {step.name}", step_id=step.id
            )
            db.commit()
        execution.resume_workflow(db, user, wf.id, providers, llm)
        return WorkflowRead.model_validate(get_owned_workflow(db, user, wf.id, with_steps=True))
    ctx = build_context(db, user, wf, step_id=approval.step_id, providers=providers)
    result = execute_approved(get_registry(), ctx, approval.id)
    if not result.succeeded and not result.retryable:
        # Permanent failure (e.g. no email provider): record it instead of leaving the
        # workflow "running" forever. Nothing was sent; the error says so.
        step = db.get(WorkflowStep, approval.step_id) if approval.step_id else None
        if step is not None:
            step.status = StepStatus.FAILED
            step.error = result.error or "Approved action failed."
            record_event(db, wf, "step.failed", f"Step failed: {step.name}", step_id=step.id)
        wf.status = WorkflowStatus.FAILED
        wf.error = result.error or "Approved action failed."
        wf.completed_at = datetime.now(UTC)
        db.commit()
        return WorkflowRead.model_validate(get_owned_workflow(db, user, wf.id, with_steps=True))
    if not result.succeeded:
        raise AppError(
            result.error or "Approved action failed.",
            status_code=502,
            code="approved_action_failed",
        )
    if approval.step_id:
        step = db.get(WorkflowStep, approval.step_id)
        if step is not None:
            step.status = StepStatus.COMPLETED
            step.output = result.result
            step.error = None
            step.completed_at = step.completed_at or datetime.now(UTC)
            record_event(
                db,
                wf,
                "step.completed",
                f"Step completed: {step.name}",
                step_id=step.id,
            )
            db.commit()
    execution.resume_workflow(db, user, wf.id, providers, llm)
    return WorkflowRead.model_validate(get_owned_workflow(db, user, wf.id, with_steps=True))
