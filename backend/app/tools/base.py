"""Core types for the tool system.

A tool is a named, described, schema-validated capability that application code (never the
model) decides whether to run. The model only proposes ``(tool_name, arguments)``.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.models import User

SideEffect = Literal["none", "internal_write", "external_read", "external_write"]


class ToolInput(BaseModel):
    """Base for tool arguments. Unknown fields are rejected, not silently ignored, so the
    model cannot smuggle extra parameters (such as an ``approved`` flag) through a call."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ToolOutput(BaseModel):
    pass


class ToolError(Exception):
    """A tool failed in an expected way. ``retryable`` tells the workflow whether a retry
    can help (timeouts, rate limits) or not (bad credentials, missing provider)."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "tool_error",
        retryable: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.retryable = retryable
        self.details = details or {}


@dataclass(frozen=True)
class Providers:
    """External integrations. ``None`` means not configured."""

    search: "SearchProvider | None" = None
    email: "EmailProvider | None" = None


@dataclass(frozen=True)
class ToolContext:
    """Everything a tool call is allowed to touch. Built by application code only."""

    db: Session
    user: User
    permissions: frozenset[str]
    providers: Providers = field(default_factory=Providers)
    workflow_id: uuid.UUID | None = None
    step_id: uuid.UUID | None = None
    # Tools this workflow may use; None means no workflow-level restriction.
    allowed_tools: frozenset[str] | None = None


Handler = Callable[[ToolContext, Any], ToolOutput]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_model: type[ToolInput]
    output_model: type[ToolOutput]
    handler: Handler
    permission: str
    side_effect: SideEffect = "none"
    # Sensitive tools never run directly: the executor turns the call into an approval request.
    requires_approval: bool = False
    approval_reason: str = ""
    # Integration this tool depends on ("search" or "email"); None if self-contained.
    provider: Literal["search", "email"] | None = None

    def __post_init__(self) -> None:
        if self.requires_approval and not self.approval_reason:
            raise ValueError(f"Tool {self.name!r} requires approval but gives no reason.")
        if self.side_effect == "external_write" and not self.requires_approval:
            raise ValueError(f"External-write tool {self.name!r} must require approval.")

    def json_schema(self) -> dict[str, Any]:
        return self.input_model.model_json_schema()


# Imported late: provider protocols live in providers.py, which imports from this module.
from app.tools.providers import EmailProvider, SearchProvider  # noqa: E402
