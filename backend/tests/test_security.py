import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import get_settings
from app.core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hash_round_trip_and_is_salted():
    first, second = hash_password("s3cret-pass"), hash_password("s3cret-pass")
    assert first != second
    assert "s3cret-pass" not in first
    assert verify_password("s3cret-pass", first)
    assert not verify_password("wrong-pass1", first)


def test_verify_handles_missing_hash_and_overlong_input():
    assert not verify_password("anything1", None)
    assert not verify_password("x" * 100, hash_password("short1abc"))


def test_access_token_round_trip():
    user_id = uuid.uuid4()
    token, lifetime = create_access_token(user_id)
    assert decode_access_token(token) == user_id
    assert lifetime == get_settings().access_token_expire_minutes * 60


def _signed(claims: dict, secret: str | None = None, alg: str = "HS256") -> str:
    key = secret or get_settings().jwt_secret_key.get_secret_value()
    return jwt.encode(claims, key, algorithm=alg)


def _claims(**overrides):
    now = datetime.now(UTC)
    base = {
        "sub": str(uuid.uuid4()),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    return {**base, **overrides}


@pytest.mark.parametrize(
    "token",
    [
        pytest.param(
            lambda: _signed(_claims(exp=datetime.now(UTC) - timedelta(minutes=5))), id="expired"
        ),
        pytest.param(
            lambda: _signed(_claims(), secret="another-secret-that-is-long-enough-x"),
            id="wrong-key",
        ),
        pytest.param(lambda: _signed(_claims(type="refresh")), id="wrong-type"),
        pytest.param(lambda: _signed(_claims(sub="not-a-uuid")), id="bad-subject"),
        pytest.param(
            lambda: _signed({k: v for k, v in _claims().items() if k != "exp"}), id="no-exp"
        ),
        pytest.param(lambda: jwt.encode(_claims(), key=None, algorithm="none"), id="alg-none"),
        pytest.param(lambda: "not.a.jwt", id="garbage"),
    ],
)
def test_invalid_tokens_are_rejected(token):
    with pytest.raises(TokenError):
        decode_access_token(token())
