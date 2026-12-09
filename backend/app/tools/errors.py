"""Tool error types shared by providers and tools (kept separate to avoid import cycles)."""

from typing import Any


class ProviderError(Exception):
    """An external service failed or refused. ``retryable`` is True for timeouts, rate limits
    and server errors, False for bad credentials or rejected requests."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.retryable = retryable

    def details(self) -> dict[str, Any]:
        return {"retryable": self.retryable}
