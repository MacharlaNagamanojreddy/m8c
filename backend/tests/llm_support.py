"""A scripted stand-in for the language model, plus plan-building helpers."""

from types import SimpleNamespace

from app.agents.plan import PlanDraft, PlanStepDraft
from app.llm.base import LLMResult, LLMUsage


class FakeLLM:
    """Returns scripted answers in order. An Exception instance is raised; a callable is
    called (it may have side effects) and its return value used."""

    name = "fake"
    model = "fake-model-1"

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls: list[SimpleNamespace] = []

    def parse(self, *, system, user, output_model, max_tokens):
        self.calls.append(
            SimpleNamespace(
                system=system, user=user, output_model=output_model, max_tokens=max_tokens
            )
        )
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        if callable(item):
            item = item()
        return LLMResult(
            parsed=item,
            usage=LLMUsage(provider="fake", model=self.model, input_tokens=100, output_tokens=50),
        )


def step(name="Do it", agent="execution", tool=None, deps=(), instructions="Do the thing.", **kw):
    return PlanStepDraft(
        name=name,
        description=kw.get("description", "A step."),
        agent=agent,
        tool_name=tool,
        instructions=instructions,
        depends_on=list(deps),
        rationale=kw.get("rationale", "Needed."),
    )


def draft(*steps, objective="Reach the goal", assumptions=(), open_questions=()):
    return PlanDraft(
        objective=objective,
        assumptions=list(assumptions),
        open_questions=list(open_questions),
        steps=list(steps),
    )


def email_plan() -> PlanDraft:
    return draft(
        step("Draft the email", tool="generate_email_draft"),
        step("Send the email", tool="send_email", deps=[0]),
        step("Check it", agent="reviewer", deps=[1]),
    )
