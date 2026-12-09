"""Approval requests: the record of a sensitive action waiting for a person.

Milestone 4 creates requests; the approve/reject endpoints and workflow resumption arrive in
Milestone 7. Nothing here decides anything: ``status`` only leaves ``pending`` through an
authenticated user's decision, never through model output.
"""

import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ApprovalRequest, ApprovalStatus, User
from app.services import audit
from app.services.events import record_event

DEFAULT_EXPIRY = timedelta(days=7)


def arguments_digest(arguments: dict[str, Any]) -> str:
    """Stable fingerprint of the exact arguments a person approved."""
    canonical = json.dumps(arguments, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def create_approval_request(
    db: Session,
    user: User,
    *,
    workflow_id: uuid.UUID,
    step_id: uuid.UUID | None,
    tool_execution_id: uuid.UUID | None,
    action: str,
    title: str,
    reason: str,
    payload: dict[str, Any],
) -> ApprovalRequest:
    # One open request per step: a retried or resumed step reuses it instead of stacking.
    if step_id is not None:
        existing = db.scalar(
            select(ApprovalRequest).where(
                ApprovalRequest.step_id == step_id,
                ApprovalRequest.status == ApprovalStatus.PENDING,
                ApprovalRequest.owner_id == user.id,
            )
        )
        if existing is not None:
            return existing

    approval = ApprovalRequest(
        owner_id=user.id,
        workflow_id=workflow_id,
        step_id=step_id,
        tool_execution_id=tool_execution_id,
        action=action,
        title=title,
        reason=reason,
        payload=payload,
        status=ApprovalStatus.PENDING,
        expires_at=datetime.now(UTC) + DEFAULT_EXPIRY,
    )
    db.add(approval)
    db.flush()
    record_event(
        db,
        workflow_id,
        "approval.requested",
        f"Approval requested: {title}",
        data={"approval_id": str(approval.id), "action": action},
        step_id=step_id,
    )
    audit.record(
        db,
        "approval.requested",
        user_id=user.id,
        entity_type="approval_request",
        entity_id=approval.id,
        details={"action": action, "workflow_id": str(workflow_id)},
    )
    return approval
