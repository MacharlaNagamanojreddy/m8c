"""Task management. Every query is scoped to the requesting user.

These functions serve direct, user-initiated requests from the UI. When an agent proposes
creating or changing tasks (Milestone 4+), it goes through the tool registry and the
approval flow instead; it never calls the write paths here on its own authority.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import Request
from sqlalchemy import case, func, nulls_last, or_, select
from sqlalchemy.orm import Session

from app.models import Task, TaskPriority, TaskStatus, User
from app.schemas.common import Page, PageParams
from app.schemas.task import TaskCreate, TaskFilters, TaskRead, TaskSort, TaskUpdate
from app.services import audit
from app.services.common import like_pattern, not_found

_PRIORITY_RANK = case(
    {
        TaskPriority.URGENT.value: 0,
        TaskPriority.HIGH.value: 1,
        TaskPriority.MEDIUM.value: 2,
        TaskPriority.LOW.value: 3,
    },
    value=Task.priority,
)

_ORDER = {
    TaskSort.NEWEST: (Task.created_at.desc(),),
    TaskSort.OLDEST: (Task.created_at.asc(),),
    TaskSort.DUE_SOONEST: (nulls_last(Task.due_at.asc()), Task.created_at.desc()),
    TaskSort.DUE_LATEST: (nulls_last(Task.due_at.desc()), Task.created_at.desc()),
    TaskSort.PRIORITY: (_PRIORITY_RANK, nulls_last(Task.due_at.asc()), Task.created_at.desc()),
}


def get_owned_task(db: Session, user: User, task_id: uuid.UUID) -> Task:
    task = db.scalar(select(Task).where(Task.id == task_id, Task.owner_id == user.id))
    if task is None:
        raise not_found("Task")
    return task


def list_tasks(db: Session, user: User, filters: TaskFilters, page: PageParams) -> Page[TaskRead]:
    conditions: list[Any] = [Task.owner_id == user.id]
    if filters.status:
        conditions.append(Task.status.in_(filters.status))
    if filters.priority:
        conditions.append(Task.priority.in_(filters.priority))
    if filters.workflow_id:
        conditions.append(Task.workflow_id == filters.workflow_id)
    if filters.due_before:
        conditions.append(Task.due_at < filters.due_before)
    if filters.due_after:
        conditions.append(Task.due_at >= filters.due_after)
    if filters.q and filters.q.strip():
        pattern = like_pattern(filters.q.strip())
        conditions.append(
            or_(
                Task.title.ilike(pattern, escape="\\"),
                Task.description.ilike(pattern, escape="\\"),
            )
        )

    total = db.scalar(select(func.count()).select_from(Task).where(*conditions)) or 0
    rows = db.scalars(
        select(Task)
        .where(*conditions)
        .order_by(*_ORDER[filters.sort], Task.id)
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return Page(
        items=[TaskRead.model_validate(t) for t in rows],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


def _sync_completed_at(task: Task) -> None:
    if task.status == TaskStatus.DONE and task.completed_at is None:
        task.completed_at = datetime.now(UTC)
    elif task.status != TaskStatus.DONE:
        task.completed_at = None


def create_task(db: Session, user: User, data: TaskCreate, request: Request | None = None) -> Task:
    task = Task(owner_id=user.id, **data.model_dump())
    _sync_completed_at(task)
    db.add(task)
    db.flush()
    audit.record(
        db,
        "task.created",
        user_id=user.id,
        entity_type="task",
        entity_id=task.id,
        details={"title": task.title},
        request=request,
    )
    db.commit()
    db.refresh(task)
    return task


def apply_changes(task: Task, changes: dict[str, Any]) -> dict[str, Any]:
    """Set the changed fields on ``task`` (no commit) and return a from/to diff."""
    diff: dict[str, Any] = {}
    for field, value in changes.items():
        old = getattr(task, field)
        if old != value:
            setattr(task, field, value)
            diff[field] = {"from": _jsonable(old), "to": _jsonable(value)}
    if diff:
        _sync_completed_at(task)
    return diff


def update_task(
    db: Session, user: User, task_id: uuid.UUID, data: TaskUpdate, request: Request | None = None
) -> Task:
    task = get_owned_task(db, user, task_id)
    changes = apply_changes(task, data.model_dump(exclude_unset=True))
    if changes:
        audit.record(
            db,
            "task.updated",
            user_id=user.id,
            entity_type="task",
            entity_id=task.id,
            details={"changes": changes},
            request=request,
        )
        db.commit()
        db.refresh(task)
    return task


def delete_task(
    db: Session, user: User, task_id: uuid.UUID, request: Request | None = None
) -> None:
    task = get_owned_task(db, user, task_id)
    audit.record(
        db,
        "task.deleted",
        user_id=user.id,
        entity_type="task",
        entity_id=task.id,
        details={"title": task.title},
        request=request,
    )
    db.delete(task)
    db.commit()


def _jsonable(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if hasattr(value, "value"):  # enums
        return value.value
    return value
