"""Password hashing (bcrypt) and access tokens (JWT, HS256)."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt

from app.core.config import get_settings

# bcrypt only reads the first 72 bytes; longer passwords are refused at the schema layer
# rather than silently truncated.
BCRYPT_MAX_BYTES = 72
_BCRYPT_ROUNDS = 12

# Verified against when the email is unknown, so a login for a missing account costs the
# same time as a wrong password and does not reveal which emails are registered.
_DUMMY_HASH = bcrypt.hashpw(b"timing-equaliser", bcrypt.gensalt(_BCRYPT_ROUNDS))


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(_BCRYPT_ROUNDS)).decode()


def verify_password(password: str, hashed: str | None) -> bool:
    candidate = password.encode("utf-8")
    if len(candidate) > BCRYPT_MAX_BYTES:
        return False
    if hashed is None:
        bcrypt.checkpw(candidate, _DUMMY_HASH)
        return False
    try:
        return bcrypt.checkpw(candidate, hashed.encode())
    except ValueError:
        return False


class TokenError(Exception):
    """The token is missing, malformed, expired, or not an access token."""


def create_access_token(subject: uuid.UUID, extra: dict[str, Any] | None = None) -> tuple[str, int]:
    """Return (token, lifetime_seconds)."""
    settings = get_settings()
    lifetime = timedelta(minutes=settings.access_token_expire_minutes)
    now = datetime.now(UTC)
    claims: dict[str, Any] = {
        **(extra or {}),
        "sub": str(subject),
        "type": "access",
        "iat": now,
        "nbf": now,
        "exp": now + lifetime,
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(
        claims, settings.jwt_secret_key.get_secret_value(), algorithm=settings.jwt_algorithm
    )
    return token, int(lifetime.total_seconds())


def decode_access_token(token: str) -> uuid.UUID:
    return decode_access_claims(token)[0]


def decode_access_claims(token: str) -> tuple[uuid.UUID, int]:
    """Return (user id, token version). A password reset raises the user's version."""
    settings = get_settings()
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],  # pinned: never trust the token's own "alg"
            options={"require": ["sub", "exp", "iat", "type"]},
            leeway=10,
        )
    except jwt.PyJWTError as exc:
        raise TokenError(str(exc)) from exc
    if claims.get("type") != "access":
        raise TokenError("Not an access token")
    try:
        return uuid.UUID(claims["sub"]), int(claims.get("ver", 0))
    except (ValueError, TypeError) as exc:
        raise TokenError("Invalid subject") from exc
