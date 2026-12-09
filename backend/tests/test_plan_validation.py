"""Code-side plan validation: the model proposes, these rules dispose."""

import pytest

from app.agents.plan import MAX_STEPS, PlanValidationError, validate_draft
from app.models import WorkflowType
from app.tools.policy import WORKFLOW_TOOLSETS
from app.tools.registry import build_default_registry
from tests.llm_support import draft, email_plan, step

REGISTRY = build_default_registry()
GENERAL = WORKFLOW_TOOLSETS[WorkflowType.GENERAL]


def check(plan, allowed=GENERAL, wtype=WorkflowType.GENERAL):
    return validate_draft(
        plan, registry=REGISTRY, allowed_tools=allowed, workflow_type=wtype, model="m"
    )


def problems(plan, **kw) -> str:
    with pytest.raises(PlanValidationError) as exc:
        check(plan, **kw)
    return " | ".join(exc.value.problems)


def test_valid_plan_is_normalised_and_approvals_are_derived_from_the_registry():
    plan = check(email_plan())
    assert [s.position for s in plan.steps] == [0, 1, 2]
    assert [s.requires_approval for s in plan.steps] == [False, True, False]  # only send_email
    assert plan.steps[1].side_effect == "external_write"
    assert plan.steps[2].side_effect is None
    assert plan.approvals_required == 1 and plan.model == "m"


def test_model_cannot_claim_a_step_needs_no_approval():
    # The draft has no approval field at all, and the stored flag comes from the registry.
    assert "requires_approval" not in step().model_dump()
    plan = check(draft(step("Make task", tool="create_task")))
    assert plan.steps[0].requires_approval is True


@pytest.mark.parametrize(
    ("plan", "expected"),
    [
        (draft(), "no steps"),
        (draft(*[step(f"S{i}", agent="reviewer") for i in range(MAX_STEPS + 1)]), "maximum is 12"),
        (draft(step(tool="run_shell")), "no tool named 'run_shell'"),
        (draft(step(tool="list_tasks", deps=[0])), "earlier steps"),
        (draft(step(agent="reviewer"), step(deps=[1], agent="reviewer")), "earlier steps"),
        (draft(step(agent="reviewer"), step(agent="reviewer", deps=[0, 0])), "more than once"),
        (draft(step(agent="reviewer"), step(agent="reviewer", deps=[-1])), "earlier steps"),
        (draft(step(agent="execution")), "must name a tool"),
        (draft(step(agent="reviewer", tool="list_tasks")), "reviewer steps"),
        (draft(step(agent="execution", tool="search_information")), "research agent"),
        (draft(step(agent="research", tool="create_task")), "execution agent"),
        (draft(step(name="  ", tool="list_tasks")), "required"),
        (draft(step(tool="list_tasks", instructions="")), "required"),
        (draft(step(tool="list_tasks", instructions="x" * 700)), "longer than"),
    ],
)
def test_rule_violations_are_reported(plan, expected):
    assert expected in problems(plan)


def test_dependency_cycles_are_impossible_because_deps_must_point_backwards():
    msg = problems(
        draft(step("A", agent="reviewer", deps=[1]), step("B", agent="reviewer", deps=[0]))
    )
    assert "earlier steps" in msg


def test_tool_outside_the_workflows_toolset_is_rejected():
    allowed = WORKFLOW_TOOLSETS[WorkflowType.EMAIL_DRAFT]
    msg = problems(draft(step(tool="create_task")), allowed=allowed, wtype=WorkflowType.EMAIL_DRAFT)
    assert "not available for this kind of workflow" in msg


def test_unavailable_tool_is_rejected_when_excluded_from_allowed():
    # e.g. search provider not configured: the planner passes a reduced allowed set.
    msg = problems(
        draft(step("Look it up", agent="research", tool="search_information")),
        allowed=GENERAL - {"search_information"},
    )
    assert "not available" in msg


def test_send_email_must_follow_a_draft_it_depends_on():
    lone = draft(step("Send", tool="send_email"))
    assert "must depend on a generate_email_draft" in problems(lone)

    unrelated = draft(
        step("Draft", tool="generate_email_draft"),
        step("Other", tool="list_tasks"),
        step("Send", tool="send_email", deps=[1]),
    )
    assert "must depend on a generate_email_draft" in problems(unrelated)


def test_send_email_may_depend_on_a_draft_transitively():
    plan = draft(
        step("Draft", tool="generate_email_draft"),
        step("Check", agent="reviewer", deps=[0]),
        step("Send", tool="send_email", deps=[1]),
    )
    assert check(plan).approvals_required == 1


def test_all_problems_are_collected_at_once():
    msg = problems(draft(step(tool="nope"), step(agent="execution")))
    assert "no tool named" in msg and "must name a tool" in msg
