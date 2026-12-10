from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status

from app.api.deps import CurrentUser, DbSession, get_tool_providers
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import (
    client_key,
    forgot_limiter,
    link_limiter,
    login_limiter,
    mailbox_limiter,
    register_limiter,
)
from app.models import User
from app.schemas.auth import (
    EmailTokenRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserRead,
)
from app.services import account_email
from app.services import auth as auth_service
from app.tools.base import Providers

router = APIRouter(prefix="/auth", tags=["auth"])

ToolProviders = Annotated[Providers, Depends(get_tool_providers)]

_ERRORS = {
    409: {"description": "Email already registered"},
    422: {"description": "Validation error"},
    429: {"description": "Too many attempts"},
}


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an account and sign in",
    responses=_ERRORS,
)
def register(
    data: RegisterRequest,
    request: Request,
    db: DbSession,
    background: BackgroundTasks,
    providers: ToolProviders,
) -> TokenResponse:
    register_limiter.hit(client_key(request))
    session = auth_service.register(db, data, request)
    if get_settings().require_email_verification and providers.email is not None:
        user = db.get(User, session.user.id)
        account_email.send_verification(db, user, providers.email, background)
    return session


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Exchange email and password for an access token",
    responses={401: {"description": "Incorrect email or password"}, 429: _ERRORS[429]},
)
def login(data: LoginRequest, request: Request, db: DbSession) -> TokenResponse:
    # Keyed by IP and email: slows guessing one account without locking out a shared office IP.
    login_limiter.hit(client_key(request, data.email))
    return auth_service.login(db, data, request)


@router.get("/me", response_model=UserRead, summary="The signed-in user")
def me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)


def _mail(providers: Providers):
    if providers.email is None:
        raise AppError(
            "Email is not set up on this server, so no link can be sent.",
            status_code=503,
            code="email_not_configured",
        )
    return providers.email


_LINK_ERRORS = {400: {"description": "Invalid or expired link"}, 429: _ERRORS[429]}


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Email a password reset link",
    responses={429: _ERRORS[429], 503: {"description": "Email is not configured"}},
)
def forgot_password(
    data: ForgotPasswordRequest,
    request: Request,
    db: DbSession,
    background: BackgroundTasks,
    providers: ToolProviders,
) -> MessageResponse:
    forgot_limiter.hit(client_key(request))
    provider = _mail(providers)
    mailbox_limiter.hit(data.email)
    account_email.request_password_reset(db, data.email, provider, background, request)
    # The same answer whether or not the account exists.
    return MessageResponse(message="If that address has an account, a reset link is on its way.")


@router.post(
    "/reset-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Choose a new password using a reset link",
    responses=_LINK_ERRORS,
)
def reset_password(data: ResetPasswordRequest, request: Request, db: DbSession) -> Response:
    link_limiter.hit(client_key(request))
    account_email.reset_password(db, data.token, data.password, request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/verify-email",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Confirm an email address using a verification link",
    responses=_LINK_ERRORS,
)
def verify_email(data: EmailTokenRequest, request: Request, db: DbSession) -> Response:
    link_limiter.hit(client_key(request))
    account_email.verify_email(db, data.token, request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Email a new verification link to the signed-in user",
    responses={429: _ERRORS[429], 503: {"description": "Email is not configured"}},
)
def resend_verification(
    user: CurrentUser, db: DbSession, background: BackgroundTasks, providers: ToolProviders
) -> MessageResponse:
    if user.email_verified:
        return MessageResponse(message="Your email is already verified.")
    provider = _mail(providers)
    mailbox_limiter.hit(user.email)
    account_email.send_verification(db, user, provider, background)
    return MessageResponse(message="A new verification link is on its way.")
