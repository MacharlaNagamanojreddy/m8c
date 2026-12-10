import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import CreatedAtMixin


class DisabledTool(CreatedAtMixin, Base):
    """A tool an administrator switched off for everyone. A row means "off"."""

    __tablename__ = "disabled_tools"

    tool_name: Mapped[str] = mapped_column(String(64), primary_key=True)
    disabled_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
