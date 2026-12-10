"""Generate a plan for a workflow and store it.

The long model call happens with no database transaction open and no row lock held: the
workflow is marked ``planning`` and committed first, then the result is written afterwards.
The plan is stored only; nothing is executed. The workflow stays a ``draft`` with its plan
attached until the user runs it (Milestone 6).
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.agents.plan import ExecutionPlan
from app.agents.planner import PlannerAgent, PlanOutcome, PlanRejected
from app.core.errors import AppError
from app.llm.base import LLMClient, LLMError, LLMRefused
from app.models import (
    AgentRole,
    ToolExecution,
    User,
    Workflow,
    WorkflowStatus,
    WorkflowStep,
)
from app.services import audit
from app.services.common import not_found
from app.services.events import record_event
from app.services.workflows import get_owned_workflow
from app.tools.base import Providers
from app.tools.context import unavailable_reason
from app.tools.policy import permissions_for, toolset_for
from app.tools.registry import ToolRegistry
from app.tools.switches import disabled_tool_names

logger = logging.getLogger(__name__)

# A workflow stuck in "planning" (the server died mid-call) can be planned again after this.
STALE_PLANNING = timedelta(minutes=5)


def _lock(db: Session, user: User, workflow_id: uuid.UUID) -> Workflow:
    workflow = db.scalar(
        select(Workflow)
        .where(Workflow.id == workflow_id, Workflow.owner_id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if workflow is None:
        raise not_found("Workflow")
    return workflow


def _begin(db: Session, user: User, workflow_id: uuid.UUID, request: Request | None) -> Workflow:
    workflow = _lock(db, user, workflow_id)

    if workflow.status == WorkflowStatus.PLANNING:
        age = datetime.now(UTC) - workflow.updated_at
        if age < STALE_PLANNING:
            raise AppError(
                "A plan is already being generated for this workflow.",
                status_code=409,
                code="plan_in_progress",
            )
    elif workflow.status != WorkflowStatus.DRAFT:
        raise AppError(
            f"A {workflow.status.value} workflow cannot be planned.",
            status_code=409,
            code="invalid_state",
            details={"status": workflow.status.value},
        )

    # Re-planning replaces the plan, which is only safe while nothing has run.
    ran = db.scalar(
        select(func.count())
        .select_from(ToolExecution)
        .where(ToolExecution.workflow_id == workflow.id)
    )
    if ran:
        raise AppError(
            "This workflow already has tool activity and cannot be re-planned.",
            status_code=409,
            code="invalid_state",
        )

    workflow.status = WorkflowStatus.PLANNING
    workflow.error = None
    record_event(db, workflow, "plan.started", "The planner agent started working on a plan.")
    db.commit()
    return workflow


def _fail(
    db: Session,
    user: User,
    workflow_id: uuid.UUID,
    *,
    code: str,
    message: str,
    request: Request | None,
    details: dict | None = None,
) -> None:
    workflow = _lock(db, user, workflow_id)
    if workflow.status == WorkflowStatus.PLANNING:
        workflow.status = WorkflowStatus.DRAFT
    workflow.error = message
    record_event(
        db,
        workflow,
        "plan.failed",
        f"Planning failed: {message}",
        data={"code": code, **(details or {})},
    )
    audit.record(
        db,
        "workflow.plan_failed",
        user_id=user.id,
        entity_type="workflow",
        entity_id=workflow.id,
        details={"code": code},
        request=request,
    )
    db.commit()


def _store(
    db: Session,
    user: User,
    workflow_id: uuid.UUID,
    outcome: PlanOutcome,
    request: Request | None,
) -> Workflow:
    workflow = _lock(db, user, workflow_id)
    if workflow.status != WorkflowStatus.PLANNING:
        # Cancelled (or otherwise changed) while the model was working: keep that state and
        # discard the plan. Committing only releases the row lock; nothing is written.
        db.commit()
        return get_owned_workflow(db, user, workflow_id, with_steps=True)

    plan: ExecutionPlan = outcome.plan
    db.execute(delete(WorkflowStep).where(WorkflowStep.workflow_id == workflow.id))
    for step in plan.steps:
        db.add(
            WorkflowStep(
                workflow_id=workflow.id,
                position=step.position,
                name=step.name[:200],
                description=step.description,
                agent=AgentRole(step.agent),
                tool_name=step.tool_name,
                depends_on=step.depends_on,
                input={
                    "instructions": step.instructions,
                    "rationale": step.rationale,
                    "requires_approval": step.requires_approval,
                    "side_effect": step.side_effect,
                },
            )
        )
    workflow.plan = plan.model_dump(mode="json")
    workflow.status = WorkflowStatus.DRAFT
    workflow.error = None
    summary = {
        "steps": len(plan.steps),
        "approvals_required": plan.approvals_required,
        "model": plan.model,
        "attempts": outcome.attempts,
        "input_tokens": outcome.input_tokens,
        "output_tokens": outcome.output_tokens,
    }
    record_event(
        db,
        workflow,
        "plan.created",
        f"Plan created: {len(plan.steps)} steps, {plan.approvals_required} needing your approval.",
        data=summary,
    )
    audit.record(
        db,
        "workflow.planned",
        user_id=user.id,
        entity_type="workflow",
        entity_id=workflow.id,
        details=summary,
        request=request,
    )
    db.commit()
    return get_owned_workflow(db, user, workflow.id, with_steps=True)


def plan_workflow(
    db: Session,
    user: User,
    workflow_id: uuid.UUID,
    *,
    llm: LLMClient | None,
    registry: ToolRegistry,
    providers: Providers,
    max_tokens: int = 16000,
    request: Request | None = None,
) -> Workflow:
    workflow = get_owned_workflow(db, user, workflow_id)  # 404 before anything else
    if llm is None:
        raise AppError(
            "No language model is configured, so no plan can be generated. "
            "Set LLM_PROVIDER and its credentials.",
            status_code=503,
            code="llm_not_configured",
        )

    # Only tools this workflow type allows, the user may use, and whose integration exists.
    permissions = permissions_for(user)
    allowed: set[str] = set()
    unavailable: dict[str, str] = {}
    disabled = disabled_tool_names(db)
    for name in toolset_for(workflow):
        spec = registry.get(name)
        if spec is None:
            continue
        reason = unavailable_reason(spec, permissions, providers, disabled)
        if reason is None:
            allowed.add(name)
        else:
            unavailable[name] = reason

    _begin(db, user, workflow_id, request)
    request_text, workflow_type = workflow.request, workflow.workflow_type
    db.expire_all()

    agent = PlannerAgent(llm, registry, max_tokens=max_tokens)
    try:
        outcome = agent.plan(
            request_text=request_text,
            workflow_type=workflow_type,
            allowed_tools=frozenset(allowed),
            unavailable=unavailable,
        )
    except LLMRefused as exc:
        _fail(
            db,
            user,
            workflow_id,
            code=exc.code,
            message="The model declined to plan this request.",
            request=request,
        )
        raise AppError(
            "The model declined to plan this request. Try rephrasing it.",
            status_code=422,
            code="llm_refused",
        ) from exc
    except PlanRejected as exc:
        _fail(
            db,
            user,
            workflow_id,
            code="plan_invalid",
            message="The model could not produce a valid plan.",
            request=request,
            details={"problems": exc.problems[:10], "attempts": exc.attempts},
        )
        raise AppError(
            "The model could not produce a valid plan. Try again or rephrase the request.",
            status_code=502,
            code="plan_invalid",
            details={"problems": exc.problems[:10]},
        ) from exc
    except LLMError as exc:
        _fail(db, user, workflow_id, code=exc.code, message=exc.message, request=request)
        raise AppError(
            exc.message + (" Try again in a moment." if exc.retryable else ""),
            status_code=502,
            code="llm_unavailable" if exc.retryable else "llm_misconfigured",
            details={"retryable": exc.retryable},
        ) from exc
    except Exception:
        logger.exception("Planner crashed for workflow %s", workflow_id)
        _fail(
            db,
            user,
            workflow_id,
            code="internal_error",
            message="Planning failed unexpectedly.",
            request=request,
        )
        raise AppError(
            "Planning failed unexpectedly.", status_code=500, code="internal_error"
        ) from None

    return _store(db, user, workflow_id, outcome, request)
