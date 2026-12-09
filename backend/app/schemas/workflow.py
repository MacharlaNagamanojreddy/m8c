import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import AgentRole, StepStatus, WorkflowStatus, WorkflowType


class WorkflowCreate(BaseModel):
    request: str = Field(min_length=3, max_length=4000, description="The task, in plain language.")
    title: str | None = Field(default=None, max_length=200)
    workflow_type: WorkflowType = WorkflowType.GENERAL

    @field_validator("request")
    @classmethod
    def _strip_request(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Describe the task in at least a few words.")
        return value

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return " ".join(value.split()) or None


class WorkflowStepRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    position: int
    name: str
    description: str | None
    agent: AgentRole
    tool_name: str | None
    depends_on: list[int]
    instructions: str | None
    rationale: str | None
    requires_approval: bool
    status: StepStatus
    output: dict[str, Any] | None
    error: str | None
    attempts: int
    started_at: datetime | None
    completed_at: datetime | None


class WorkflowSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    workflow_type: WorkflowType
    status: WorkflowStatus
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class WorkflowRead(WorkflowSummary):
    request: str
    plan: dict[str, Any] | None
    result: dict[str, Any] | None
    error: str | None
    steps: list[WorkflowStepRead]


class WorkflowEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    step_id: uuid.UUID | None
    event_type: str
    message: str
    data: dict[str, Any] | None
    created_at: datetime


class WorkflowFilters(BaseModel):
    status: list[WorkflowStatus] | None = None
    workflow_type: list[WorkflowType] | None = None
    q: str | None = Field(default=None, max_length=200)
