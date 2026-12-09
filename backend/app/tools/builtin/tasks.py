"""Task tools. Reads are free; writes require human approval when an agent calls them."""

import uuid

from pydantic import AwareDatetime, Field, field_validator, model_validator

from app.core.errors import AppError
from app.models import Task, TaskPriority, TaskStatus
from app.schemas.common import PageParams
from app.schemas.task import TaskFilters
from app.services import audit
from app.services import tasks as task_service
from app.tools.base import ToolContext, ToolError, ToolInput, ToolOutput, ToolSpec


def _title(value: str) -> str:
    value = " ".join(value.split())
    if not value:
        raise ValueError("Title cannot be blank.")
    return value


# --- list_tasks -----------------------------------------------------------------------


class ListTasksInput(ToolInput):
    status: list[TaskStatus] | None = None
    priority: list[TaskPriority] | None = None
    query: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=20, ge=1, le=50)


class TaskSummary(ToolOutput):
    id: uuid.UUID
    title: str
    priority: TaskPriority
    status: TaskStatus
    due_at: str | None


class ListTasksOutput(ToolOutput):
    tasks: list[TaskSummary]
    total: int


def list_tasks(ctx: ToolContext, args: ListTasksInput) -> ListTasksOutput:
    page = task_service.list_tasks(
        ctx.db,
        ctx.user,
        TaskFilters(status=args.status, priority=args.priority, q=args.query),
        PageParams(limit=args.limit, offset=0),
    )
    return ListTasksOutput(
        total=page.total,
        tasks=[
            TaskSummary(
                id=t.id,
                title=t.title,
                priority=t.priority,
                status=t.status,
                due_at=t.due_at.isoformat() if t.due_at else None,
            )
            for t in page.items
        ],
    )


# --- create_task ----------------------------------------------------------------------


class CreateTaskInput(ToolInput):
    title: str = Field(
        min_length=1,
        max_length=200,
        description="Short task name only, a few words. Never put priority, dates or notes here.",
    )
    description: str | None = Field(
        default=None, max_length=5000, description="Optional extra detail; null if none given."
    )
    priority: TaskPriority = Field(
        default=TaskPriority.MEDIUM,
        description="Exactly the priority the user asked for (low, medium, high or urgent).",
    )
    due_at: AwareDatetime | None = Field(
        default=None, description="ISO 8601 date-time with timezone, or null if none given."
    )

    @field_validator("title")
    @classmethod
    def _check_title(cls, value: str) -> str:
        return _title(value)


class CreateTaskOutput(ToolOutput):
    task_id: uuid.UUID
    title: str


def create_task(ctx: ToolContext, args: CreateTaskInput) -> CreateTaskOutput:
    task = Task(
        owner_id=ctx.user.id,
        workflow_id=ctx.workflow_id,
        title=args.title,
        description=args.description or None,
        priority=args.priority,
        due_at=args.due_at,
    )
    ctx.db.add(task)
    ctx.db.flush()
    audit.record(
        ctx.db,
        "task.created",
        user_id=ctx.user.id,
        entity_type="task",
        entity_id=task.id,
        details={"title": task.title, "via": "agent_tool", "workflow_id": str(ctx.workflow_id)},
    )
    return CreateTaskOutput(task_id=task.id, title=task.title)


# --- update_task ----------------------------------------------------------------------


class UpdateTaskInput(ToolInput):
    task_id: uuid.UUID
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    due_at: AwareDatetime | None = None

    @field_validator("title")
    @classmethod
    def _check_title(cls, value: str | None) -> str | None:
        return None if value is None else _title(value)

    @model_validator(mode="after")
    def _something_to_change(self) -> "UpdateTaskInput":
        if not (self.model_fields_set - {"task_id"}):
            raise ValueError("Provide at least one field to change.")
        for name in ("title", "priority", "status"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null.")
        return self


class UpdateTaskOutput(ToolOutput):
    task_id: uuid.UUID
    changed_fields: list[str]


def update_task(ctx: ToolContext, args: UpdateTaskInput) -> UpdateTaskOutput:
    # Uses the no-commit helper: the executor owns the transaction (and its savepoint).
    try:
        task = task_service.get_owned_task(ctx.db, ctx.user, args.task_id)
    except AppError as exc:
        raise ToolError("That task does not exist.", code="not_found") from exc
    changes = task_service.apply_changes(
        task, args.model_dump(exclude_unset=True, exclude={"task_id"})
    )
    if changes:
        audit.record(
            ctx.db,
            "task.updated",
            user_id=ctx.user.id,
            entity_type="task",
            entity_id=task.id,
            details={"changes": changes, "via": "agent_tool"},
        )
    return UpdateTaskOutput(task_id=task.id, changed_fields=sorted(changes))


LIST_TASKS = ToolSpec(
    name="list_tasks",
    description="List the user's tasks, optionally filtered by status, priority or a search term.",
    input_model=ListTasksInput,
    output_model=ListTasksOutput,
    handler=list_tasks,
    permission="tasks:read",
)

CREATE_TASK = ToolSpec(
    name="create_task",
    description="Create a task with a title, optional description, priority and due date.",
    input_model=CreateTaskInput,
    output_model=CreateTaskOutput,
    handler=create_task,
    permission="tasks:write",
    side_effect="internal_write",
    requires_approval=True,
    approval_reason="Adds a new record to your task list.",
)

UPDATE_TASK = ToolSpec(
    name="update_task",
    description="Change an existing task's title, description, priority, status or due date.",
    input_model=UpdateTaskInput,
    output_model=UpdateTaskOutput,
    handler=update_task,
    permission="tasks:write",
    side_effect="internal_write",
    requires_approval=True,
    approval_reason="Modifies an existing business record.",
)
