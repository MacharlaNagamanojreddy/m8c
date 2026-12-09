"""Models via OpenRouter's OpenAI-compatible chat completions API, with JSON-schema output.

The reply is always validated against the Pydantic model; nothing the model returns is trusted
beyond that, and parse failures are retryable errors rather than silent fallbacks.
"""

import json
import logging
import time

import httpx
import pydantic

from app.llm.base import LLMError, LLMResult, LLMUsage, T

logger = logging.getLogger(__name__)

BASE_URL = "https://openrouter.ai/api/v1"


def strict_schema(schema: dict) -> dict:
    """Strict JSON-schema form: every object forbids extra keys and lists all its properties
    as required. Free models follow this far more reliably than a loose schema; the reply is
    still validated against the Pydantic model afterwards."""

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object" or "properties" in node:
                node["additionalProperties"] = False
                node["required"] = list(node.get("properties", {}))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    result = json.loads(json.dumps(schema))
    walk(result)
    return result


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text.strip()


class OpenRouterLLM:
    name = "openrouter"

    def __init__(
        self,
        model: str,
        *,
        api_key: str,
        timeout: float = 120.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.model = model
        self._deadline = timeout
        self._client = client or httpx.Client(
            base_url=BASE_URL,
            timeout=timeout,
            headers={"Authorization": f"Bearer {api_key}", "X-Title": "Agentic Automation"},
        )

    def _post_with_deadline(self, body: dict) -> httpx.Response:
        """POST, but give up after a hard total deadline: read timeouts alone are reset by
        queue keepalives, so a congested free model could otherwise hang a request."""
        started = time.monotonic()
        with self._client.stream("POST", "/chat/completions", json=body) as response:
            chunks = []
            for chunk in response.iter_bytes():
                chunks.append(chunk)
                if time.monotonic() - started > self._deadline:
                    raise httpx.ReadTimeout("total deadline exceeded")
            # iter_bytes already decoded the body, so drop the encoding/length headers.
            headers = {
                k: v
                for k, v in response.headers.items()
                if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")
            }
            return httpx.Response(response.status_code, content=b"".join(chunks), headers=headers)

    def parse(
        self, *, system: str, user: str, output_model: type[T], max_tokens: int
    ) -> LLMResult[T]:
        schema = strict_schema(output_model.model_json_schema())
        body = {
            "model": self.model,
            "max_tokens": max_tokens,
            # Structured plans and tool arguments should be deterministic, not creative.
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": output_model.__name__, "strict": True, "schema": schema},
            },
        }
        try:
            response = self._post_with_deadline(body)
        except httpx.TimeoutException as exc:
            raise LLMError("The model timed out.", code="llm_timeout", retryable=True) from exc
        except httpx.HTTPError as exc:
            logger.warning("OpenRouter request failed: %r", exc)
            raise LLMError(
                "Could not reach the model.", code="llm_unreachable", retryable=True
            ) from exc

        status = response.status_code
        if status in (401, 403):
            raise LLMError("The model provider rejected the credentials.", code="llm_auth")
        if status == 429:
            raise LLMError("The model is rate limited.", code="llm_rate_limited", retryable=True)
        if status >= 400:
            logger.warning("OpenRouter error %s: %s", status, response.text[:300])
            raise LLMError(
                f"The model provider returned an error ({status}).",
                code="llm_provider_error",
                retryable=status >= 500,
            )
        try:
            data = response.json()
            choice = data["choices"][0]
            content = choice["message"]["content"] or ""
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError(
                "The model returned an unreadable response.",
                code="llm_invalid_output",
                retryable=True,
            ) from exc
        if choice.get("finish_reason") == "length":
            raise LLMError("The model's answer was cut off.", code="llm_truncated", retryable=True)
        try:
            parsed = output_model.model_validate_json(_strip_fences(content))
        except pydantic.ValidationError as exc:
            raise LLMError(
                "The model's answer did not match the required format.",
                code="llm_invalid_output",
                retryable=True,
            ) from exc

        usage = data.get("usage") or {}
        return LLMResult(
            parsed=parsed,
            usage=LLMUsage(
                provider=self.name,
                model=data.get("model") or self.model,
                input_tokens=usage.get("prompt_tokens", 0) or 0,
                output_tokens=usage.get("completion_tokens", 0) or 0,
                request_id=data.get("id"),
            ),
        )
