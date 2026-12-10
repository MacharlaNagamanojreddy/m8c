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
from app.models import (
    ApprovalRequest,
    ApprovalStatus,
    AuditLog,
    DisabledTool,
    Task,
    User,
    UserRole,
    Workflow,
)
from app.schemas.admin import (
    AdminTool,
    AdminToolUpdate,
    AdminUserUpdate,
    AdminWorkflow,
    AuditEntry,
    RoleCount,
    UserDetail,
)
from app.schemas.auth import UserRead
from app.schemas.common import Page
from app.schemas.task import TaskRead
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
    role: UserRole | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[UserRead]:
    stmt = select(User)
    if role:
        stmt = stmt.where(User.role == role)
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(func.lower(User.email).like(like) | func.lower(User.full_name).like(like))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(User.created_at.desc()).limit(limit).offset(offset)).all()
    return Page[UserRead](
        items=[UserRead.model_validate(u) for u in rows], total=total, limit=limit, offset=offset
    )


@router.get(
    "/roles",
    response_model=list[RoleCount],
    summary="How many accounts have each role",
    responses=_FORBIDDEN,
)
def count_roles(db: DbSession, _admin: AdminUser) -> list[RoleCount]:
    counts = dict(db.execute(select(User.role, func.count()).group_by(User.role)).all())
    return [RoleCount(role=role, count=counts.get(role, 0)) for role in UserRole]


@router.get(
    "/users/{user_id}",
    response_model=UserDetail,
    summary="One account with its tasks, workflows and activity (read-only)",
    responses={**_FORBIDDEN, 404: {"description": "No such user"}},
)
def user_detail(
    user_id: uuid.UUID, request: Request, db: DbSession, admin: AdminUser
) -> UserDetail:
    target = db.get(User, user_id)
    if target is None:
        raise AppError("User not found.", status_code=404, code="not_found")
    # Reading someone else's data is itself recorded, so it is never silent.
    if target.id != admin.id:
        audit.record(
            db,
            "admin.user_viewed",
            user_id=admin.id,
            entity_type="user",
            entity_id=target.id,
            details={"target_email": target.email},
            request=request,
        )
        db.commit()

    def count(model, *conditions) -> int:
        return db.scalar(select(func.count(model.id)).where(*conditions)) or 0

    tasks = db.scalars(
        select(Task).where(Task.owner_id == target.id).order_by(Task.created_at.desc()).limit(50)
    ).all()
    workflows = db.scalars(
        select(Workflow)
        .where(Workflow.owner_id == target.id)
        .order_by(Workflow.created_at.desc())
        .limit(50)
    ).all()
    activity = db.scalars(
        select(AuditLog)
        .where(AuditLog.user_id == target.id)
        .order_by(AuditLog.created_at.desc())
        .limit(20)
    ).all()
    entries = [AuditEntry.model_validate(e) for e in activity]
    for entry in entries:
        entry.user_email = target.email
    return UserDetail(
        user=UserRead.model_validate(target),
        task_count=count(Task, Task.owner_id == target.id),
        workflow_count=count(Workflow, Workflow.owner_id == target.id),
        pending_approvals=count(
            ApprovalRequest,
            ApprovalRequest.owner_id == target.id,
            ApprovalRequest.status == ApprovalStatus.PENDING,
        ),
        tasks=[TaskRead.model_validate(t) for t in tasks],
        workflows=[AdminWorkflow.model_validate(w) for w in workflows],
        activity=entries,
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
