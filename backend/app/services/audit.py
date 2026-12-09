"""Audit trail writer.

Audit rows are added to the caller's session so they commit (or roll back) atomically
with the change they describe. The caller owns the commit.
"""

import uuid
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import AuditLog


def client_ip(request: Request | None) -> str | None:
    if request is None or request.client is None:
        return None
    return request.client.host


def _build(
    action: str,
    *,
    user_id: uuid.UUID | None,
    entity_type: str | None,
    entity_id: uuid.UUID | None,
    details: dict[str, Any] | None,
    request: Request | None,
) -> AuditLog:
    return AuditLog(
        action=action,
        user_id=user_id,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        ip_address=client_ip(request),
        request_id=getattr(request.state, "request_id", None) if request else None,
    )


def record(
    db: Session,
    action: str,
    *,
    user_id: uuid.UUID | None = None,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
    request: Request | None = None,
) -> AuditLog:
    entry = _build(
        action,
        user_id=user_id,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        request=request,
    )
    db.add(entry)
    return entry
