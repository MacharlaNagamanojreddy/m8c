"""Workflow timeline writer. Events are added to the caller's transaction."""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import Workflow, WorkflowEvent


def record_event(
    db: Session,
    workflow: Workflow | uuid.UUID,
    event_type: str,
    message: str,
    *,
    data: dict[str, Any] | None = None,
    step_id: uuid.UUID | None = None,
) -> WorkflowEvent:
    event = WorkflowEvent(
        workflow_id=workflow if isinstance(workflow, uuid.UUID) else workflow.id,
        step_id=step_id,
        event_type=event_type,
        message=message,
        data=data,
    )
    db.add(event)
    return event
