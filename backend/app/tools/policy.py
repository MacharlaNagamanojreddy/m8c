"""Who may use which tool, decided entirely by application code.

Three independent gates must all pass for a call to run:
1. the tool is not disabled by operations (DISABLED_TOOLS),
2. the workflow's type allows the tool (so an email workflow cannot touch tasks),
3. the user holds the tool's permission.
Sensitive tools then go through human approval on top of these.
"""

from app.models import User, UserRole, Workflow, WorkflowType

ALL_PERMISSIONS = frozenset(
    {
        "tasks:read",
        "tasks:write",
        "search:use",
        "drafts:write",
        "email:send",
        "approvals:request",
    }
)

ROLE_PERMISSIONS: dict[UserRole, frozenset[str]] = {
    UserRole.USER: ALL_PERMISSIONS,
    UserRole.ADMIN: ALL_PERMISSIONS,
    UserRole.VIEWER: frozenset({"tasks:read"}),
}

_APPROVAL = {"request_human_approval"}

WORKFLOW_TOOLSETS: dict[WorkflowType, frozenset[str]] = {
    WorkflowType.EMAIL_DRAFT: frozenset({"generate_email_draft", "send_email"} | _APPROVAL),
    WorkflowType.MEETING_PREP: frozenset(
        {"create_meeting_agenda", "generate_report", "list_tasks", "create_task"} | _APPROVAL
    ),
    WorkflowType.RESEARCH: frozenset({"search_information", "generate_report"} | _APPROVAL),
    WorkflowType.TASK_MANAGEMENT: frozenset(
        {"list_tasks", "create_task", "update_task"} | _APPROVAL
    ),
    WorkflowType.GENERAL: frozenset(
        {
            "list_tasks",
            "create_task",
            "update_task",
            "search_information",
            "generate_email_draft",
            "send_email",
            "create_meeting_agenda",
            "generate_report",
        }
        | _APPROVAL
    ),
}


def permissions_for(user: User) -> frozenset[str]:
    return ROLE_PERMISSIONS.get(user.role, frozenset())


def toolset_for(workflow: Workflow) -> frozenset[str]:
    return WORKFLOW_TOOLSETS[workflow.workflow_type]


def workflow_types_allowing(tool_name: str) -> list[str]:
    return sorted(t.value for t, tools in WORKFLOW_TOOLSETS.items() if tool_name in tools)
