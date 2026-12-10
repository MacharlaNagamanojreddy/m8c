"""Password reset and email verification: single-use links that reveal nothing about accounts."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.api.deps import get_tool_providers
from app.core.config import get_settings
from app.models import AuditLog, EmailToken, User
from app.tools.base import Providers
from app.tools.errors import ProviderError
from app.tools.providers import SentEmail
from tests.factories import DEFAULT_PASSWORD, auth_headers, make_user

NEW_PASSWORD = "Another-horse-77"


class Outbox:
    name = "outbox"

    def __init__(self):
        self.sent = []
        self.fail = False

    def send(self, email):
        if self.fail:
            raise ProviderError("down")
        self.sent.append(email)
        return SentEmail(provider=self.name, message_id="m", accepted_recipients=email.to)

    def token(self):
        return re.search(r"#token=([\w-]+)", self.sent[-1].body).group(1)


@pytest.fixture
def outbox(app):
    box = Outbox()
    app.dependency_overrides[get_tool_providers] = lambda: Providers(email=box)
    return box


@pytest.fixture
def verification_required(monkeypatch):
    monkeypatch.setenv("REQUIRE_EMAIL_VERIFICATION", "true")
    monkeypatch.setenv("EMAIL_PROVIDER", "smtp")
    monkeypatch.setenv("SMTP_HOST", "smtp.invalid")
    monkeypatch.setenv("EMAIL_FROM", "app@example.com")
    get_settings.cache_clear()
    yield
    monkeypatch.undo()
    get_settings.cache_clear()


def forgot(client, email):
    return client.post("/api/v1/auth/forgot-password", json={"email": email})


def reset(client, token, password=NEW_PASSWORD):
    return client.post("/api/v1/auth/reset-password", json={"token": token, "password": password})


def login(client, email, password):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_reset_changes_the_password_and_signs_out_old_sessions(db, db_client, outbox):
    user = make_user(db, "reset@example.com")
    old = auth_headers(user)
    assert forgot(db_client, "Reset@Example.com").status_code == 202
    assert outbox.sent[0].to == ["reset@example.com"]
    assert "http://testapp/reset-password#token=" in outbox.sent[0].body
    # Only the hash is stored.
    assert db.scalar(select(EmailToken.token_hash)) != outbox.token()

    assert reset(db_client, outbox.token()).status_code == 204
    assert db_client.get("/api/v1/auth/me", headers=old).status_code == 401
    assert login(db_client, "reset@example.com", DEFAULT_PASSWORD).status_code == 401
    fresh = login(db_client, "reset@example.com", NEW_PASSWORD)
    assert fresh.status_code == 200
    headers = {"Authorization": f"Bearer {fresh.json()['access_token']}"}
    assert db_client.get("/api/v1/auth/me", headers=headers).status_code == 200
    actions = set(db.scalars(select(AuditLog.action)))
    assert {"auth.password_reset_requested", "auth.password_reset"} <= actions


def test_unknown_and_inactive_addresses_look_the_same_and_get_no_mail(db, db_client, outbox):
    make_user(db, "off@example.com", is_active=False)
    make_user(db, "on@example.com")
    answers = [forgot(db_client, e).json() for e in ("nobody@example.com", "off@example.com")]
    assert outbox.sent == []
    assert answers[0] == answers[1] == forgot(db_client, "on@example.com").json()


def test_a_link_works_once_and_a_newer_link_replaces_it(db, db_client, outbox):
    make_user(db, "once@example.com")
    forgot(db_client, "once@example.com")
    first = outbox.token()
    forgot(db_client, "once@example.com")
    second = outbox.token()
    assert reset(db_client, first).status_code == 400
    assert reset(db_client, second).status_code == 204
    again = reset(db_client, second, "Third-horse-99")
    assert again.status_code == 400 and again.json()["error"]["code"] == "invalid_link"


def test_expired_link_and_weak_password_are_refused(db, db_client, outbox):
    make_user(db, "late@example.com")
    forgot(db_client, "late@example.com")
    assert reset(db_client, outbox.token(), "short").status_code == 422
    db.scalar(select(EmailToken)).expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.flush()
    assert reset(db_client, outbox.token()).status_code == 400


def test_forgot_password_is_limited_per_address(db, db_client, outbox):
    make_user(db, "bomb@example.com")
    codes = [forgot(db_client, "bomb@example.com").status_code for _ in range(5)]
    assert codes[:3] == [202, 202, 202] and codes[3] == 429
    assert len(outbox.sent) == 3


def test_forgot_password_says_so_when_email_is_not_set_up(db_client):
    r = forgot(db_client, "anyone@example.com")
    assert r.status_code == 503 and r.json()["error"]["code"] == "email_not_configured"


def test_mail_failure_does_not_change_the_answer(db, db_client, outbox):
    make_user(db, "down@example.com")
    outbox.fail = True
    assert forgot(db_client, "down@example.com").status_code == 202


def register(client, email):
    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": DEFAULT_PASSWORD, "full_name": "New Person"},
    )


def test_registration_sends_nothing_when_verification_is_off(db_client, outbox):
    r = register(db_client, "quiet@example.com")
    assert r.status_code == 201 and r.json()["user"]["needs_verification"] is False
    assert outbox.sent == []


def test_unverified_account_is_read_only_until_the_link_is_used(
    db, db_client, outbox, verification_required
):
    r = register(db_client, "new@example.com")
    assert r.status_code == 201 and r.json()["user"]["needs_verification"] is True
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert db_client.get("/api/v1/tasks", headers=headers).status_code == 200
    blocked = db_client.post("/api/v1/tasks", json={"title": "x"}, headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "email_not_verified"

    assert db_client.post("/api/v1/auth/resend-verification", headers=headers).status_code == 202
    assert len(outbox.sent) == 2
    token = outbox.token()
    assert db_client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 204
    assert db_client.post("/api/v1/tasks", json={"title": "x"}, headers=headers).status_code == 201
    assert db.scalar(select(User).where(User.email == "new@example.com")).email_verified
    assert db_client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 400


def test_a_verification_link_cannot_reset_a_password(db_client, outbox, verification_required):
    register(db_client, "mix@example.com")
    assert reset(db_client, outbox.token()).status_code == 400


def test_requiring_verification_without_email_is_a_config_error(monkeypatch):
    monkeypatch.setenv("REQUIRE_EMAIL_VERIFICATION", "true")
    get_settings.cache_clear()
    try:
        with pytest.raises(ValueError, match="needs EMAIL_PROVIDER=smtp"):
            get_settings()
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
