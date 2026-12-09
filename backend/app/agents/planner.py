"""The Planner agent: one responsibility, turning a request into a validated plan.

It asks the model for a plan, validates the proposal in code, and on failure gives the model
the exact reasons and one more chance. It performs no actions and touches no database.
"""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from app.agents.plan import ExecutionPlan, PlanDraft, PlanValidationError, validate_draft
from app.agents.prompts import build_system_prompt, build_user_prompt
from app.llm.base import LLMClient, LLMError, LLMUsage
from app.models import WorkflowType
from app.tools.registry import ToolRegistry

MAX_ATTEMPTS = 2
# Output problems the model can plausibly fix on a second try.
_RETRYABLE_OUTPUT_CODES = {"llm_invalid_output", "llm_truncated"}


@dataclass
class PlanOutcome:
    plan: ExecutionPlan
    attempts: int
    usage: list[LLMUsage] = field(default_factory=list)

    @property
    def input_tokens(self) -> int:
        return sum(u.input_tokens for u in self.usage)

    @property
    def output_tokens(self) -> int:
        return sum(u.output_tokens for u in self.usage)


class PlanRejected(Exception):
    """Every attempt produced a plan the checks refused (or malformed output)."""

    def __init__(self, problems: list[str], attempts: int) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems
        self.attempts = attempts


class PlannerAgent:
    def __init__(
        self,
        llm: LLMClient,
        registry: ToolRegistry,
        *,
        max_tokens: int = 16000,
        max_attempts: int = MAX_ATTEMPTS,
    ) -> None:
        self._llm = llm
        self._registry = registry
        self._max_tokens = max_tokens
        self._max_attempts = max_attempts

    def plan(
        self,
        *,
        request_text: str,
        workflow_type: WorkflowType,
        allowed_tools: frozenset[str],
        unavailable: dict[str, str] | None = None,
        today: date | None = None,
    ) -> PlanOutcome:
        """``allowed_tools`` must already exclude tools whose provider is not configured, with
        those listed in ``unavailable`` (name -> reason) so the model is told why."""
        unavailable = unavailable or {}
        available = [s for s in self._registry.all() if s.name in allowed_tools]
        system = build_system_prompt(workflow_type, available, unavailable)
        today = today or datetime.now(UTC).date()

        feedback: list[str] | None = None
        usage: list[LLMUsage] = []
        problems: list[str] = []
        for attempt in range(1, self._max_attempts + 1):
            try:
                result = self._llm.parse(
                    system=system,
                    user=build_user_prompt(request_text, today, feedback),
                    output_model=PlanDraft,
                    max_tokens=self._max_tokens,
                )
            except LLMError as exc:
                if exc.code in _RETRYABLE_OUTPUT_CODES and attempt < self._max_attempts:
                    feedback = [f"Your previous answer could not be used ({exc.message})."]
                    problems = feedback
                    continue
                if exc.code in _RETRYABLE_OUTPUT_CODES:
                    raise PlanRejected([exc.message], attempt) from exc
                raise
            usage.append(result.usage)

            try:
                plan = validate_draft(
                    result.parsed,
                    registry=self._registry,
                    allowed_tools=allowed_tools,
                    workflow_type=workflow_type,
                    model=result.usage.model,
                )
            except PlanValidationError as exc:
                feedback = exc.problems
                problems = exc.problems
                continue
            return PlanOutcome(plan=plan, attempts=attempt, usage=usage)

        raise PlanRejected(problems, self._max_attempts)
