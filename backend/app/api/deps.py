"""Shared FastAPI dependencies: database session and the authenticated user."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import TokenError, decode_access_token
from app.db.session import get_db
from app.models import User, UserRole

# auto_error=False so a missing header gets our error envelope, not FastAPI's default.
_bearer = HTTPBearer(auto_error=False, description="JWT from /api/v1/auth/login")

DbSession = Annotated[Session, Depends(get_db)]


def _unauthorized(message: str) -> AppError:
    return AppError(
        message, status_code=401, code="unauthorized", headers={"WWW-Authenticate": "Bearer"}
    )


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Not authenticated.")
    try:
        user_id = decode_access_token(credentials.credentials)
    except TokenError as exc:
        raise _unauthorized("Invalid or expired token.") from exc

    user = db.get(User, user_id)
    # A deleted or deactivated account loses access immediately, even with an unexpired token.
    if user is None or not user.is_active:
        raise _unauthorized("Invalid or expired token.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_writer_user(user: CurrentUser) -> User:
    """Anyone who may change data or run workflows. Viewers are read-only."""
    if user.role == UserRole.VIEWER:
        raise AppError("This account is read-only.", status_code=403, code="read_only_account")
    return user


def get_admin_user(user: CurrentUser) -> User:
    if user.role != UserRole.ADMIN:
        raise AppError("Administrator access required.", status_code=403, code="admin_required")
    return user


WriterUser = Annotated[User, Depends(get_writer_user)]
AdminUser = Annotated[User, Depends(get_admin_user)]


def get_tool_providers():
    """Configured integrations (search, email). Overridden in tests."""
    from app.tools.context import default_providers

    return default_providers()
