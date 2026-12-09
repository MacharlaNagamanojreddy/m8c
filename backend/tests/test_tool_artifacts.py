"""Pure validation behaviour of the artifact tools and the registry itself."""

import pytest
from pydantic import ValidationError

from app.tools.base import ToolInput, ToolOutput, ToolSpec
from app.tools.builtin.artifacts import (
    CreateMeetingAgendaInput,
    GenerateEmailDraftInput,
    GenerateReportInput,
)
from app.tools.registry import ToolRegistry, build_default_registry

EXPECTED_TOOLS = {
    "create_task",
    "list_tasks",
    "update_task",
    "search_information",
    "generate_email_draft",
    "create_meeting_agenda",
    "generate_report",
    "request_human_approval",
    "send_email",
}


def test_registry_contains_the_required_tools_each_described_and_schema_backed():
    registry = build_default_registry()
    assert set(registry.names()) == EXPECTED_TOOLS
    for spec in registry.all():
        assert len(spec.description) > 20, spec.name
        assert spec.json_schema()["type"] == "object", spec.name
        assert spec.json_schema().get("additionalProperties") is False, spec.name  # extra="forbid"


def test_sensitive_tools_are_flagged_for_approval():
    registry = build_default_registry()
    gated = {s.name for s in registry.all() if s.requires_approval}
    assert gated == {"create_task", "update_task", "send_email"}
    assert all(s.approval_reason for s in registry.all() if s.requires_approval)


def test_duplicate_registration_is_refused():
    registry = ToolRegistry()
    spec = build_default_registry().get("list_tasks")
    registry.register(spec)
    with pytest.raises(ValueError, match="already registered"):
        registry.register(spec)


def test_external_write_tool_cannot_skip_approval():
    class In(ToolInput):
        pass

    with pytest.raises(ValueError, match="must require approval"):
        ToolSpec(
            name="wire_money",
            description="Moves money without asking.",
            input_model=In,
            output_model=ToolOutput,
            handler=lambda ctx, args: ToolOutput(),
            permission="x",
            side_effect="external_write",
        )


def test_unknown_argument_is_rejected_not_ignored():
    with pytest.raises(ValidationError, match="Extra inputs"):
        GenerateEmailDraftInput(subject="Hi", body="Body", approved=True)


@pytest.mark.parametrize("subject", ["Hello\nBcc: attacker@evil.test", "Hi\r\nX: y"])
def test_email_subject_cannot_inject_headers(subject):
    with pytest.raises(ValidationError, match="single line"):
        GenerateEmailDraftInput(subject=subject, body="Body")


def test_meeting_agenda_must_fit_the_meeting():
    base = {
        "title": "Quarterly review",
        "objective": "Agree Q1 priorities",
        "duration_minutes": 30,
        "items": [{"topic": "Results", "minutes": 20}, {"topic": "Plan", "minutes": 20}],
    }
    with pytest.raises(ValidationError, match="total 40 minutes"):
        CreateMeetingAgendaInput(**base)
    ok = CreateMeetingAgendaInput(**{**base, "duration_minutes": 45})
    assert sum(i.minutes for i in ok.items) == 40


def test_verified_finding_needs_a_source():
    with pytest.raises(ValidationError, match="at least one source"):
        GenerateReportInput(
            title="Market",
            summary="s",
            findings=[{"claim": "Market grew 12%", "status": "verified"}],
        )
    GenerateReportInput(
        title="Market",
        summary="s",
        findings=[{"claim": "Market may grow", "status": "assumption"}],
    )


def test_registry_rejects_reregistering_by_name_only():
    registry = ToolRegistry()
    assert "list_tasks" not in registry
    assert registry.get("list_tasks") is None
