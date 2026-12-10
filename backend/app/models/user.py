from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Integer, String, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import get_settings
from app.db.base import Base
from app.models.base import TimestampMixin, UserRole, UUIDPrimaryKeyMixin, str_enum

if TYPE_CHECKING:
    from app.models.task import Task
    from app.models.workflow import Workflow


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    # Stored lower-cased by the service layer; the unique index enforces one account per address.
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(
        str_enum(UserRole, "user_role"), default=UserRole.USER, server_default=UserRole.USER.value
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Copied into access tokens; raising it signs out every earlier session.
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    workflows: Mapped[list["Workflow"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", passive_deletes=True
    )
    tasks: Mapped[list["Task"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", passive_deletes=True
    )

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def needs_verification(self) -> bool:
        return get_settings().require_email_verification and not self.email_verified

    def __repr__(self) -> str:
        return f"<User {self.email}>"
