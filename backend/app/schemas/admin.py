import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models import UserRole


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
