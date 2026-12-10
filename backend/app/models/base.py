"""Shared column helpers and status enums for the ORM models.

Statuses are stored as VARCHAR with a CHECK constraint (``native_enum=False``) rather
than PostgreSQL ENUM types: adding a status later is a plain migration, not an
``ALTER TYPE`` that cannot run inside a transaction.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column


def str_enum(enum_cls: type[enum.Enum], name: str) -> Enum:
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [m.value for m in members],
        validate_strings=True,
    )


class UUIDPrimaryKeyMixin:
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TimestampMixin(CreatedAtMixin):
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class UserRole(enum.StrEnum):
    USER = "user"
    ADMIN = "admin"
    VIEWER = "viewer"  # read-only: can look, cannot run, approve or change anything


class WorkflowType(enum.StrEnum):
    GENERAL = "general"
    EMAIL_DRAFT = "email_draft"
    MEETING_PREP = "meeting_prep"
    RESEARCH = "research"
    TASK_MANAGEMENT = "task_management"


class WorkflowStatus(enum.StrEnum):
    DRAFT = "draft"
    PLANNING = "planning"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(enum.StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class AgentRole(enum.StrEnum):
    PLANNER = "planner"
    RESEARCH = "research"
    EXECUTION = "execution"
    REVIEWER = "reviewer"


class TaskPriority(enum.StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class TaskStatus(enum.StrEnum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    CANCELLED = "cancelled"


class ToolExecutionStatus(enum.StrEnum):
    PENDING = "pending"
    AWAITING_APPROVAL = "awaiting_approval"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    BLOCKED = "blocked"  # refused by validation or permissions; never ran
    REJECTED = "rejected"  # a person rejected the approval; never ran


class ApprovalStatus(enum.StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class EmailTokenPurpose(enum.StrEnum):
    VERIFY = "verify"
    RESET = "reset"
