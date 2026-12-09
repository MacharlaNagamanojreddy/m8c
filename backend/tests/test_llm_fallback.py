import pytest
from pydantic import BaseModel

from app.core.config import Settings
from app.llm.base import LLMError, LLMRefused, LLMResult, LLMUsage
from app.llm.factory import build_llm
from app.llm.fallback import FallbackLLM


class Out(BaseModel):
    value: str


class Fake:
    name = "fake"

    def __init__(self, model, *, error=None, value="ok"):
        self.model, self.error, self.value, self.calls = model, error, value, 0

    def parse(self, *, system, user, output_model, max_tokens):
        self.calls += 1
        if self.error:
            raise self.error
        return LLMResult(
            parsed=Out(value=self.value), usage=LLMUsage(provider="fake", model=self.model)
        )


def run(client):
    return client.parse(system="s", user="u", output_model=Out, max_tokens=10)


def limited():
    return LLMError("The model is rate limited.", code="llm_rate_limited", retryable=True)


def test_first_model_answers_and_the_rest_are_not_called():
    a, b = Fake("a"), Fake("b")
    assert run(FallbackLLM([a, b])).usage.model == "a"
    assert b.calls == 0


def test_moves_to_the_next_model_when_one_is_rate_limited():
    a, b = Fake("a", error=limited()), Fake("b", value="from b")
    result = run(FallbackLLM([a, b]))
    assert result.parsed.value == "from b" and result.usage.model == "b"


def test_all_models_failing_raises_a_retryable_error_naming_the_count():
    chain = FallbackLLM([Fake("a", error=limited()), Fake("b", error=limited())])
    with pytest.raises(LLMError) as exc:
        run(chain)
    assert exc.value.retryable and exc.value.code == "llm_rate_limited"
    assert "Tried 2 model(s)" in exc.value.message


@pytest.mark.parametrize(
    "error",
    [LLMError("bad key", code="llm_auth"), LLMRefused("declined")],
)
def test_credentials_and_refusals_do_not_fall_through(error):
    b = Fake("b")
    with pytest.raises(LLMError):
        run(FallbackLLM([Fake("a", error=error), b]))
    assert b.calls == 0


def test_stops_trying_new_models_once_the_budget_is_spent():
    a, b = Fake("a", error=limited()), Fake("b")
    with pytest.raises(LLMError):
        run(FallbackLLM([a, b], total_budget_seconds=-1))
    assert b.calls == 0


def test_factory_builds_a_chain_from_comma_separated_settings():
    s = Settings(
        llm_provider="openrouter",
        openrouter_api_key="k",
        llm_model="main:free",
        llm_fallback_models="two:free, three:free, main:free",
        _env_file=None,
    )
    llm = build_llm(s)
    assert isinstance(llm, FallbackLLM) and llm.models == ["main:free", "two:free", "three:free"]


def test_factory_without_fallbacks_returns_the_plain_client():
    s = Settings(
        llm_provider="openrouter", openrouter_api_key="k", llm_model="m:free", _env_file=None
    )
    assert not isinstance(build_llm(s), FallbackLLM)


def test_paid_openrouter_models_are_refused_unless_explicitly_allowed():
    base = dict(llm_provider="openrouter", openrouter_api_key="k", _env_file=None)
    with pytest.raises(ValueError, match="can cost money"):
        Settings(llm_model="anthropic/claude-sonnet-4.5", **base)
    with pytest.raises(ValueError, match="can cost money"):
        Settings(llm_model="a:free", llm_fallback_models="openai/gpt-5", **base)
    Settings(llm_model="openrouter/free", llm_fallback_models="b:free", **base)
    Settings(llm_model="anthropic/claude-sonnet-4.5", llm_allow_paid_models=True, **base)
