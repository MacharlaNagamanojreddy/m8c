"""Workflow templates for the four supported business use cases (Milestone 8).

Templates only pre-fill a request and type; the planner still builds the actual plan and
code still validates it against the type's toolset.
"""

from pydantic import BaseModel

from app.models import WorkflowType


class WorkflowTemplate(BaseModel):
    key: str
    title: str
    description: str
    workflow_type: WorkflowType
    request_hint: str
    uses_approval: bool


TEMPLATES: list[WorkflowTemplate] = [
    WorkflowTemplate(
        key="research",
        title="Research a topic",
        description="Search the web, synthesise findings with sources, and produce a report.",
        workflow_type=WorkflowType.RESEARCH,
        request_hint="Research the current state of <topic> and write a short report with sources.",
        uses_approval=False,
    ),
    WorkflowTemplate(
        key="email",
        title="Draft and send an email",
        description="Draft an email, review it, and send only after you approve.",
        workflow_type=WorkflowType.EMAIL_DRAFT,
        request_hint="Email <name> at <address> to <purpose>. Keep it short and friendly.",
        uses_approval=True,
    ),
    WorkflowTemplate(
        key="meeting",
        title="Prepare a meeting",
        description="Build an agenda, pull open tasks, and create follow-up tasks.",
        workflow_type=WorkflowType.MEETING_PREP,
        request_hint="Prepare an agenda for <meeting> on <date> covering <topics>.",
        uses_approval=False,
    ),
    WorkflowTemplate(
        key="tasks",
        title="Manage tasks",
        description="Create and update tasks from a plain-language request.",
        workflow_type=WorkflowType.TASK_MANAGEMENT,
        request_hint="Create tasks for <project> and mark <item> as done.",
        uses_approval=False,
    ),
]
