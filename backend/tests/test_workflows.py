import pytest
from sqlalchemy import select

from app.models import AgentRole, AuditLog, WorkflowStep
from tests.factories import auth_headers, make_user

URL = "/api/v1/workflows"


@pytest.fixture
def user(db):
    return make_user(db)


@pytest.fixture
def api(db_client, user):
    db_client.headers.update(auth_headers(user))
    return db_client


def _create(api, **body):
    payload = {"request": "Draft a follow-up email to Acme about the delayed shipment", **body}
    response = api.post(URL, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_workflow_starts_as_draft_and_records_event(api, db):
    wf = _create(api, workflow_type="email_draft")
    assert wf["status"] == "draft"
    assert wf["workflow_type"] == "email_draft"
    assert wf["title"] == "Draft a follow-up email to Acme about the delayed shipment"
    assert wf["steps"] == [] and wf["plan"] is None and wf["result"] is None
    assert wf["started_at"] is None  # nothing has run, and nothing claims it did

    events = api.get(f"{URL}/{wf['id']}/events").json()
    assert [e["event_type"] for e in events] == ["workflow.created"]
    assert db.scalar(select(AuditLog).where(AuditLog.action == "workflow.created"))


def test_long_request_gets_a_short_derived_title(api):
    wf = _create(api, request="Research " + "very " * 40 + "carefully")
    assert len(wf["title"]) <= 80 and wf["title"].endswith("…")


def test_explicit_title_is_kept(api):
    assert _create(api, title="  Acme follow-up ")["title"] == "Acme follow-up"


def test_create_validation(api):
    for body in (
        {"request": "  "},
        {"request": "x" * 4001},
        {"request": "ok", "workflow_type": "x"},
    ):
        response = api.post(URL, json=body)
        assert response.status_code == 422, body


def test_list_filters_and_search(api):
    _create(api, request="Prepare agenda for the board meeting", workflow_type="meeting_prep")
    _create(api, request="Research competitors in the EU market", workflow_type="research")
    cancelled = _create(api, request="Research suppliers")
    api.post(f"{URL}/{cancelled['id']}/cancel")

    assert api.get(URL).json()["total"] == 3
    research = api.get(URL, params={"workflow_type": "research"}).json()
    assert [w["title"] for w in research["items"]] == ["Research competitors in the EU market"]
    drafts = api.get(URL, params={"status": "draft"}).json()
    assert drafts["total"] == 2
    assert api.get(URL, params={"q": "board"}).json()["total"] == 1
    assert "request" not in api.get(URL).json()["items"][0]  # summaries stay small


def test_detail_includes_steps_in_order(api, db):
    wf = _create(api)
    for position, name in [(1, "Review draft"), (0, "Write draft")]:
        db.add(
            WorkflowStep(
                workflow_id=wf["id"], position=position, name=name, agent=AgentRole.EXECUTION
            )
        )
    db.flush()
    detail = api.get(f"{URL}/{wf['id']}").json()
    assert [s["name"] for s in detail["steps"]] == ["Write draft", "Review draft"]


def test_events_after_id_returns_only_newer(api):
    wf = _create(api)
    api.post(f"{URL}/{wf['id']}/cancel")
    events = api.get(f"{URL}/{wf['id']}/events").json()
    assert [e["event_type"] for e in events] == ["workflow.created", "workflow.cancelled"]
    newer = api.get(f"{URL}/{wf['id']}/events", params={"after_id": events[0]["id"]}).json()
    assert [e["event_type"] for e in newer] == ["workflow.cancelled"]


def test_cancel_once_then_conflict(api, db):
    wf = _create(api)
    cancelled = api.post(f"{URL}/{wf['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["completed_at"] is not None

    again = api.post(f"{URL}/{wf['id']}/cancel")
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "invalid_state"
    assert db.scalar(select(AuditLog).where(AuditLog.action == "workflow.cancelled"))


def test_workflows_require_authentication(db_client):
    assert db_client.get(URL).status_code == 401
    assert db_client.post(URL, json={"request": "do something"}).status_code == 401
