"""Password reset and email verification.

Links carry a random secret in the URL fragment (never sent to a server log); the database keeps
only its hash. Each link works once, expires, and is replaced by the next one of the same kind.
"""

import hashlib
import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import BackgroundTasks, Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import hash_password
from app.models import EmailToken, EmailTokenPurpose, User
from app.services import audit
from app.tools.errors import ProviderError
from app.tools.providers import EmailProvider, OutgoingEmail

logger = logging.getLogger(__name__)

INVALID_LINK = "This link is invalid or has expired. Request a new one."


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _issue(db: Session, user: User, purpose: EmailTokenPurpose, lifetime: timedelta) -> str:
    db.execute(
        delete(EmailToken).where(EmailToken.user_id == user.id, EmailToken.purpose == purpose)
    )
    raw = secrets.token_urlsafe(32)
    db.add(
        EmailToken(
            user_id=user.id,
            purpose=purpose,
            token_hash=_hash(raw),
            expires_at=datetime.now(UTC) + lifetime,
        )
    )
    return raw


def _consume(db: Session, raw: str, purpose: EmailTokenPurpose) -> User:
    # Row lock: two simultaneous clicks cannot both use the same link.
    token = db.scalar(
        select(EmailToken)
        .where(EmailToken.token_hash == _hash(raw), EmailToken.purpose == purpose)
        .with_for_update()
    )
    now = datetime.now(UTC)
    user = db.get(User, token.user_id) if token else None
    if (
        token is None
        or token.used_at is not None
        or token.expires_at <= now
        or user is None
        or not user.is_active
    ):
        raise AppError(INVALID_LINK, status_code=400, code="invalid_link")
    token.used_at = now
    return user


def _deliver(provider: EmailProvider, email: OutgoingEmail) -> None:
    try:
        provider.send(email)
    except ProviderError as exc:
        # The link is a secret, so only the reason is logged.
        logger.warning("account email could not be sent: %s", exc)


def _link(path: str, raw: str) -> str:
    return f"{get_settings().app_base_url.rstrip('/')}/{path}#token={raw}"


def send_verification(
    db: Session, user: User, provider: EmailProvider, background: BackgroundTasks
) -> None:
    hours = get_settings().email_verify_hours
    raw = _issue(db, user, EmailTokenPurpose.VERIFY, timedelta(hours=hours))
    db.commit()
    background.add_task(
        _deliver,
        provider,
        OutgoingEmail(
            to=[user.email],
            subject="Verify your email for M8C",
            body=(
                "Open this link to verify your email address:\n\n"
                f"{_link('verify-email', raw)}\n\n"
                f"It works once and expires in {hours} hours. "
                "If you did not create an M8C account, ignore this message."
            ),
        ),
    )


def request_password_reset(
    db: Session,
    email: str,
    provider: EmailProvider,
    background: BackgroundTasks,
    request: Request,
) -> None:
    """Does nothing for an unknown address; the caller answers the same either way."""
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active:
        return
    minutes = get_settings().password_reset_minutes
    raw = _issue(db, user, EmailTokenPurpose.RESET, timedelta(minutes=minutes))
    audit.record(
        db,
        "auth.password_reset_requested",
        user_id=user.id,
        entity_type="user",
        entity_id=user.id,
        request=request,
    )
    db.commit()
    background.add_task(
        _deliver,
        provider,
        OutgoingEmail(
            to=[user.email],
            subject="Reset your M8C password",
            body=(
                "Open this link to choose a new password:\n\n"
                f"{_link('reset-password', raw)}\n\n"
                f"It works once and expires in {minutes} minutes. "
                "If you did not ask for this, ignore this message; your password is unchanged."
            ),
        ),
    )


def reset_password(db: Session, raw: str, password: str, request: Request) -> None:
    user = _consume(db, raw, EmailTokenPurpose.RESET)
    user.hashed_password = hash_password(password)
    user.token_version += 1
    # Using a link sent to the address proves control of it.
    user.email_verified_at = user.email_verified_at or datetime.now(UTC)
    audit.record(
        db,
        "auth.password_reset",
        user_id=user.id,
        entity_type="user",
        entity_id=user.id,
        request=request,
    )
    db.commit()


def verify_email(db: Session, raw: str, request: Request) -> None:
    user = _consume(db, raw, EmailTokenPurpose.VERIFY)
    user.email_verified_at = user.email_verified_at or datetime.now(UTC)
    audit.record(
        db,
        "auth.email_verified",
        user_id=user.id,
        entity_type="user",
        entity_id=user.id,
        request=request,
    )
    db.commit()
