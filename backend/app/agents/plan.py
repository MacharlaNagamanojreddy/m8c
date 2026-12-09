"""Execution plans: what the model proposes, and what application code accepts.

The model returns a ``PlanDraft``. It is only a proposal: ``validate_draft`` checks every
rule in code and builds the ``ExecutionPlan`` that is stored. In particular the model cannot
decide which tools exist, which are allowed, or which need approval; those come from the
registry and the workflow's toolset, never from the model's text.
"""

from typing import Literal

from pydantic import BaseModel, Field

from app.models import WorkflowType
from app.tools.base import SideEffect
from app.tools.registry import ToolRegistry

MAX_STEPS = 12
MAX_TEXT = 600

AgentName = Literal["research", "execution", "reviewer"]

# Tool -> the one agent role allowed to run it. (Reasoning-only steps have no tool.)
_RESEARCH_TOOLS = {"search_information"}


class PlanStepDraft(BaseModel):
    """One step as proposed by the model. No arguments: they are produced when the step
    runs, from ``instructions``, and validated against the tool's schema then."""

    name: str
    description: str
    agent: AgentName
    tool_name: str | None = None
    instructions: str
    depends_on: list[int] = Field(default_factory=list)
    rationale: str


class PlanDraft(BaseModel):
    objective: str
    assumptions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    steps: list[PlanStepDraft]


class PlannedStep(BaseModel):
    position: int
    name: str
    description: str
    agent: AgentName
    tool_name: str | None
    instructions: str
    depends_on: list[int]
    rationale: str
    # Derived from the registry by code. Never taken from the model.
    requires_approval: bool
    side_effect: SideEffect | None


class ExecutionPlan(BaseModel):
    objective: str
    workflow_type: WorkflowType
    assumptions: list[str]
    open_questions: list[str]
    steps: list[PlannedStep]
    approvals_required: int
    model: str


class PlanValidationError(Exception):
    """The proposal broke one or more rules. ``problems`` is fed back to the model once."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def _ancestors(step_index: int, deps: list[list[int]]) -> set[int]:
    seen: set[int] = set()
    stack = list(deps[step_index])
    while stack:
        i = stack.pop()
        if i not in seen:
            seen.add(i)
            stack.extend(deps[i])
    return seen


def validate_draft(
    draft: PlanDraft,
    *,
    registry: ToolRegistry,
    allowed_tools: frozenset[str],
    workflow_type: WorkflowType,
    model: str,
) -> ExecutionPlan:
    problems: list[str] = []
    steps = draft.steps

    if not draft.objective.strip():
        problems.append("The objective is empty.")
    if not steps:
        problems.append("The plan has no steps.")
    if len(steps) > MAX_STEPS:
        problems.append(f"The plan has {len(steps)} steps; the maximum is {MAX_STEPS}.")

    deps: list[list[int]] = []
    for i, step in enumerate(steps[: MAX_STEPS + 1]):
        label = f"Step {i} ({step.name or 'unnamed'})"
        if not step.name.strip() or not step.instructions.strip():
            problems.append(f"{label}: name and instructions are required.")
        for field, value in (
            ("description", step.description),
            ("instructions", step.instructions),
            ("rationale", step.rationale),
        ):
            if len(value) > MAX_TEXT:
                problems.append(f"{label}: {field} is longer than {MAX_TEXT} characters.")

        # Dependencies must point at earlier steps, once each: this also rules out cycles.
        bad = [d for d in step.depends_on if not 0 <= d < i]
        if bad:
            problems.append(
                f"{label}: depends_on must reference earlier steps (0-{i - 1}), got {bad}."
            )
        if len(set(step.depends_on)) != len(step.depends_on):
            problems.append(f"{label}: depends_on lists a step more than once.")
        deps.append([d for d in step.depends_on if 0 <= d < i])

        tool = step.tool_name
        if tool is not None:
            if tool not in registry:
                problems.append(f"{label}: there is no tool named '{tool}'.")
            elif tool not in allowed_tools:
                problems.append(f"{label}: '{tool}' is not available for this kind of workflow.")
            elif step.agent == "reviewer":
                problems.append(f"{label}: reviewer steps check results and use no tool.")
            elif tool in _RESEARCH_TOOLS and step.agent != "research":
                problems.append(f"{label}: '{tool}' must be run by the research agent.")
            elif tool not in _RESEARCH_TOOLS and step.agent != "execution":
                problems.append(f"{label}: '{tool}' must be run by the execution agent.")
        else:
            if step.agent == "execution":
                problems.append(f"{label}: execution steps must name a tool.")

    # Sending needs a draft: an email can only be sent after a draft step it depends on.
    for i, step in enumerate(steps[: MAX_STEPS + 1]):
        if step.tool_name == "send_email":
            upstream = _ancestors(i, deps)
            if not any(steps[j].tool_name == "generate_email_draft" for j in upstream):
                problems.append(
                    f"Step {i} ({step.name}): send_email must depend on a "
                    "generate_email_draft step."
                )

    if problems:
        raise PlanValidationError(problems)

    planned: list[PlannedStep] = []
    for i, step in enumerate(steps):
        spec = registry.get(step.tool_name) if step.tool_name else None
        planned.append(
            PlannedStep(
                position=i,
                name=" ".join(step.name.split()),
                description=step.description.strip(),
                agent=step.agent,
                tool_name=step.tool_name,
                instructions=step.instructions.strip(),
                depends_on=sorted(step.depends_on),
                rationale=step.rationale.strip(),
                requires_approval=bool(spec and spec.requires_approval),
                side_effect=spec.side_effect if spec else None,
            )
        )
    return ExecutionPlan(
        objective=draft.objective.strip(),
        workflow_type=workflow_type,
        assumptions=[a.strip() for a in draft.assumptions if a.strip()][:10],
        open_questions=[q.strip() for q in draft.open_questions if q.strip()][:10],
        steps=planned,
        approvals_required=sum(1 for s in planned if s.requires_approval),
        model=model,
    )
