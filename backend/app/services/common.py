"""Helpers shared by the owner-scoped services."""

from app.core.errors import AppError


def not_found(resource: str) -> AppError:
    # The same 404 whether the row is missing or belongs to someone else, so IDs cannot be
    # probed to learn what other users have.
    return AppError(f"{resource} not found.", status_code=404, code="not_found")


def like_pattern(text: str) -> str:
    """Escape LIKE wildcards in user input and wrap it for a substring match."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
