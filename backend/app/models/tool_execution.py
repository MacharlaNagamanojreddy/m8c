import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import CreatedAtMixin, ToolExecutionStatus, UUIDPrimaryKeyMixin, str_enum


class ToolExecution(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Record of one tool call: what was asked, whether it was allowed, and what happened.

    Blocked and rejected calls are recorded too, so the audit trail shows what the agent
    attempted, not only what succeeded.
    """

    __tablename__ = "tool_executions"
    __table_args__ = (
        Index("ix_tool_executions_owner_created", "owner_id", "created_at"),
        Index("ix_tool_executions_tool_status", "tool_name", "status"),
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE"), index=True
    )
    step_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workflow_steps.id", ondelete="SET NULL"), index=True
    )
    tool_name: Mapped[str] = mapped_column(String(64))
    arguments: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    status: Mapped[ToolExecutionStatus] = mapped_column(
        str_enum(ToolExecutionStatus, "tool_execution_status"),
        default=ToolExecutionStatus.PENDING,
        server_default=ToolExecutionStatus.PENDING.value,
    )
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    attempt: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    # Same key = same action: a retried or resumed side effect runs at most once.
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
