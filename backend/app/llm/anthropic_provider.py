"""Claude via the official Anthropic SDK, using structured outputs (``messages.parse``).

The SDK converts the Pydantic model to a JSON schema, constrains the response to it and
validates the result. Thinking and effort are left at the model's defaults.
"""

import logging

import anthropic
import pydantic

from app.llm.base import LLMError, LLMRefused, LLMResult, LLMUsage, T

logger = logging.getLogger(__name__)


class AnthropicLLM:
    name = "anthropic"

    def __init__(
        self,
        model: str,
        *,
        api_key: str | None = None,
        timeout: float = 120.0,
        client: anthropic.Anthropic | None = None,
    ) -> None:
        self.model = model
        self._timeout = timeout
        # With no key, the SDK resolves credentials itself (env var or `ant auth login`).
        # max_retries stays at the SDK default (2): it already retries 429s and 5xx.
        self._client = client or (
            anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
        )

    def parse(
        self, *, system: str, user: str, output_model: type[T], max_tokens: int
    ) -> LLMResult[T]:
        try:
            response = self._client.messages.parse(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_format=output_model,
                timeout=self._timeout,
            )
        except anthropic.APITimeoutError as exc:
            raise LLMError("The model timed out.", code="llm_timeout", retryable=True) from exc
        except anthropic.APIConnectionError as exc:
            raise LLMError(
                "Could not reach the model.", code="llm_unreachable", retryable=True
            ) from exc
        except anthropic.RateLimitError as exc:
            raise LLMError(
                "The model is rate limited.", code="llm_rate_limited", retryable=True
            ) from exc
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as exc:
            raise LLMError(
                "The model provider rejected the credentials.", code="llm_auth", retryable=False
            ) from exc
        except anthropic.BadRequestError as exc:
            logger.warning("LLM request rejected: %s", exc.message)
            raise LLMError("The model rejected the request.", code="llm_bad_request") from exc
        except anthropic.APIStatusError as exc:
            retryable = exc.status_code >= 500
            raise LLMError(
                f"The model provider returned an error ({exc.status_code}).",
                code="llm_provider_error",
                retryable=retryable,
            ) from exc
        except pydantic.ValidationError as exc:
            raise LLMError(
                "The model's answer did not match the required format.",
                code="llm_invalid_output",
                retryable=True,
            ) from exc

        if response.stop_reason == "refusal":
            details = getattr(response, "stop_details", None)
            raise LLMRefused(
                "The model declined this request.", category=getattr(details, "category", None)
            )
        if response.stop_reason == "max_tokens":
            raise LLMError("The model's answer was cut off.", code="llm_truncated", retryable=True)
        parsed = response.parsed_output
        if parsed is None:
            raise LLMError(
                "The model returned no structured answer.",
                code="llm_invalid_output",
                retryable=True,
            )

        usage = getattr(response, "usage", None)
        return LLMResult(
            parsed=parsed,
            usage=LLMUsage(
                provider=self.name,
                model=getattr(response, "model", None) or self.model,
                input_tokens=getattr(usage, "input_tokens", 0) or 0,
                output_tokens=getattr(usage, "output_tokens", 0) or 0,
                request_id=getattr(response, "_request_id", None),
            ),
        )
