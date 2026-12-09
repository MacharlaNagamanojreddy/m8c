"""Small helpers to create rows and sign in during tests."""

from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models import User, UserRole

DEFAULT_PASSWORD = "Correct-horse-42"


def make_user(
    db: Session,
    email: str = "ada@example.com",
    *,
    password: str = DEFAULT_PASSWORD,
    is_active: bool = True,
    full_name: str = "Ada Lovelace",
    role: UserRole = UserRole.USER,
) -> User:
    user = User(
        email=email,
        full_name=full_name,
        hashed_password=hash_password(password),
        is_active=is_active,
        role=role,
    )
    db.add(user)
    db.flush()
    return user


def auth_headers(user: User) -> dict[str, str]:
    token, _ = create_access_token(user.id)
    return {"Authorization": f"Bearer {token}"}
