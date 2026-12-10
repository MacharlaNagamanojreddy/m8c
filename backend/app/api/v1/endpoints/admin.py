"""Administrator endpoints: manage accounts and read the audit trail.

Every route needs the admin role (enforced by ``AdminUser``). An admin cannot change their own
role or deactivate themselves, so the system can never be left without an administrator.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request
from sqlalchemy import func, select

from app.api.deps import AdminUser, DbSession
from app.core.config import get_settings
from app.core.errors import AppError
from app.models import AuditLog, DisabledTool, User
from app.schemas.admin import AdminTool, AdminToolUpdate, AdminUserUpdate, AuditEntry
from app.schemas.auth import UserRead
from app.schemas.common import Page
from app.services import audit
from app.tools.registry import get_registry
from app.tools.switches import ALWAYS_ON, disabled_tool_names

router = APIRouter(prefix="/admin", tags=["admin"])

_FORBIDDEN = {403: {"description": "Administrator access required"}}


@router.get(
    "/users", response_model=Page[UserRead], summary="List all accounts", responses=_FORBIDDEN
)
def list_users(
    db: DbSession,
    _admin: AdminUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[UserRead]:
    stmt = select(User)
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(func.lower(User.email).like(like) | func.lower(User.full_name).like(like))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(User.created_at.desc()).limit(limit).offset(offset)).all()
    return Page[UserRead](
        items=[UserRead.model_validate(u) for u in rows], total=total, limit=limit, offset=offset
    )


@router.patch(
    "/users/{user_id}",
    response_model=UserRead,
    summary="Change an account's role or active state",
    responses={**_FORBIDDEN, 404: {"description": "No such user"}},
)
def update_user(
    user_id: uuid.UUID, data: AdminUserUpdate, request: Request, db: DbSession, admin: AdminUser
) -> UserRead:
    target = db.get(User, user_id)
    if target is None:
        raise AppError("User not found.", status_code=404, code="not_found")
    if target.id == admin.id:
        raise AppError(
            "You cannot change your own role or active state.",
            status_code=409,
            code="cannot_modify_self",
        )
    changes: dict[str, dict[str, object]] = {}
    if data.role is not None and data.role != target.role:
        changes["role"] = {"from": target.role.value, "to": data.role.value}
        target.role = data.role
    if data.is_active is not None and data.is_active != target.is_active:
        changes["is_active"] = {"from": target.is_active, "to": data.is_active}
        target.is_active = data.is_active
    if changes:
        audit.record(
            db,
            "admin.user_updated",
            user_id=admin.id,
            entity_type="user",
            entity_id=target.id,
            details={"target_email": target.email, "changes": changes},
            request=request,
        )
        db.commit()
    return UserRead.model_validate(target)


@router.get(
    "/audit-log", response_model=Page[AuditEntry], summary="The audit trail", responses=_FORBIDDEN
)
def list_audit(
    db: DbSession,
    _admin: AdminUser,
    action: Annotated[str | None, Query(max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[AuditEntry]:
    stmt = select(AuditLog, User.email).join(User, User.id == AuditLog.user_id, isouter=True)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(stmt.order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)).all()
    items = []
    for entry, email in rows:
        item = AuditEntry.model_validate(entry)
        item.user_email = email
        items.append(item)
    return Page[AuditEntry](items=items, total=total, limit=limit, offset=offset)


def _locked_reason(name: str) -> str | None:
    if name in ALWAYS_ON:
        return "This is a safety control and cannot be switched off."
    if name in get_settings().disabled_tools:
        return "Switched off on the server (DISABLED_TOOLS)."
    return None


@router.get("/tools", response_model=list[AdminTool], summary="Tool switches", responses=_FORBIDDEN)
def list_tool_switches(db: DbSession, _admin: AdminUser) -> list[AdminTool]:
    off = disabled_tool_names(db)
    return [
        AdminTool(
            name=spec.name,
            description=spec.description,
            enabled=spec.name not in off,
            locked_reason=_locked_reason(spec.name),
        )
        for spec in get_registry().all()
    ]


@router.patch(
    "/tools/{name}",
    response_model=AdminTool,
    summary="Switch a tool on or off for everyone",
    responses={**_FORBIDDEN, 404: {"description": "No such tool"}},
)
def set_tool_switch(
    name: str, data: AdminToolUpdate, request: Request, db: DbSession, admin: AdminUser
) -> AdminTool:
    spec = get_registry().get(name)
    if spec is None:
        raise AppError("Tool not found.", status_code=404, code="not_found")
    locked = _locked_reason(name)
    if locked:
        raise AppError(locked, status_code=409, code="tool_locked")
    row = db.get(DisabledTool, name)
    if data.enabled == (row is None):
        return AdminTool(name=name, description=spec.description, enabled=data.enabled)
    if data.enabled:
        db.delete(row)
    else:
        db.add(DisabledTool(tool_name=name, disabled_by_id=admin.id))
    audit.record(
        db,
        "admin.tool_enabled" if data.enabled else "admin.tool_disabled",
        user_id=admin.id,
        entity_type="tool",
        details={"tool": name},
        request=request,
    )
    db.commit()
    return AdminTool(name=name, description=spec.description, enabled=data.enabled)
