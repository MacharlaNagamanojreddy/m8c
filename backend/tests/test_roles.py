"""Roles: viewers are read-only, admins can manage accounts, nobody can promote themselves."""

import uuid

import pytest
from sqlalchemy import select

from app.cli import set_role
from app.core.config import get_settings
from app.models import AuditLog, Task, ToolExecutionStatus, User, UserRole, Workflow
from app.tools.context import build_context
from app.tools.executor import execute_tool
from app.tools.policy import permissions_for
from app.tools.registry import get_registry
from tests.factories import auth_headers, make_user


@pytest.fixture
def viewer(db):
    return make_user(db, "viewer@example.com", role=UserRole.VIEWER)


@pytest.fixture
def admin(db):
    return make_user(db, "admin@example.com", role=UserRole.ADMIN)


@pytest.fixture
def member(db):
    return make_user(db, "member@example.com")


def test_viewer_can_be_stored_and_read_back(db, viewer):
    # Proves the migration's CHECK constraint really allows the new value.
    db.expire_all()
    assert db.get(User, viewer.id).role == UserRole.VIEWER
    assert permissions_for(viewer) == frozenset({"tasks:read"})


def test_viewer_can_read_their_own_data(db, db_client, viewer):
    db.add_all(
        [
            Task(owner_id=viewer.id, title="Mine"),
            Workflow(owner_id=viewer.id, title="W", request="r"),
        ]
    )
    db.flush()
    headers = auth_headers(viewer)
    assert db_client.get("/api/v1/tasks", headers=headers).json()["total"] == 1
    assert db_client.get("/api/v1/workflows", headers=headers).json()["total"] == 1
    assert db_client.get("/api/v1/approvals", headers=headers).status_code == 200
    assert db_client.get("/api/v1/auth/me", headers=headers).json()["role"] == "viewer"


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("post", "/api/v1/tasks", {"title": "x"}),
        ("patch", "/api/v1/tasks/{id}", {"title": "y"}),
        ("delete", "/api/v1/tasks/{id}", None),
        ("post", "/api/v1/workflows", {"title": "x", "request": "do a thing"}),
        ("post", "/api/v1/workflows/{id}/plan", None),
        ("post", "/api/v1/workflows/{id}/execute", None),
        ("post", "/api/v1/workflows/{id}/cancel", None),
        ("post", "/api/v1/workflows/{id}/recover", None),
        ("post", "/api/v1/approvals/{id}/decision", {"decision": "approve"}),
        ("post", "/api/v1/approvals/{id}/resume", None),
    ],
)
def test_viewer_cannot_change_anything(db_client, viewer, method, path, body):
    target = path.replace("{id}", str(uuid.uuid4()))
    response = getattr(db_client, method)(
        target, headers=auth_headers(viewer), **({"json": body} if body else {})
    )
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "read_only_account"


def test_user_and_admin_can_still_write(db_client, member, admin):
    for who in (member, admin):
        r = db_client.post("/api/v1/tasks", json={"title": "ok"}, headers=auth_headers(who))
        assert r.status_code == 201


def test_admin_routes_reject_non_admins(db_client, member, viewer):
    for who in (member, viewer):
        for path in ("/api/v1/admin/users", "/api/v1/admin/audit-log"):
            r = db_client.get(path, headers=auth_headers(who))
            assert r.status_code == 403
            assert r.json()["error"]["code"] == "admin_required"
    assert db_client.get("/api/v1/admin/users").status_code == 401


def test_admin_lists_and_searches_users(db_client, admin, member, viewer):
    headers = auth_headers(admin)
    body = db_client.get("/api/v1/admin/users", headers=headers).json()
    assert body["total"] >= 3
    found = db_client.get("/api/v1/admin/users", params={"q": "VIEWER@"}, headers=headers).json()
    assert [u["email"] for u in found["items"]] == ["viewer@example.com"]


def test_admin_changes_role_and_it_is_audited(db, db_client, admin, member):
    r = db_client.patch(
        f"/api/v1/admin/users/{member.id}", json={"role": "viewer"}, headers=auth_headers(admin)
    )
    assert r.status_code == 200 and r.json()["role"] == "viewer"
    # The new role takes effect on the very next request.
    assert (
        db_client.post(
            "/api/v1/tasks", json={"title": "x"}, headers=auth_headers(member)
        ).status_code
        == 403
    )
    entry = db.scalar(select(AuditLog).where(AuditLog.action == "admin.user_updated"))
    assert entry.user_id == admin.id and entry.entity_id == member.id
    assert entry.details["changes"]["role"] == {"from": "user", "to": "viewer"}


def test_admin_deactivates_account_and_its_token_stops_working(db_client, admin, member):
    r = db_client.patch(
        f"/api/v1/admin/users/{member.id}", json={"is_active": False}, headers=auth_headers(admin)
    )
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert db_client.get("/api/v1/auth/me", headers=auth_headers(member)).status_code == 401


def test_admin_cannot_change_own_role_or_active_state(db_client, admin):
    for body in ({"role": "viewer"}, {"is_active": False}):
        r = db_client.patch(
            f"/api/v1/admin/users/{admin.id}", json=body, headers=auth_headers(admin)
        )
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "cannot_modify_self"


def test_admin_update_validates_input(db_client, admin, member):
    headers = auth_headers(admin)
    url = f"/api/v1/admin/users/{member.id}"
    assert db_client.patch(url, json={"role": "root"}, headers=headers).status_code == 422
    assert db_client.patch(url, json={"email": "x@y.com"}, headers=headers).status_code == 422
    assert (
        db_client.patch(
            f"/api/v1/admin/users/{uuid.uuid4()}", json={"role": "user"}, headers=headers
        ).status_code
        == 404
    )


def test_a_user_cannot_promote_themselves(db_client, member):
    headers = auth_headers(member)
    assert (
        db_client.patch(
            f"/api/v1/admin/users/{member.id}", json={"role": "admin"}, headers=headers
        ).status_code
        == 403
    )
    # Registration never accepts a role either.
    r = db_client.post(
        "/api/v1/auth/register",
        json={
            "email": "new@example.com",
            "password": "Correct-horse-42",
            "full_name": "New",
            "role": "admin",
        },
    )
    assert r.status_code in (201, 422)
    if r.status_code == 201:
        assert r.json()["user"]["role"] == "user"


def test_admin_reads_audit_log_with_actor_email(db_client, admin, member):
    headers = auth_headers(admin)
    db_client.patch(f"/api/v1/admin/users/{member.id}", json={"role": "viewer"}, headers=headers)
    body = db_client.get(
        "/api/v1/admin/audit-log", params={"action": "admin.user_updated"}, headers=headers
    ).json()
    assert body["total"] == 1
    assert body["items"][0]["user_email"] == "admin@example.com"


def test_cli_set_role(db, monkeypatch, member):
    import app.cli as cli

    class _Ctx:
        def __enter__(self):
            return db

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(cli, "get_sessionmaker", lambda: lambda: _Ctx())
    assert set_role("MEMBER@example.com", UserRole.ADMIN) == "member@example.com: user -> admin"
    db.expire_all()
    assert db.get(User, member.id).role == UserRole.ADMIN
    with pytest.raises(SystemExit):
        set_role("nobody@example.com", UserRole.ADMIN)


def test_admin_switches_a_tool_off_and_on_for_everyone(db, db_client, admin, member):
    headers = auth_headers(admin)

    def seen_by_member():
        tools = db_client.get("/api/v1/tools", headers=auth_headers(member)).json()
        return next(t for t in tools if t["name"] == "create_task")

    assert seen_by_member()["available"] is True
    r = db_client.patch("/api/v1/admin/tools/create_task", json={"enabled": False}, headers=headers)
    assert r.status_code == 200 and r.json()["enabled"] is False
    assert seen_by_member() == seen_by_member() | {
        "available": False,
        "unavailable_reason": "Disabled by the administrator.",
    }
    # The executor itself refuses the call, so an already planned or approved step cannot run it.
    result = execute_tool(get_registry(), build_context(db, member), "create_task", {"title": "x"})
    assert result.status == ToolExecutionStatus.BLOCKED

    r = db_client.patch("/api/v1/admin/tools/create_task", json={"enabled": True}, headers=headers)
    assert r.json()["enabled"] is True and seen_by_member()["available"] is True
    actions = db.scalars(select(AuditLog.action).where(AuditLog.entity_type == "tool")).all()
    assert sorted(actions) == ["admin.tool_disabled", "admin.tool_enabled"]


def test_tool_switches_are_admin_only_and_guarded(db_client, admin, member, viewer):
    for who in (member, viewer):
        assert db_client.get("/api/v1/admin/tools", headers=auth_headers(who)).status_code == 403
        r = db_client.patch(
            "/api/v1/admin/tools/create_task", json={"enabled": False}, headers=auth_headers(who)
        )
        assert r.status_code == 403
    headers = auth_headers(admin)
    r = db_client.patch(
        "/api/v1/admin/tools/request_human_approval", json={"enabled": False}, headers=headers
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "tool_locked"
    r = db_client.patch("/api/v1/admin/tools/nope", json={"enabled": False}, headers=headers)
    assert r.status_code == 404


def test_server_disabled_tools_cannot_be_switched_on_in_the_app(db_client, admin, monkeypatch):
    monkeypatch.setenv("DISABLED_TOOLS", "send_email")
    get_settings.cache_clear()
    try:
        headers = auth_headers(admin)
        tools = db_client.get("/api/v1/admin/tools", headers=headers).json()
        send = next(t for t in tools if t["name"] == "send_email")
        assert send["enabled"] is False and "server" in send["locked_reason"]
        r = db_client.patch(
            "/api/v1/admin/tools/send_email", json={"enabled": True}, headers=headers
        )
        assert r.status_code == 409
    finally:
        monkeypatch.delenv("DISABLED_TOOLS")
        get_settings.cache_clear()


def test_role_counts_and_role_filter(db_client, admin, member, viewer):
    headers = auth_headers(admin)
    counts = {
        r["role"]: r["count"] for r in db_client.get("/api/v1/admin/roles", headers=headers).json()
    }
    assert counts["admin"] >= 1 and counts["viewer"] >= 1 and counts["user"] >= 1
    found = db_client.get("/api/v1/admin/users", params={"role": "viewer"}, headers=headers).json()
    assert {u["role"] for u in found["items"]} == {"viewer"}


def test_admin_sees_one_users_data_and_the_view_is_audited(db, db_client, admin, member, viewer):
    db.add_all(
        [
            Task(owner_id=member.id, title="Member's task"),
            Workflow(owner_id=member.id, title="Member's flow", request="Draft a note"),
            Task(owner_id=viewer.id, title="Someone else's"),
        ]
    )
    db.flush()
    r = db_client.get(f"/api/v1/admin/users/{member.id}", headers=auth_headers(admin))
    assert r.status_code == 200
    body = r.json()
    assert (body["task_count"], body["workflow_count"], body["pending_approvals"]) == (1, 1, 0)
    assert [t["title"] for t in body["tasks"]] == ["Member's task"]
    assert body["workflows"][0]["request"] == "Draft a note"
    assert "hashed_password" not in r.text
    seen = db.scalar(select(AuditLog).where(AuditLog.action == "admin.user_viewed"))
    assert seen.user_id == admin.id and seen.entity_id == member.id


def test_only_admins_see_other_users_data(db_client, admin, member, viewer):
    for who in (member, viewer):
        for path in (f"/api/v1/admin/users/{admin.id}", "/api/v1/admin/roles"):
            assert db_client.get(path, headers=auth_headers(who)).status_code == 403
    missing = db_client.get(f"/api/v1/admin/users/{uuid.uuid4()}", headers=auth_headers(admin))
    assert missing.status_code == 404
