import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import ApprovalStatus, TimestampMixin, UUIDPrimaryKeyMixin, str_enum

if TYPE_CHECKING:
    from app.models.workflow import Workflow


class ApprovalRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A sensitive action the agent proposed, waiting for (or decided by) a person.

    ``decided_by_id`` is set only by the approve/reject API from an authenticated user;
    nothing the model outputs can fill it.
    """

    __tablename__ = "approval_requests"
    __table_args__ = (
        Index("ix_approval_requests_owner_status", "owner_id", "status"),
        # At most one open approval per step: a resumed or retried step cannot stack requests.
        Index(
            "uq_approval_requests_pending_step",
            "step_id",
            unique=True,
            postgresql_where=text("status = 'pending' AND step_id IS NOT NULL"),
        ),
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    workflow_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE"), index=True
    )
    step_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workflow_steps.id", ondelete="SET NULL")
    )
    tool_execution_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tool_executions.id", ondelete="SET NULL")
    )
    action: Mapped[str] = mapped_column(String(64))  # tool name, e.g. "send_email"
    title: Mapped[str] = mapped_column(String(200))
    reason: Mapped[str] = mapped_column(Text)  # why approval is required
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)  # exact proposed action
    status: Mapped[ApprovalStatus] = mapped_column(
        str_enum(ApprovalStatus, "approval_status"),
        default=ApprovalStatus.PENDING,
        server_default=ApprovalStatus.PENDING.value,
    )
    decided_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    workflow: Mapped["Workflow"] = relationship(back_populates="approval_requests")
