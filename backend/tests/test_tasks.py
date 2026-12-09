from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import AuditLog
from tests.factories import auth_headers, make_user

URL = "/api/v1/tasks"


@pytest.fixture
def user(db):
    return make_user(db)


@pytest.fixture
def api(db_client, user):
    """Client that sends the user's bearer token on every request."""
    db_client.headers.update(auth_headers(user))
    return db_client


def _create(api, **body):
    response = api.post(URL, json={"title": "Write Q3 report", **body})
    assert response.status_code == 201, response.text
    return response.json()


def _iso(days: int) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).isoformat()


def test_create_task_with_defaults(api):
    task = _create(api, title="  Write   Q3 report ")
    assert task["title"] == "Write Q3 report"
    assert task["priority"] == "medium"
    assert task["status"] == "todo"
    assert task["completed_at"] is None


def test_create_task_validation(api):
    bad = [
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 201},
        {"title": "ok", "priority": "critical"},
        {"title": "ok", "due_at": "2026-12-31T10:00:00"},  # no timezone
    ]
    for body in bad:
        response = api.post(URL, json=body)
        assert response.status_code == 422, body
        assert response.json()["error"]["code"] == "validation_error"


def test_get_task(api):
    created = _create(api)
    response = api.get(f"{URL}/{created['id']}")
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_get_unknown_and_malformed_ids(api):
    assert api.get(f"{URL}/00000000-0000-4000-8000-000000000000").status_code == 404
    assert api.get(f"{URL}/not-a-uuid").status_code == 422


def test_list_filters_search_and_pagination(api):
    _create(api, title="Email vendor", priority="high", due_at=_iso(3))
    _create(api, title="Book venue", priority="urgent", due_at=_iso(1), status="in_progress")
    _create(api, title="Draft agenda", priority="low", description="For the vendor sync")
    _create(api, title="100% done item", status="done")

    everything = api.get(URL).json()
    assert everything["total"] == 4

    by_status = api.get(URL, params=[("status", "todo"), ("status", "in_progress")]).json()
    assert {t["title"] for t in by_status["items"]} == {
        "Email vendor",
        "Book venue",
        "Draft agenda",
    }

    search = api.get(URL, params={"q": "vendor"}).json()
    assert {t["title"] for t in search["items"]} == {"Email vendor", "Draft agenda"}

    # LIKE wildcards in the search text are matched literally.
    assert api.get(URL, params={"q": "%"}).json()["total"] == 1

    by_priority = api.get(URL, params={"sort": "priority"}).json()["items"]
    assert [t["title"] for t in by_priority[:2]] == ["Book venue", "Email vendor"]

    due_soon = api.get(URL, params={"sort": "due_at"}).json()["items"]
    assert [t["title"] for t in due_soon[:2]] == ["Book venue", "Email vendor"]

    page = api.get(URL, params={"limit": 2, "offset": 2}).json()
    assert page["total"] == 4 and len(page["items"]) == 2 and page["offset"] == 2

    assert api.get(URL, params={"limit": 0}).status_code == 422
    assert api.get(URL, params={"limit": 101}).status_code == 422
    assert api.get(URL, params={"sort": "drop table"}).status_code == 422


def test_update_is_partial_and_tracks_completion(api, db):
    task = _create(api, description="first draft", due_at=_iso(2))

    done = api.patch(f"{URL}/{task['id']}", json={"status": "done"}).json()
    assert done["status"] == "done" and done["completed_at"] is not None
    assert done["description"] == "first draft"  # untouched

    reopened = api.patch(f"{URL}/{task['id']}", json={"status": "todo", "due_at": None}).json()
    assert reopened["completed_at"] is None
    assert reopened["due_at"] is None

    logs = db.scalars(select(AuditLog).where(AuditLog.action == "task.updated")).all()
    assert len(logs) == 2
    assert logs[0].details["changes"]["status"] == {"from": "todo", "to": "done"}


def test_update_validation(api):
    task = _create(api)
    for body in ({}, {"title": None}, {"status": None}, {"priority": "nope"}):
        response = api.patch(f"{URL}/{task['id']}", json=body)
        assert response.status_code == 422, body


def test_noop_update_writes_no_audit(api, db):
    task = _create(api, priority="high")
    api.patch(f"{URL}/{task['id']}", json={"priority": "high"})
    assert db.scalar(select(AuditLog).where(AuditLog.action == "task.updated")) is None


def test_delete_task(api, db):
    task = _create(api)
    assert api.delete(f"{URL}/{task['id']}").status_code == 204
    assert api.get(f"{URL}/{task['id']}").status_code == 404
    assert api.delete(f"{URL}/{task['id']}").status_code == 404
    actions = list(db.scalars(select(AuditLog.action).where(AuditLog.entity_type == "task")))
    assert sorted(actions) == ["task.created", "task.deleted"]


def test_tasks_require_authentication(db_client):
    assert db_client.get(URL).status_code == 401
    assert db_client.post(URL, json={"title": "x"}).status_code == 401
