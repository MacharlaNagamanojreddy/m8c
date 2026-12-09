"""request_human_approval: lets the agent ask a person to decide something.

It only ever creates a *pending* request. The agent cannot approve, and a request created
this way is not bound to any tool, so approving it executes nothing by itself.
"""

import uuid
from typing import Literal

from pydantic import Field

from app.approvals.manager import create_approval_request
from app.tools.base import ToolContext, ToolError, ToolInput, ToolOutput, ToolSpec


class RequestHumanApprovalInput(ToolInput):
    title: str = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=1, max_length=2000, description="Why a person must decide.")
    proposed_action: str = Field(min_length=1, max_length=2000)


class RequestHumanApprovalOutput(ToolOutput):
    approval_id: uuid.UUID
    status: Literal["pending"] = "pending"
    note: str = "Waiting for a person to decide. This is not an approval."


def request_human_approval(
    ctx: ToolContext, args: RequestHumanApprovalInput
) -> RequestHumanApprovalOutput:
    if ctx.workflow_id is None:
        raise ToolError("Approvals belong to a workflow.", code="no_workflow")
    approval = create_approval_request(
        ctx.db,
        ctx.user,
        workflow_id=ctx.workflow_id,
        step_id=ctx.step_id,
        tool_execution_id=None,
        action="manual_review",
        title=args.title,
        reason=args.reason,
        payload={"proposed_action": args.proposed_action},
    )
    return RequestHumanApprovalOutput(approval_id=approval.id)


REQUEST_HUMAN_APPROVAL = ToolSpec(
    name="request_human_approval",
    description=(
        "Ask the user to review and decide on a proposed action. Creates a pending request "
        "and pauses the workflow; it can never approve anything itself."
    ),
    input_model=RequestHumanApprovalInput,
    output_model=RequestHumanApprovalOutput,
    handler=request_human_approval,
    permission="approvals:request",
)
