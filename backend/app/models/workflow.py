import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import (
    AgentRole,
    CreatedAtMixin,
    StepStatus,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    WorkflowStatus,
    WorkflowType,
    str_enum,
)

if TYPE_CHECKING:
    from app.models.approval import ApprovalRequest
    from app.models.user import User


class Workflow(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One user request and everything the agents did to fulfil it."""

    __tablename__ = "workflows"
    __table_args__ = (
        Index("ix_workflows_owner_status", "owner_id", "status"),
        Index("ix_workflows_owner_created", "owner_id", text("created_at DESC")),
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    request: Mapped[str] = mapped_column(Text)  # the user's natural-language request, verbatim
    workflow_type: Mapped[WorkflowType] = mapped_column(
        str_enum(WorkflowType, "workflow_type"),
        default=WorkflowType.GENERAL,
        server_default=WorkflowType.GENERAL.value,
    )
    status: Mapped[WorkflowStatus] = mapped_column(
        str_enum(WorkflowStatus, "workflow_status"),
        default=WorkflowStatus.DRAFT,
        server_default=WorkflowStatus.DRAFT.value,
    )
    # LangGraph thread that holds this workflow's checkpoints (Milestone 6).
    thread_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    plan: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    owner: Mapped["User"] = relationship(back_populates="workflows")
    steps: Mapped[list["WorkflowStep"]] = relationship(
        back_populates="workflow",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="WorkflowStep.position",
    )
    events: Mapped[list["WorkflowEvent"]] = relationship(
        back_populates="workflow",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="WorkflowEvent.id",
    )
    approval_requests: Mapped[list["ApprovalRequest"]] = relationship(
        back_populates="workflow", cascade="all, delete-orphan", passive_deletes=True
    )


class WorkflowStep(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One planned step; the planner creates these, the graph advances their status."""

    __tablename__ = "workflow_steps"
    __table_args__ = (
        UniqueConstraint("workflow_id", "position", name="uq_workflow_steps_workflow_position"),
    )

    # Indexed by the unique (workflow_id, position) constraint.
    workflow_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workflows.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    agent: Mapped[AgentRole] = mapped_column(str_enum(AgentRole, "agent_role"))
    tool_name: Mapped[str | None] = mapped_column(String(64))
    # Positions of steps that must complete first.
    depends_on: Mapped[list[int]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    status: Mapped[StepStatus] = mapped_column(
        str_enum(StepStatus, "step_status"),
        default=StepStatus.PENDING,
        server_default=StepStatus.PENDING.value,
    )
    input: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    output: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    workflow: Mapped[Workflow] = relationship(back_populates="steps")

    # The planner stores these in ``input``; exposed read-only for the API.
    @property
    def instructions(self) -> str | None:
        return (self.input or {}).get("instructions")

    @property
    def rationale(self) -> str | None:
        return (self.input or {}).get("rationale")

    @property
    def requires_approval(self) -> bool:
        return bool((self.input or {}).get("requires_approval"))


class WorkflowEvent(CreatedAtMixin, Base):
    """Append-only timeline of a workflow. A BIGINT identity key gives a strict order."""

    __tablename__ = "workflow_events"
    __table_args__ = (Index("ix_workflow_events_workflow_id_id", "workflow_id", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    workflow_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workflows.id", ondelete="CASCADE"))
    step_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workflow_steps.id", ondelete="SET NULL")
    )
    event_type: Mapped[str] = mapped_column(String(64))
    message: Mapped[str] = mapped_column(Text)
    data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    workflow: Mapped[Workflow] = relationship(back_populates="events")
