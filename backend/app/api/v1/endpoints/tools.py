from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.tools import ToolInfo
from app.tools.context import default_providers, unavailable_reason
from app.tools.policy import permissions_for, workflow_types_allowing
from app.tools.registry import get_registry
from app.tools.switches import disabled_tool_names

router = APIRouter(prefix="/tools", tags=["tools"])


@router.get(
    "",
    response_model=list[ToolInfo],
    summary="The tools agents can use, with their schemas, approval rules and availability",
)
def list_tools(db: DbSession, user: CurrentUser) -> list[ToolInfo]:
    """Read-only catalogue. There is deliberately no endpoint that runs a tool directly:
    tools run only inside workflows, through the executor's permission and approval checks."""
    permissions = permissions_for(user)
    providers = default_providers()
    disabled = disabled_tool_names(db)
    result = []
    for spec in get_registry().all():
        reason = unavailable_reason(spec, permissions, providers, disabled)
        result.append(
            ToolInfo(
                name=spec.name,
                description=spec.description,
                permission=spec.permission,
                side_effect=spec.side_effect,
                requires_approval=spec.requires_approval,
                approval_reason=spec.approval_reason or None,
                provider=spec.provider,
                workflow_types=workflow_types_allowing(spec.name),
                input_schema=spec.json_schema(),
                available=reason is None,
                unavailable_reason=reason,
            )
        )
    return result
