"""User isolation: one user can never see, change or delete another user's data.

Every probe of another user's resource gets the same 404 as a missing ID, so the API
does not even confirm that the resource exists.
"""

import pytest

from app.models import Task, Workflow
from tests.factories import auth_headers, make_user


@pytest.fixture
def owner(db):
    return make_user(db, "owner@example.com")


@pytest.fixture
def intruder(db):
    return make_user(db, "intruder@example.com")


@pytest.fixture
def owner_data(db, owner):
    task = Task(owner_id=owner.id, title="Owner's private task")
    workflow = Workflow(owner_id=owner.id, title="Owner's workflow", request="Owner's request")
    db.add_all([task, workflow])
    db.flush()
    return task, workflow


def test_lists_only_show_own_records(db_client, intruder, owner_data):
    headers = auth_headers(intruder)
    assert db_client.get("/api/v1/tasks", headers=headers).json()["total"] == 0
    assert db_client.get("/api/v1/workflows", headers=headers).json()["total"] == 0


def test_filter_by_another_users_workflow_returns_nothing(db_client, intruder, owner_data):
    _, workflow = owner_data
    response = db_client.get(
        "/api/v1/tasks", params={"workflow_id": str(workflow.id)}, headers=auth_headers(intruder)
    )
    assert response.json()["total"] == 0


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/api/v1/tasks/{task}", None),
        ("patch", "/api/v1/tasks/{task}", {"title": "hijacked"}),
        ("delete", "/api/v1/tasks/{task}", None),
        ("get", "/api/v1/workflows/{workflow}", None),
        ("get", "/api/v1/workflows/{workflow}/events", None),
        ("post", "/api/v1/workflows/{workflow}/cancel", None),
    ],
)
def test_cannot_touch_another_users_records(
    db_client, db, intruder, owner_data, method, path, body
):
    task, workflow = owner_data
    url = path.format(task=task.id, workflow=workflow.id)
    kwargs = {"headers": auth_headers(intruder)}
    if body is not None:
        kwargs["json"] = body

    response = getattr(db_client, method)(url, **kwargs)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    db.refresh(task)
    db.refresh(workflow)
    assert task.title == "Owner's private task"
    assert workflow.status.value == "draft"


def test_owner_still_has_access(db_client, owner, owner_data):
    task, workflow = owner_data
    headers = auth_headers(owner)
    assert db_client.get(f"/api/v1/tasks/{task.id}", headers=headers).status_code == 200
    assert db_client.get(f"/api/v1/workflows/{workflow.id}", headers=headers).status_code == 200
