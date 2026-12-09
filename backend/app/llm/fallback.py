"""Try several models in order when one is rate limited, slow or returns unusable output.

Free models are often rate limited or flaky, so a single pinned model fails more than it should.
This wrapper only moves on for errors that are about *that model* (rate limit, timeout, outage,
invalid or truncated output). Bad credentials and safety refusals stop immediately, because
another model would not change them. Every answer is still validated by the underlying client.
"""

import logging
import time
from collections.abc import Sequence

from app.llm.base import LLMClient, LLMError, LLMResult, T

logger = logging.getLogger(__name__)


class FallbackLLM:
    def __init__(self, clients: Sequence[LLMClient], *, total_budget_seconds: float = 90.0) -> None:
        if not clients:
            raise ValueError("FallbackLLM needs at least one client.")
        self._clients = list(clients)
        self._budget = total_budget_seconds
        self.name = self._clients[0].name
        self.model = self._clients[0].model

    @property
    def models(self) -> list[str]:
        return [client.model for client in self._clients]

    def parse(
        self, *, system: str, user: str, output_model: type[T], max_tokens: int
    ) -> LLMResult[T]:
        started = time.monotonic()
        last_error: LLMError | None = None
        for index, client in enumerate(self._clients):
            if index and time.monotonic() - started >= self._budget:
                logger.warning("LLM fallback budget used up after %d model(s)", index)
                break
            try:
                return client.parse(
                    system=system, user=user, output_model=output_model, max_tokens=max_tokens
                )
            except LLMError as exc:
                if not exc.retryable:  # auth failures and refusals: another model won't help
                    raise
                last_error = exc
                logger.warning("Model %s failed (%s); trying the next one", client.model, exc.code)
        assert last_error is not None
        raise LLMError(
            f"{last_error.message} Tried {len(self._clients)} model(s).",
            code=last_error.code,
            retryable=True,
        ) from last_error
