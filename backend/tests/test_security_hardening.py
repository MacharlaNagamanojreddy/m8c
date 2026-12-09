"""M10 security checks: headers, rate limits, double execution, cross-user approvals."""

from sqlalchemy import select

from app.api.deps import get_tool_providers
from app.core.rate_limit import execute_limiter
from app.llm.factory import get_llm
from app.models import AgentRole, ApprovalRequest, Workflow, WorkflowStatus, WorkflowStep
from app.tools.base import Providers
from tests.factories import auth_headers, make_user
from tests.tools_support import EMAIL_ARGS, FakeEmail


def _parked_workflow(db, user):
    wf = Workflow(
        owner_id=user.id,
        title="t",
        request="Send it",
        status=WorkflowStatus.DRAFT,
        plan={"objective": "x"},
    )
    db.add(wf)
    db.flush()
    db.add(
        WorkflowStep(
            workflow_id=wf.id,
            position=0,
            name="Send email",
            agent=AgentRole.EXECUTION,
            tool_name="send_email",
            input={"arguments": EMAIL_ARGS, "requires_approval": True},
        )
    )
    db.commit()
    return wf


def test_security_headers_are_present(db_client):
    r = db_client.get("/api/v1/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"


def test_executing_twice_is_refused_and_sends_nothing(app, db_client, db):
    user = make_user(db)
    email = FakeEmail()
    app.dependency_overrides[get_tool_providers] = lambda: Providers(email=email)
    app.dependency_overrides[get_llm] = lambda: None
    db_client.headers.update(auth_headers(user))
    wf = _parked_workflow(db, user)
    assert db_client.post(f"/api/v1/workflows/{wf.id}/execute").status_code == 200
    again = db_client.post(f"/api/v1/workflows/{wf.id}/execute")
    assert again.status_code == 409
    assert email.sent == []
    assert len(list(db.scalars(select(ApprovalRequest)))) == 1


def test_another_user_cannot_decide_or_resume_an_approval(app, db_client, db):
    owner = make_user(db, "owner@example.com")
    intruder = make_user(db, "intruder@example.com")
    app.dependency_overrides[get_tool_providers] = lambda: Providers(email=FakeEmail())
    app.dependency_overrides[get_llm] = lambda: None
    db_client.headers.update(auth_headers(owner))
    wf = _parked_workflow(db, owner)
    db_client.post(f"/api/v1/workflows/{wf.id}/execute")
    approval = db.scalar(select(ApprovalRequest))
    db_client.headers.update(auth_headers(intruder))
    assert db_client.get("/api/v1/approvals").json() == []
    for path in ("decision", "resume"):
        r = db_client.post(f"/api/v1/approvals/{approval.id}/{path}", json={"decision": "approve"})
        assert r.status_code == 404
    db.refresh(approval)
    assert approval.status.value == "pending"


def test_execute_is_rate_limited(app, db_client, db):
    user = make_user(db)
    db_client.headers.update(auth_headers(user))
    for _ in range(execute_limiter.limit):
        execute_limiter.hit(str(user.id))
    wf = _parked_workflow(db, user)
    r = db_client.post(f"/api/v1/workflows/{wf.id}/execute")
    assert r.status_code == 429
    assert "Retry-After" in r.headers


def test_unauthenticated_requests_are_rejected(db_client):
    for method, path in (("get", "/api/v1/approvals"), ("get", "/api/v1/workflow-templates")):
        assert getattr(db_client, method)(path).status_code == 401


def test_approved_send_without_provider_fails_the_workflow_and_sends_nothing(app, db_client, db):
    user = make_user(db)
    app.dependency_overrides[get_tool_providers] = lambda: Providers()  # no email provider
    app.dependency_overrides[get_llm] = lambda: None
    db_client.headers.update(auth_headers(user))
    wf = _parked_workflow(db, user)
    db_client.post(f"/api/v1/workflows/{wf.id}/execute")
    approval = db.scalar(select(ApprovalRequest))
    db_client.post(f"/api/v1/approvals/{approval.id}/decision", json={"decision": "approve"})
    r = db_client.post(f"/api/v1/approvals/{approval.id}/resume")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "failed"
    assert body["steps"][0]["status"] == "failed"
    assert "nothing was sent" in body["error"].lower()


def test_approving_a_manual_review_resumes_and_finishes_the_workflow(app, db_client, db):
    user = make_user(db)
    app.dependency_overrides[get_tool_providers] = lambda: Providers(email=FakeEmail())
    app.dependency_overrides[get_llm] = lambda: None
    db_client.headers.update(auth_headers(user))
    wf = Workflow(
        owner_id=user.id,
        title="t",
        request="Review then continue",
        status=WorkflowStatus.DRAFT,
        plan={"objective": "x"},
    )
    db.add(wf)
    db.flush()
    db.add(
        WorkflowStep(
            workflow_id=wf.id,
            position=0,
            name="Ask a person",
            agent=AgentRole.EXECUTION,
            tool_name="request_human_approval",
            input={
                "arguments": {
                    "title": "Check the plan",
                    "reason": "A person must confirm",
                    "proposed_action": "Continue with the next step",
                },
                "requires_approval": False,
            },
        )
    )
    db.add(
        WorkflowStep(
            workflow_id=wf.id,
            position=1,
            name="Wrap up",
            agent=AgentRole.EXECUTION,
            depends_on=[0],
        )
    )
    db.commit()

    paused = db_client.post(f"/api/v1/workflows/{wf.id}/execute")
    assert paused.status_code == 200
    assert paused.json()["status"] == "awaiting_approval"
    approval = db_client.get("/api/v1/approvals").json()[0]
    # Resuming before a decision is refused.
    assert db_client.post(f"/api/v1/approvals/{approval['id']}/resume").status_code == 409
    assert (
        db_client.post(
            f"/api/v1/approvals/{approval['id']}/decision", json={"decision": "approve"}
        ).status_code
        == 200
    )
    done = db_client.post(f"/api/v1/approvals/{approval['id']}/resume")
    assert done.status_code == 200, done.text
    body = done.json()
    assert body["status"] == "completed"
    outputs = {s["position"]: s for s in body["steps"]}
    assert outputs[0]["status"] == "completed"
    assert outputs[0]["output"]["decision"] == "approved"
    assert outputs[1]["status"] == "completed"


def test_rejecting_a_manual_review_stops_the_workflow(app, db_client, db):
    user = make_user(db)
    app.dependency_overrides[get_tool_providers] = lambda: Providers(email=FakeEmail())
    app.dependency_overrides[get_llm] = lambda: None
    db_client.headers.update(auth_headers(user))
    wf = Workflow(
        owner_id=user.id,
        title="t",
        request="Review then continue",
        status=WorkflowStatus.DRAFT,
        plan={"objective": "x"},
    )
    db.add(wf)
    db.flush()
    db.add(
        WorkflowStep(
            workflow_id=wf.id,
            position=0,
            name="Ask a person",
            agent=AgentRole.EXECUTION,
            tool_name="request_human_approval",
            input={
                "arguments": {
                    "title": "Check",
                    "reason": "A person must confirm",
                    "proposed_action": "Continue",
                }
            },
        )
    )
    db.add(
        WorkflowStep(
            workflow_id=wf.id,
            position=1,
            name="Wrap up",
            agent=AgentRole.EXECUTION,
            depends_on=[0],
        )
    )
    db.commit()
    assert db_client.post(f"/api/v1/workflows/{wf.id}/execute").json()["status"] == (
        "awaiting_approval"
    )
    approval = db_client.get("/api/v1/approvals").json()[0]
    rejected = db_client.post(
        f"/api/v1/approvals/{approval['id']}/decision", json={"decision": "reject"}
    )
    assert rejected.status_code == 200
    final = db_client.get(f"/api/v1/workflows/{wf.id}").json()
    assert final["status"] in ("failed", "cancelled")
    assert {s["position"]: s["status"] for s in final["steps"]}[1] != "completed"
