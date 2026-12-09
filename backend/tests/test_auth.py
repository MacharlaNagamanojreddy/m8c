from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import select

from app.core.config import get_settings
from app.models import AuditLog, User
from tests.factories import DEFAULT_PASSWORD, auth_headers, make_user

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"


def _register(client, **overrides):
    body = {
        "email": "Grace@Example.com",
        "full_name": "  Grace   Hopper ",
        "password": "Cobol-1959",
    }
    return client.post(REGISTER, json={**body, **overrides})


def _actions(db, user_id=None):
    stmt = select(AuditLog.action).order_by(AuditLog.created_at)
    if user_id:
        stmt = stmt.where(AuditLog.user_id == user_id)
    return list(db.scalars(stmt))


# --- registration ---------------------------------------------------------------------


def test_register_creates_user_and_returns_token(db_client, db):
    response = _register(db_client)
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer" and body["access_token"]
    assert body["user"]["email"] == "grace@example.com"
    assert body["user"]["full_name"] == "Grace Hopper"
    assert body["user"]["role"] == "user"
    assert "password" not in response.text and "hashed" not in response.text

    user = db.scalar(select(User).where(User.email == "grace@example.com"))
    assert user is not None and user.hashed_password != "Cobol-1959"
    assert _actions(db, user.id) == ["auth.registered"]


def test_register_rejects_duplicate_email_case_insensitively(db_client):
    assert _register(db_client).status_code == 201
    duplicate = _register(db_client, email="GRACE@example.COM")
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "conflict"


def test_register_validates_input(db_client):
    cases = [
        {"password": "onlyletters"},
        {"password": "12345678"},
        {"password": "short1"},
        {"password": "é1" * 40},  # 120 bytes: over bcrypt's 72-byte limit
        {"email": "not-an-email"},
        {"full_name": "   "},
    ]
    for override in cases:
        response = _register(db_client, **override)
        assert response.status_code == 422, override
        assert response.json()["error"]["code"] == "validation_error"


# --- login ----------------------------------------------------------------------------


def test_login_succeeds_and_records_audit(db_client, db):
    user = make_user(db)
    response = db_client.post(
        LOGIN, json={"email": "ADA@example.com", "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 200
    assert response.json()["user"]["id"] == str(user.id)
    db.refresh(user)
    assert user.last_login_at is not None
    assert _actions(db, user.id) == ["auth.login"]


def test_login_failures_share_one_message_and_are_audited(db_client, db):
    make_user(db)
    wrong_password = db_client.post(
        LOGIN, json={"email": "ada@example.com", "password": "nope-123"}
    )
    unknown_email = db_client.post(LOGIN, json={"email": "who@example.com", "password": "nope-123"})

    for response in (wrong_password, unknown_email):
        assert response.status_code == 401
        assert response.json()["error"] == {
            "code": "invalid_credentials",
            "message": "Incorrect email or password.",
            "request_id": response.headers["X-Request-ID"],
        }
    failures = db.scalars(select(AuditLog).where(AuditLog.action == "auth.login_failed")).all()
    assert len(failures) == 2
    assert all("password" not in (f.details or {}) for f in failures)


def test_inactive_user_cannot_log_in(db_client, db):
    make_user(db, is_active=False)
    response = db_client.post(
        LOGIN, json={"email": "ada@example.com", "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 401


def test_login_is_rate_limited(db_client, db):
    make_user(db)
    body = {"email": "ada@example.com", "password": "wrong-pass1"}
    statuses = [db_client.post(LOGIN, json=body).status_code for _ in range(11)]
    assert statuses[:10] == [401] * 10
    assert statuses[10] == 429
    limited = db_client.post(LOGIN, json=body)
    assert limited.json()["error"]["code"] == "rate_limited"
    assert int(limited.headers["Retry-After"]) > 0


# --- /me and token handling -----------------------------------------------------------


def test_me_returns_current_user(db_client, db):
    user = make_user(db)
    response = db_client.get(ME, headers=auth_headers(user))
    assert response.status_code == 200
    assert response.json()["email"] == "ada@example.com"


def test_me_requires_authentication(db_client):
    response = db_client.get(ME)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json()["error"]["code"] == "unauthorized"


def test_me_rejects_bad_and_expired_tokens(db_client, db):
    user = make_user(db)
    expired = jwt.encode(
        {
            "sub": str(user.id),
            "type": "access",
            "iat": datetime.now(UTC) - timedelta(hours=2),
            "exp": datetime.now(UTC) - timedelta(hours=1),
        },
        get_settings().jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )
    for token in ("garbage", expired):
        response = db_client.get(ME, headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401


def test_token_stops_working_when_user_is_deactivated_or_deleted(db_client, db):
    user = make_user(db)
    headers = auth_headers(user)
    user.is_active = False
    db.flush()
    assert db_client.get(ME, headers=headers).status_code == 401

    db.delete(user)
    db.flush()
    assert db_client.get(ME, headers=headers).status_code == 401
