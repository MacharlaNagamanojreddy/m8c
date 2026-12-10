"""Builds the ToolContext for a user (and optionally one of their workflows)."""

import uuid

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import User, Workflow
from app.tools.base import Providers, ToolContext, ToolSpec
from app.tools.policy import permissions_for, toolset_for
from app.tools.providers import build_email_provider, build_search_provider


def default_providers() -> Providers:
    settings = get_settings()
    return Providers(search=build_search_provider(settings), email=build_email_provider(settings))


def build_context(
    db: Session,
    user: User,
    workflow: Workflow | None = None,
    *,
    step_id: uuid.UUID | None = None,
    providers: Providers | None = None,
) -> ToolContext:
    return ToolContext(
        db=db,
        user=user,
        permissions=permissions_for(user),
        providers=providers or default_providers(),
        workflow_id=workflow.id if workflow else None,
        step_id=step_id,
        allowed_tools=toolset_for(workflow) if workflow else None,
    )


def unavailable_reason(
    spec: ToolSpec,
    permissions: frozenset[str],
    providers: Providers,
    disabled: frozenset[str],
) -> str | None:
    """Why this tool cannot run for this user right now, or None if it can."""
    if spec.name in disabled:
        return "Disabled by the administrator."
    if spec.permission not in permissions:
        return "Your account does not have permission to use this tool."
    if spec.provider == "search" and providers.search is None:
        return "No search provider is configured."
    if spec.provider == "email" and providers.email is None:
        return "No email provider is configured, so nothing can be sent."
    return None
