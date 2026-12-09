from typing import Any, Literal

from pydantic import BaseModel


class ToolInfo(BaseModel):
    name: str
    description: str
    permission: str
    side_effect: Literal["none", "internal_write", "external_read", "external_write"]
    requires_approval: bool
    approval_reason: str | None
    provider: Literal["search", "email"] | None
    workflow_types: list[str]
    input_schema: dict[str, Any]
    available: bool
    unavailable_reason: str | None
