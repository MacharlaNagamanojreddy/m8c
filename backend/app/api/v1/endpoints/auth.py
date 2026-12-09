from fastapi import APIRouter, Request, status

from app.api.deps import CurrentUser, DbSession
from app.core.rate_limit import client_key, login_limiter, register_limiter
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserRead
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])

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
def register(data: RegisterRequest, request: Request, db: DbSession) -> TokenResponse:
    register_limiter.hit(client_key(request))
    return auth_service.register(db, data, request)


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
