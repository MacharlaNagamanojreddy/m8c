"""Database-backed execution and approval API integration tests."""

import json

import pytest
from sqlalchemy import select

from app.agents.analysis import ReviewResult
from app.api.deps import get_tool_providers
from app.llm.factory import get_llm
from app.models import (
    AgentRole,
    ApprovalRequest,
    AuditLog,
    StepStatus,
    Workflow,
    WorkflowEvent,
    WorkflowStatus,
    WorkflowStep,
    WorkflowType,
)
from app.services import execution as execution_service
from app.tools.base import Providers
from app.tools.builtin.artifacts import GenerateEmailDraftInput
from app.tools.builtin.external import SendEmailInput
from app.tools.errors import ProviderError
from tests.factories import auth_headers, make_user
from tests.llm_support import FakeLLM, email_plan
from tests.tools_support import EMAIL_ARGS, FakeEmail


def test_api_flow_from_create_and_plan_through_approval_and_audit(app, db_client, db):
    """Exercise the authenticated M1-M7 product path without external services."""
    user = make_user(db)
    email = FakeEmail()
    llm = FakeLLM(
        email_plan(),
        GenerateEmailDraftInput(
            to=EMAIL_ARGS["to"], subject=EMAIL_ARGS["subject"], body=EMAIL_ARGS["body"]
        ),
        SendEmailInput(to=EMAIL_ARGS["to"], subject=EMAIL_ARGS["subject"], body=EMAIL_ARGS["body"]),
        ReviewResult(verdict="pass", summary="Looks right."),
    )
    app.dependency_overrides[get_tool_providers] = lambda: Providers(email=email)
    app.dependency_overrides[get_llm] = lambda: llm
    db_client.headers.update(auth_headers(user))

    created = db_client.post(
        "/api/v1/workflows",
        json={"request": "Send Client@Example.com an update", "workflow_type": "email_draft"},
    )
    assert created.status_code == 201, created.text
    workflow_id = created.json()["id"]

    planned = db_client.post(f"/api/v1/workflows/{workflow_id}/plan")
    assert planned.status_code == 200, planned.text
    assert planned.json()["steps"][1]["requires_approval"] is True

    started = db_client.post(f"/api/v1/workflows/{workflow_id}/execute")
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "awaiting_approval"
    assert email.sent == []

    approval = db.scalar(select(ApprovalRequest).where(ApprovalRequest.workflow_id == workflow_id))
    assert approval is not None
    assert db_client.get("/api/v1/approvals").json()[0]["id"] == str(approval.id)
    decided = db_client.post(
        f"/api/v1/approvals/{approval.id}/decision", json={"decision": "approve"}
    )
    assert decided.status_code == 200, decided.text

    resumed = db_client.post(f"/api/v1/approvals/{approval.id}/resume")
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["status"] == "completed"
    assert len(email.sent) == 1
    assert len(llm.calls) == 4  # planning, draft args, send args, review
    send_context = json.loads(llm.calls[2].user)
    assert send_context["completed_steps"][0]["output"]["status"] == "draft"
    for action in (
        "workflow.created",
        "workflow.planned",
        "workflow.started",
        "approval.requested",
        "approval.approved",
    ):
        assert db.scalar(select(AuditLog).where(AuditLog.action == action))


def test_execution_runs_steps_checkpoints_and_pauses_for_approval(app, db_client, db):
    user = make_user(db)
    email = FakeEmail()
    app.dependency_overrides[get_tool_providers] = lambda: Providers(email=email)
    db_client.headers.update(auth_headers(user))
    workflow = Workflow(
        owner_id=user.id,
        title="Send client update",
        request="Draft then send an update",
        status=WorkflowStatus.DRAFT,
        plan={"objective": "send update"},
    )
    db.add(workflow)
    db.flush()
    db.add_all(
        [
            WorkflowStep(
                workflow_id=workflow.id,
                position=0,
                name="Draft email",
                agent=AgentRole.EXECUTION,
                tool_name="generate_email_draft",
                input={"arguments": EMAIL_ARGS, "requires_approval": False},
            ),
            WorkflowStep(
                workflow_id=workflow.id,
                position=1,
                name="Send email",
                agent=AgentRole.EXECUTION,
                tool_name="send_email",
                depends_on=[0],
                input={"arguments": EMAIL_ARGS, "requires_approval": True},
            ),
            WorkflowStep(
                workflow_id=workflow.id,
                position=2,
                name="Review result",
                agent=AgentRole.REVIEWER,
                depends_on=[1],
                input={"instructions": "Check the result."},
            ),
        ]
    )
    db.commit()

    response = db_client.post(f"/api/v1/workflows/{workflow.id}/execute")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "awaiting_approval"
    assert [s["status"] for s in response.json()["steps"]] == [
        "completed",
        "awaiting_approval",
        "pending",
    ]
    assert email.sent == []
    approval = db.scalar(select(ApprovalRequest).where(ApprovalRequest.workflow_id == workflow.id))
    assert approval and approval.status.value == "pending"

    listed = db_client.get("/api/v1/approvals")
    assert listed.status_code == 200 and listed.json()[0]["id"] == str(approval.id)
    decided = db_client.post(
        f"/api/v1/approvals/{approval.id}/decision", json={"decision": "approve"}
    )
    assert decided.status_code == 200, decided.text
    resumed = db_client.post(f"/api/v1/approvals/{approval.id}/resume")
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["status"] == "completed", resumed.json()
    assert [s["status"] for s in resumed.json()["steps"]] == ["completed"] * 3
    assert len(email.sent) == 1
    assert db.scalar(select(AuditLog).where(AuditLog.action == "approval.approved"))
    assert db.scalar(select(WorkflowEvent).where(WorkflowEvent.event_type == "workflow.completed"))


def test_rejected_approval_fails_workflow_without_side_effect(app, db_client, db):
    user = make_user(db)
    email = FakeEmail()
    app.dependency_overrides[get_tool_providers] = lambda: Providers(email=email)
    db_client.headers.update(auth_headers(user))
    workflow = Workflow(
        owner_id=user.id,
        title="Send client update",
        request="Send update",
        plan={"objective": "send"},
    )
    db.add(workflow)
    db.flush()
    step = WorkflowStep(
        workflow_id=workflow.id,
        position=0,
        name="Send email",
        agent=AgentRole.EXECUTION,
        tool_name="send_email",
        input={"arguments": EMAIL_ARGS, "requires_approval": True},
        status=StepStatus.PENDING,
    )
    db.add(step)
    db.commit()

    started = db_client.post(f"/api/v1/workflows/{workflow.id}/execute")
    assert started.status_code == 200 and started.json()["status"] == "awaiting_approval"
    approval = db.scalar(select(ApprovalRequest).where(ApprovalRequest.workflow_id == workflow.id))
    rejected = db_client.post(
        f"/api/v1/approvals/{approval.id}/decision", json={"decision": "reject"}
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"
    assert db.get(Workflow, workflow.id).status == WorkflowStatus.FAILED
    assert email.sent == []
    assert db.scalar(select(AuditLog).where(AuditLog.action == "approval.rejected"))


def test_recovery_resumes_after_interrupted_checkpoint(app, db_client, db, monkeypatch):
    user = make_user(db)
    db_client.headers.update(auth_headers(user))
    workflow = Workflow(
        owner_id=user.id,
        title="Recover a workflow",
        request="Complete two safe steps",
        status=WorkflowStatus.DRAFT,
        plan={"objective": "complete both steps"},
    )
    db.add(workflow)
    db.flush()
    db.add_all(
        [
            WorkflowStep(
                workflow_id=workflow.id,
                position=position,
                name=f"Step {position + 1}",
                agent=AgentRole.EXECUTION,
                input={"instructions": f"Complete step {position + 1}."},
            )
            for position in range(2)
        ]
    )
    db.commit()

    real_run_graph = execution_service.run_graph

    def crash_after_persisting_first_step(step_runner, **kwargs):
        interrupted = False

        def run_one_then_crash(workflow_id, owner_id):
            nonlocal interrupted
            result = step_runner(workflow_id, owner_id)
            if not interrupted:
                interrupted = True
                raise RuntimeError("simulated process interruption")
            return result

        return real_run_graph(run_one_then_crash, **kwargs)

    monkeypatch.setattr(execution_service, "run_graph", crash_after_persisting_first_step)
    with pytest.raises(RuntimeError, match="simulated process interruption"):
        execution_service.start_workflow(db, user, workflow.id, Providers())

    db.expire_all()
    interrupted = db.get(Workflow, workflow.id)
    assert interrupted.status == WorkflowStatus.RUNNING
    assert interrupted.thread_id == str(workflow.id)
    assert [step.status for step in interrupted.steps] == [StepStatus.COMPLETED, StepStatus.PENDING]

    monkeypatch.setattr(execution_service, "run_graph", real_run_graph)
    recovered = db_client.post(f"/api/v1/workflows/{workflow.id}/recover")
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["status"] == "completed"
    assert [step["status"] for step in recovered.json()["steps"]] == [
        "completed",
        "completed",
    ]


class _RetryingSearch:
    name = "retrying-search"

    def __init__(self, failures: int):
        self.failures = failures
        self.calls = 0

    def search(self, query: str, max_results: int):
        self.calls += 1
        if self.calls <= self.failures:
            raise ProviderError("search temporarily unavailable", retryable=True)
        return []


def _search_workflow(db, user):
    workflow = Workflow(
        owner_id=user.id,
        title="Research request",
        request="Search for current information",
        workflow_type=WorkflowType.RESEARCH,
        status=WorkflowStatus.DRAFT,
        plan={"objective": "search"},
    )
    db.add(workflow)
    db.flush()
    db.add(
        WorkflowStep(
            workflow_id=workflow.id,
            position=0,
            name="Search sources",
            agent=AgentRole.RESEARCH,
            tool_name="search_information",
            input={"arguments": {"query": "recovery testing"}},
        )
    )
    db.commit()
    return workflow


def test_retryable_step_failure_retries_and_completes(app, db_client, db):
    user = make_user(db)
    search = _RetryingSearch(failures=1)
    app.dependency_overrides[get_tool_providers] = lambda: Providers(search=search)
    db_client.headers.update(auth_headers(user))
    workflow = _search_workflow(db, user)

    response = db_client.post(f"/api/v1/workflows/{workflow.id}/execute")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "completed"
    assert response.json()["steps"][0]["attempts"] == 2
    assert search.calls == 2
    events = db.scalars(
        select(WorkflowEvent.event_type).where(WorkflowEvent.workflow_id == workflow.id)
    )
    assert list(events).count("step.retrying") == 1


def test_retryable_step_failure_stops_at_max_attempts(app, db_client, db):
    user = make_user(db)
    search = _RetryingSearch(failures=10)
    app.dependency_overrides[get_tool_providers] = lambda: Providers(search=search)
    db_client.headers.update(auth_headers(user))
    workflow = _search_workflow(db, user)

    response = db_client.post(f"/api/v1/workflows/{workflow.id}/execute")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "failed"
    assert response.json()["steps"][0]["attempts"] == 3
    assert search.calls == 3
    events = list(
        db.scalars(select(WorkflowEvent.event_type).where(WorkflowEvent.workflow_id == workflow.id))
    )
    assert events.count("step.retrying") == 2
    assert events.count("step.failed") == 1


def _run_to_end(app, db_client, db, llm, workflow_type, request, providers=None):
    user = make_user(db)
    app.dependency_overrides[get_tool_providers] = lambda: providers or Providers()
    app.dependency_overrides[get_llm] = lambda: llm
    db_client.headers.update(auth_headers(user))
    wid = db_client.post(
        "/api/v1/workflows", json={"request": request, "workflow_type": workflow_type}
    ).json()["id"]
    assert db_client.post(f"/api/v1/workflows/{wid}/plan").status_code == 200
    return db_client.post(f"/api/v1/workflows/{wid}/execute")


def test_reviewer_step_runs_a_real_structured_review(app, db_client, db):
    from tests.llm_support import draft, step

    plan = draft(
        step("Draft the email", tool="generate_email_draft"),
        step("Review draft", agent="reviewer", deps=[0]),
    )
    llm = FakeLLM(
        plan,
        GenerateEmailDraftInput(subject="Hi", body="Hello there"),
        ReviewResult(verdict="needs_changes", summary="No recipient.", issues=["Missing to"]),
    )
    resp = _run_to_end(app, db_client, db, llm, "email_draft", "Email the client")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "completed"
    review = body["steps"][1]["output"]
    assert review["agent"] == "reviewer"
    assert review["analysis"]["verdict"] == "needs_changes"
    assert "untrusted" in llm.calls[2].system


def test_reviewer_without_llm_is_honest_about_not_running(app, db_client, db):
    from tests.llm_support import draft, step

    user = make_user(db)
    llm = FakeLLM(draft(step("Review", agent="reviewer")))
    app.dependency_overrides[get_llm] = lambda: llm
    app.dependency_overrides[get_tool_providers] = lambda: Providers()
    db_client.headers.update(auth_headers(user))
    wid = db_client.post(
        "/api/v1/workflows", json={"request": "Check it", "workflow_type": "general"}
    ).json()["id"]
    db_client.post(f"/api/v1/workflows/{wid}/plan")
    app.dependency_overrides[get_llm] = lambda: None
    body = db_client.post(f"/api/v1/workflows/{wid}/execute").json()
    assert body["steps"][0]["output"]["performed"] is False


def test_templates_endpoint_lists_the_four_use_cases(db_client, db):
    db_client.headers.update(auth_headers(make_user(db)))
    keys = {t["key"] for t in db_client.get("/api/v1/workflow-templates").json()}
    assert keys == {"research", "email", "meeting", "tasks"}


def test_long_step_instructions_are_trimmed_to_the_tool_limit():
    from app.models import WorkflowStep
    from app.services.execution import _instruction_arguments

    step = WorkflowStep(name="s", input={"instructions": "find free models " * 40})
    args = _instruction_arguments(step, "search_information")
    assert args is not None
    assert 0 < len(args["query"]) <= 300
    assert args["query"].startswith("find free models")
