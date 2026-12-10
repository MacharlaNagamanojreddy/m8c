"""Registration and login. Both write an audit entry in the same transaction."""

from datetime import UTC, datetime

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserRead
from app.services import audit

INVALID_CREDENTIALS = "Incorrect email or password."


def _token_for(user: User) -> TokenResponse:
    token, expires_in = create_access_token(user.id, {"ver": user.token_version})
    return TokenResponse(
        access_token=token, expires_in=expires_in, user=UserRead.model_validate(user)
    )


def register(db: Session, data: RegisterRequest, request: Request | None = None) -> TokenResponse:
    if db.scalar(select(User.id).where(User.email == data.email)):
        raise AppError(
            "An account with this email already exists.", status_code=409, code="conflict"
        )

    user = User(
        email=data.email,
        full_name=data.full_name,
        hashed_password=hash_password(data.password),
        last_login_at=datetime.now(UTC),
    )
    db.add(user)
    try:
        db.flush()  # assigns the id; the unique index catches a concurrent duplicate
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            "An account with this email already exists.", status_code=409, code="conflict"
        ) from exc

    audit.record(
        db,
        "auth.registered",
        user_id=user.id,
        entity_type="user",
        entity_id=user.id,
        request=request,
    )
    db.commit()
    db.refresh(user)
    return _token_for(user)


def login(db: Session, data: LoginRequest, request: Request | None = None) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == data.email))
    valid = verify_password(data.password, user.hashed_password if user else None)

    if not valid or user is None or not user.is_active:
        audit.record(
            db,
            "auth.login_failed",
            user_id=user.id if user else None,
            entity_type="user" if user else None,
            entity_id=user.id if user else None,
            # Never store the password; record why, so repeated failures can be reviewed.
            details={
                "email": data.email,
                "reason": "inactive"
                if (valid and user and not user.is_active)
                else "bad_credentials",
            },
            request=request,
        )
        db.commit()
        # One message for every failure: no hint whether the account exists.
        raise AppError(INVALID_CREDENTIALS, status_code=401, code="invalid_credentials")

    user.last_login_at = datetime.now(UTC)
    audit.record(
        db, "auth.login", user_id=user.id, entity_type="user", entity_id=user.id, request=request
    )
    db.commit()
    db.refresh(user)
    return _token_for(user)
