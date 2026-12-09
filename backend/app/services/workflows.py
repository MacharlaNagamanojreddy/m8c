"""Workflow records. Every query is scoped to the requesting user.

Milestone 3 creates, lists, reads and cancels workflows. Planning and execution are
added by the agent milestones (5-7); until then a new workflow stays in ``draft`` and
nothing claims it ran.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.models import User, Workflow, WorkflowEvent, WorkflowStatus
from app.schemas.common import Page, PageParams
from app.schemas.workflow import WorkflowCreate, WorkflowFilters, WorkflowSummary
from app.services import audit
from app.services.common import like_pattern, not_found
from app.services.events import record_event

TERMINAL_STATUSES = frozenset(
    {WorkflowStatus.COMPLETED, WorkflowStatus.FAILED, WorkflowStatus.CANCELLED}
)


def _derive_title(request_text: str) -> str:
    first_line = request_text.strip().splitlines()[0]
    words = " ".join(first_line.split())
    return words if len(words) <= 80 else words[:77].rstrip() + "…"


def get_owned_workflow(
    db: Session, user: User, workflow_id: uuid.UUID, *, with_steps: bool = False
) -> Workflow:
    stmt = select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user.id)
    if with_steps:
        # populate_existing: return fresh server-side values (e.g. updated_at) after a commit.
        stmt = stmt.options(selectinload(Workflow.steps)).execution_options(populate_existing=True)
    workflow = db.scalar(stmt)
    if workflow is None:
        raise not_found("Workflow")
    return workflow


def create_workflow(
    db: Session, user: User, data: WorkflowCreate, request: Request | None = None
) -> Workflow:
    workflow = Workflow(
        owner_id=user.id,
        request=data.request,
        title=data.title or _derive_title(data.request),
        workflow_type=data.workflow_type,
        status=WorkflowStatus.DRAFT,
    )
    db.add(workflow)
    db.flush()
    record_event(
        db,
        workflow,
        "workflow.created",
        "Workflow created from your request.",
        data={"workflow_type": workflow.workflow_type.value},
    )
    audit.record(
        db,
        "workflow.created",
        user_id=user.id,
        entity_type="workflow",
        entity_id=workflow.id,
        details={"title": workflow.title, "workflow_type": workflow.workflow_type.value},
        request=request,
    )
    db.commit()
    return get_owned_workflow(db, user, workflow.id, with_steps=True)


def list_workflows(
    db: Session, user: User, filters: WorkflowFilters, page: PageParams
) -> Page[WorkflowSummary]:
    conditions: list[Any] = [Workflow.owner_id == user.id]
    if filters.status:
        conditions.append(Workflow.status.in_(filters.status))
    if filters.workflow_type:
        conditions.append(Workflow.workflow_type.in_(filters.workflow_type))
    if filters.q and filters.q.strip():
        pattern = like_pattern(filters.q.strip())
        conditions.append(
            or_(
                Workflow.title.ilike(pattern, escape="\\"),
                Workflow.request.ilike(pattern, escape="\\"),
            )
        )

    total = db.scalar(select(func.count()).select_from(Workflow).where(*conditions)) or 0
    rows = db.scalars(
        select(Workflow)
        .where(*conditions)
        .order_by(Workflow.created_at.desc(), Workflow.id)
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return Page(
        items=[WorkflowSummary.model_validate(w) for w in rows],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


def list_events(
    db: Session, user: User, workflow_id: uuid.UUID, *, after_id: int = 0, limit: int = 200
) -> list[WorkflowEvent]:
    """Events in order. ``after_id`` lets a client poll for only what is new."""
    get_owned_workflow(db, user, workflow_id)  # ownership check
    return list(
        db.scalars(
            select(WorkflowEvent)
            .where(WorkflowEvent.workflow_id == workflow_id, WorkflowEvent.id > after_id)
            .order_by(WorkflowEvent.id)
            .limit(limit)
        )
    )


def cancel_workflow(
    db: Session, user: User, workflow_id: uuid.UUID, request: Request | None = None
) -> Workflow:
    # Row lock: a cancel racing a resume cannot both win.
    workflow = db.scalar(
        select(Workflow)
        .where(Workflow.id == workflow_id, Workflow.owner_id == user.id)
        .with_for_update()
    )
    if workflow is None:
        raise not_found("Workflow")
    if workflow.status in TERMINAL_STATUSES:
        raise AppError(
            f"Workflow is already {workflow.status.value}.",
            status_code=409,
            code="invalid_state",
            details={"status": workflow.status.value},
        )

    previous = workflow.status
    workflow.status = WorkflowStatus.CANCELLED
    workflow.completed_at = datetime.now(UTC)
    record_event(
        db,
        workflow,
        "workflow.cancelled",
        "Workflow cancelled by you.",
        data={"previous_status": previous.value},
    )
    audit.record(
        db,
        "workflow.cancelled",
        user_id=user.id,
        entity_type="workflow",
        entity_id=workflow.id,
        details={"previous_status": previous.value},
        request=request,
    )
    db.commit()
    return get_owned_workflow(db, user, workflow.id, with_steps=True)
