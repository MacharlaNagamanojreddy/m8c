import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models import UserRole
from app.schemas.auth import UserRead
from app.schemas.task import TaskRead
from app.schemas.workflow import WorkflowSummary


class AdminUserUpdate(BaseModel):
    """Only the fields an admin may change. Omitted fields are left as they are."""

    model_config = ConfigDict(extra="forbid")

    role: UserRole | None = None
    is_active: bool | None = None


class AuditEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    action: str
    user_id: uuid.UUID | None
    user_email: str | None = None
    entity_type: str | None
    entity_id: uuid.UUID | None
    details: dict[str, Any] | None
    ip_address: str | None


class AdminTool(BaseModel):
    name: str
    description: str
    enabled: bool
    # Why the switch cannot be used (safety control, or set on the server), if it cannot.
    locked_reason: str | None = None


class AdminToolUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


class RoleCount(BaseModel):
    role: UserRole
    count: int


class AdminWorkflow(WorkflowSummary):
    request: str


class UserDetail(BaseModel):
    """Everything one account owns, read-only. Lists hold the newest items; counts are totals."""

    user: UserRead
    task_count: int
    workflow_count: int
    pending_approvals: int
    tasks: list[TaskRead]
    workflows: list[AdminWorkflow]
    activity: list[AuditEntry]
