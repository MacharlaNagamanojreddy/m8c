"""Run persisted plan steps through the single guarded tool executor."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from app.agents.analysis import analyse, supports
from app.agents.execution import build_arguments
from app.core.config import get_settings
from app.core.errors import AppError
from app.graph import run_graph
from app.llm.base import LLMClient, LLMError
from app.models import AgentRole, StepStatus, User, Workflow, WorkflowStatus, WorkflowStep
from app.services import audit
from app.services.events import record_event
from app.tools.context import build_context
from app.tools.executor import execute_tool
from app.tools.registry import get_registry

MAX_STEP_ATTEMPTS = 3


def _instruction_arguments(step: WorkflowStep, tool_name: str) -> dict | None:
    """Directly map instructions only for tools with a simple text input field."""
    spec = get_registry().get(tool_name)
    if spec is None:
        return None
    fields = spec.input_model.model_fields
    required = [name for name, field in fields.items() if field.is_required()]
    if len(required) == 1 and required[0] in {"query", "topic", "content", "text", "request"}:
        text = str((step.input or {}).get("instructions", ""))
        limit = next(
            (m.max_length for m in fields[required[0]].metadata if hasattr(m, "max_length")),
            None,
        )
        if limit and len(text) > limit:
            # A planner's instruction can be longer than the tool allows. Trim at a word
            # boundary instead of failing the whole workflow on a length rule.
            text = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.") or text[:limit]
        return {required[0]: text}
    return None


def _fail_argument_generation(db, workflow, step, error: LLMError) -> dict:
    step.error = f"Could not prepare tool arguments: {error.message}"
    if error.retryable and step.attempts < MAX_STEP_ATTEMPTS:
        step.status = StepStatus.PENDING
        record_event(
            db,
            workflow,
            "step.retrying",
            f"Retrying argument generation for {step.name} ({step.attempts}/{MAX_STEP_ATTEMPTS}).",
            data={"attempt": step.attempts, "max_attempts": MAX_STEP_ATTEMPTS},
            step_id=step.id,
        )
        stop_reason = None
    else:
        step.status = StepStatus.FAILED
        workflow.status = WorkflowStatus.FAILED
        workflow.error = step.error
        workflow.completed_at = datetime.now(UTC)
        record_event(db, workflow, "step.failed", step.error, step_id=step.id)
        stop_reason = "failed"
    db.commit()
    return {"stop_reason": stop_reason}


def advance(
    db, workflow_id: uuid.UUID, owner_id: uuid.UUID, providers, llm: LLMClient | None = None
):
    workflow = db.scalar(
        select(Workflow)
        .where(Workflow.id == workflow_id, Workflow.owner_id == owner_id)
        .with_for_update()
    )
    if workflow is None:
        raise AppError("Workflow not found.", status_code=404, code="not_found")
    if workflow.status not in (WorkflowStatus.RUNNING, WorkflowStatus.AWAITING_APPROVAL):
        return {"stop_reason": workflow.status.value}
    user = db.get(User, owner_id)
    steps = list(
        db.scalars(
            select(WorkflowStep)
            .where(WorkflowStep.workflow_id == workflow.id)
            .order_by(WorkflowStep.position)
        )
    )
    step = next((s for s in steps if s.status in (StepStatus.PENDING, StepStatus.FAILED)), None)
    if step is None:
        workflow.status = WorkflowStatus.COMPLETED
        workflow.result = {"steps": [{"name": s.name, "output": s.output} for s in steps]}
        workflow.completed_at = datetime.now(UTC)
        record_event(db, workflow, "workflow.completed", "Workflow completed.")
        db.commit()
        return {"stop_reason": "completed"}
    if any(steps[pos].status != StepStatus.COMPLETED for pos in step.depends_on):
        workflow.status = WorkflowStatus.FAILED
        workflow.error = "A required dependency did not complete."
        step.status = StepStatus.SKIPPED
        record_event(db, workflow, "workflow.failed", workflow.error, step_id=step.id)
        db.commit()
        return {"stop_reason": "failed"}
    step.status = StepStatus.RUNNING
    step.started_at = step.started_at or datetime.now(UTC)
    step.attempts += 1
    db.flush()
    record_event(db, workflow, "step.started", f"Step started: {step.name}", step_id=step.id)
    db.commit()
    if not step.tool_name:
        if supports(step.agent) and llm is not None:
            try:
                step.output = analyse(
                    llm,
                    step.agent,
                    workflow,
                    step,
                    [s for s in steps if s.position < step.position and s.output],
                    max_tokens=get_settings().llm_max_output_tokens,
                )
            except LLMError as exc:
                return _fail_argument_generation(db, workflow, step, exc)
        elif step.agent in (AgentRole.REVIEWER, AgentRole.RESEARCH):
            step.output = {
                "agent": step.agent.value,
                "performed": False,
                "note": "No language model is configured, so this step was not performed.",
            }
        else:
            step.output = {"note": "Reasoning step recorded; no external tool was called."}
        step.status = StepStatus.COMPLETED
        step.completed_at = datetime.now(UTC)
        record_event(
            db, workflow, "step.completed", f"Step completed: {step.name}", step_id=step.id
        )
        db.commit()
        return {}
    args = dict((step.input or {}).get("arguments") or {})
    if not args:
        spec = get_registry().get(step.tool_name)
        simple_args = _instruction_arguments(step, step.tool_name)
        if simple_args:
            args = simple_args
        elif spec is None:
            args = {}
        elif llm is None:
            return _fail_argument_generation(
                db,
                workflow,
                step,
                LLMError("No language model is configured to prepare this tool call."),
            )
        else:
            previous_steps = [s for s in steps if s.position < step.position]
            try:
                args = build_arguments(
                    llm,
                    spec,
                    workflow,
                    step,
                    [s for s in previous_steps if s.status == StepStatus.COMPLETED],
                    max_tokens=get_settings().llm_max_output_tokens,
                )
            except LLMError as exc:
                return _fail_argument_generation(db, workflow, step, exc)
    result = execute_tool(
        get_registry(),
        build_context(db, user, workflow, step_id=step.id, providers=providers),
        step.tool_name,
        args,
        idempotency_key=f"wf:{workflow.id}:step:{step.position}:attempt:{step.attempts}",
    )
    step = db.get(WorkflowStep, step.id)
    workflow = db.get(Workflow, workflow_id)
    manual_review_pending = (
        result.succeeded
        and step.tool_name == "request_human_approval"
        and (result.result or {}).get("status") == "pending"
    )
    if manual_review_pending:
        step.output = result.result
    if result.status.value == "awaiting_approval" or manual_review_pending:
        step.status = StepStatus.AWAITING_APPROVAL
        workflow.status = WorkflowStatus.AWAITING_APPROVAL
        record_event(
            db,
            workflow,
            "workflow.awaiting_approval",
            f"Waiting for approval: {step.name}",
            step_id=step.id,
        )
        db.commit()
        return {"stop_reason": "awaiting_approval"}
    if result.succeeded:
        step.status = StepStatus.COMPLETED
        step.output = result.result
        step.error = None
        step.completed_at = datetime.now(UTC)
        record_event(
            db, workflow, "step.completed", f"Step completed: {step.name}", step_id=step.id
        )
    else:
        step.error = result.error or "Tool failed."
        if result.retryable and step.attempts < MAX_STEP_ATTEMPTS:
            step.status = StepStatus.PENDING
            record_event(
                db,
                workflow,
                "step.retrying",
                f"Retrying step {step.name} ({step.attempts}/{MAX_STEP_ATTEMPTS}).",
                data={"attempt": step.attempts, "max_attempts": MAX_STEP_ATTEMPTS},
                step_id=step.id,
            )
        else:
            step.status = StepStatus.FAILED
            workflow.status = WorkflowStatus.FAILED
            workflow.error = step.error
            workflow.completed_at = datetime.now(UTC)
            record_event(db, workflow, "step.failed", f"Step failed: {step.name}", step_id=step.id)
    db.commit()
    return {
        "stop_reason": "failed"
        if not result.succeeded and (not result.retryable or step.attempts >= MAX_STEP_ATTEMPTS)
        else None
    }


def start_workflow(db, user: User, workflow_id: uuid.UUID, providers, llm: LLMClient | None = None):
    workflow = db.scalar(
        select(Workflow)
        .where(Workflow.id == workflow_id, Workflow.owner_id == user.id)
        .with_for_update()
    )
    if workflow is None:
        raise AppError("Workflow not found.", status_code=404, code="not_found")
    if workflow.status != WorkflowStatus.DRAFT or not workflow.plan:
        raise AppError(
            "Workflow needs a saved plan and must be a draft.",
            status_code=409,
            code="invalid_state",
        )
    workflow.status = WorkflowStatus.RUNNING
    workflow.thread_id = workflow.thread_id or str(workflow.id)
    workflow.started_at = datetime.now(UTC)
    record_event(db, workflow, "workflow.started", "Workflow execution started.")
    audit.record(
        db, "workflow.started", user_id=user.id, entity_type="workflow", entity_id=workflow.id
    )
    db.commit()

    def runner(wf_id: uuid.UUID, owner_id: uuid.UUID):
        return advance(db, wf_id, owner_id, providers, llm)

    result = run_graph(
        runner,
        workflow_id=str(workflow.id),
        owner_id=str(user.id),
        thread_id=workflow.thread_id,
        database_url=get_settings().database_url,
    )
    db.expire_all()
    return result


def resume_workflow(
    db, user: User, workflow_id: uuid.UUID, providers, llm: LLMClient | None = None
):
    """Recover a running workflow from its last PostgreSQL checkpoint."""
    workflow = db.scalar(
        select(Workflow).where(
            Workflow.id == workflow_id,
            Workflow.owner_id == user.id,
            Workflow.status == WorkflowStatus.RUNNING,
        )
    )
    if workflow is None or not workflow.thread_id:
        raise AppError(
            "No recoverable running workflow exists.", status_code=409, code="invalid_state"
        )

    def runner(wf_id: uuid.UUID, owner_id: uuid.UUID):
        return advance(db, wf_id, owner_id, providers, llm)

    result = run_graph(
        runner,
        workflow_id=str(workflow.id),
        owner_id=str(user.id),
        thread_id=workflow.thread_id,
        database_url=get_settings().database_url,
    )
    db.expire_all()
    return result
