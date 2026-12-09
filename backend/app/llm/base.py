"""A small, provider-neutral interface for "ask the model for structured output".

Agents depend on this interface, not on a vendor SDK, so tests use a fake and the provider
can change without touching agent code. Nothing here executes anything the model says.
"""

from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """The model call failed. ``retryable`` is True for outages, rate limits and bad output,
    False for bad credentials or rejected requests."""

    def __init__(self, message: str, *, code: str = "llm_error", retryable: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.retryable = retryable


class LLMRefused(LLMError):
    """The provider declined the request (a safety classifier). Not retried as-is."""

    def __init__(self, message: str, category: str | None = None) -> None:
        super().__init__(message, code="llm_refused", retryable=False)
        self.category = category


class LLMUsage(BaseModel):
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    request_id: str | None = None


class LLMResult[T: BaseModel](BaseModel):
    parsed: T
    usage: LLMUsage


class LLMClient(Protocol):
    name: str
    model: str

    def parse(
        self, *, system: str, user: str, output_model: type[T], max_tokens: int
    ) -> LLMResult[T]:
        """Return the model's answer validated as ``output_model``, or raise LLMError."""
        ...
