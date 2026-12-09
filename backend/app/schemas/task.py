import enum
import uuid
from datetime import datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import TaskPriority, TaskStatus


def _clean_title(value: str) -> str:
    value = " ".join(value.split())
    if not value:
        raise ValueError("Title cannot be blank.")
    return value


def _clean_description(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.TODO
    due_at: AwareDatetime | None = None

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        return _clean_title(value)

    @field_validator("description")
    @classmethod
    def _description(cls, value: str | None) -> str | None:
        return _clean_description(value)


class TaskUpdate(BaseModel):
    """Partial update: only fields present in the request body change.

    ``description`` and ``due_at`` may be sent as ``null`` to clear them.
    """

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    due_at: AwareDatetime | None = None

    @field_validator("title")
    @classmethod
    def _title(cls, value: str | None) -> str | None:
        return None if value is None else _clean_title(value)

    @field_validator("description")
    @classmethod
    def _description(cls, value: str | None) -> str | None:
        return _clean_description(value)

    @model_validator(mode="after")
    def _non_nullable_fields(self) -> "TaskUpdate":
        for name in ("title", "priority", "status"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null.")
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        return self


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str | None
    priority: TaskPriority
    status: TaskStatus
    due_at: datetime | None
    completed_at: datetime | None
    workflow_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class TaskSort(enum.StrEnum):
    NEWEST = "-created_at"
    OLDEST = "created_at"
    DUE_SOONEST = "due_at"
    DUE_LATEST = "-due_at"
    PRIORITY = "priority"  # urgent first


class TaskFilters(BaseModel):
    status: list[TaskStatus] | None = None
    priority: list[TaskPriority] | None = None
    q: str | None = Field(default=None, max_length=200)
    due_before: AwareDatetime | None = None
    due_after: AwareDatetime | None = None
    workflow_id: uuid.UUID | None = None
    sort: TaskSort = TaskSort.NEWEST
