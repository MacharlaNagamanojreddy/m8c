"""The Claude provider against a fake SDK client: request shape, result mapping, errors."""

from types import SimpleNamespace

import anthropic
import httpx
import pydantic
import pytest

from app.agents.plan import PlanDraft
from app.core.config import Settings
from app.llm.anthropic_provider import AnthropicLLM
from app.llm.base import LLMError, LLMRefused
from app.llm.factory import build_llm
from tests.llm_support import draft, step

REQ = httpx.Request("POST", "https://api.anthropic.com/v1/messages")


def response(**kw):
    base = {
        "stop_reason": "end_turn",
        "parsed_output": draft(step("A", tool="list_tasks")),
        "usage": SimpleNamespace(input_tokens=1200, output_tokens=340),
        "model": "claude-opus-5-5",
        "_request_id": "req_123",
        "stop_details": None,
    }
    return SimpleNamespace(**{**base, **kw})


class FakeClient:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, []
        self.messages = SimpleNamespace(parse=self._parse)

    def _parse(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.result


def llm(client) -> AnthropicLLM:
    return AnthropicLLM("claude-opus-5-5", client=client, timeout=42.0)


def ask(client):
    return llm(client).parse(system="SYS", user="USER", output_model=PlanDraft, max_tokens=9000)


def test_request_uses_structured_output_with_the_models_settings():
    client = FakeClient(response())
    ask(client)
    call = client.calls[0]
    assert call["model"] == "claude-opus-5-5" and call["max_tokens"] == 9000
    assert call["system"] == "SYS" and call["messages"] == [{"role": "user", "content": "USER"}]
    assert call["output_format"] is PlanDraft and call["timeout"] == 42.0
    # No thinking or sampling overrides: the model's defaults apply.
    assert not {"thinking", "temperature", "top_p", "tools", "tool_choice"} & set(call)


def test_result_and_usage_are_mapped():
    result = ask(FakeClient(response()))
    assert result.parsed.steps[0].name == "A"
    assert (result.usage.input_tokens, result.usage.output_tokens) == (1200, 340)
    assert result.usage.model == "claude-opus-5-5" and result.usage.request_id == "req_123"
    assert result.usage.provider == "anthropic"


def test_refusal_is_reported_with_its_category_and_not_retried_here():
    refused = response(
        stop_reason="refusal", parsed_output=None, stop_details=SimpleNamespace(category="cyber")
    )
    with pytest.raises(LLMRefused) as exc:
        ask(FakeClient(refused))
    assert exc.value.category == "cyber" and not exc.value.retryable


def test_truncated_and_empty_answers_are_retryable_invalid_output():
    with pytest.raises(LLMError) as truncated:
        ask(FakeClient(response(stop_reason="max_tokens")))
    assert truncated.value.code == "llm_truncated" and truncated.value.retryable

    with pytest.raises(LLMError) as empty:
        ask(FakeClient(response(parsed_output=None)))
    assert empty.value.code == "llm_invalid_output" and empty.value.retryable


def test_schema_validation_failure_is_retryable_invalid_output():
    with pytest.raises(pydantic.ValidationError) as caught:
        PlanDraft.model_validate({})
    with pytest.raises(LLMError) as exc:
        ask(FakeClient(error=caught.value))
    assert exc.value.code == "llm_invalid_output" and exc.value.retryable


def status_error(cls, status):
    return cls("boom", response=httpx.Response(status, request=REQ), body=None)


@pytest.mark.parametrize(
    ("error", "code", "retryable"),
    [
        (anthropic.APITimeoutError(request=REQ), "llm_timeout", True),
        (anthropic.APIConnectionError(request=REQ), "llm_unreachable", True),
        (status_error(anthropic.RateLimitError, 429), "llm_rate_limited", True),
        (status_error(anthropic.AuthenticationError, 401), "llm_auth", False),
        (status_error(anthropic.PermissionDeniedError, 403), "llm_auth", False),
        (status_error(anthropic.BadRequestError, 400), "llm_bad_request", False),
        (status_error(anthropic.InternalServerError, 500), "llm_provider_error", True),
        (status_error(anthropic.NotFoundError, 404), "llm_provider_error", False),
    ],
)
def test_sdk_errors_are_classified_and_never_leak_details(error, code, retryable):
    with pytest.raises(LLMError) as exc:
        ask(FakeClient(error=error))
    assert exc.value.code == code and exc.value.retryable is retryable
    assert "boom" not in exc.value.message


def test_factory_builds_only_when_configured(monkeypatch):
    assert build_llm(Settings(_env_file=None)) is None
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    monkeypatch.setenv("LLM_MODEL", "claude-sonnet-5-5")
    built = build_llm(Settings(_env_file=None))
    assert built.name == "anthropic" and built.model == "claude-sonnet-5-5"


def test_default_model_is_the_current_opus():
    assert Settings(_env_file=None).llm_model == "claude-opus-5-5"
