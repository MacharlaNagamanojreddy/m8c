import httpx
import pytest
from pydantic import BaseModel

from app.llm.base import LLMError
from app.llm.openrouter_provider import OpenRouterLLM


class Out(BaseModel):
    answer: str


def llm(handler):
    client = httpx.Client(base_url="https://x/api/v1", transport=httpx.MockTransport(handler))
    return OpenRouterLLM("m", api_key="k", client=client)


def ok(content, finish="stop"):
    return httpx.Response(
        200,
        json={
            "id": "r1",
            "model": "m",
            "choices": [{"message": {"content": content}, "finish_reason": finish}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 2},
        },
    )


def call(client):
    return client.parse(system="s", user="u", output_model=Out, max_tokens=100)


def test_parses_json_even_in_code_fences():
    result = call(llm(lambda r: ok('```json\n{"answer": "hi"}\n```')))
    assert result.parsed.answer == "hi" and result.usage.input_tokens == 3


def test_sends_schema_and_model():
    seen = {}

    def handler(request):
        seen["body"] = request.read().decode()
        return ok('{"answer": "x"}')

    call(llm(handler))
    assert '"json_schema"' in seen["body"] and '"model":"m"' in seen["body"].replace(" ", "")
    assert '"temperature":0' in seen["body"].replace(" ", "")


@pytest.mark.parametrize(
    ("response", "retryable"),
    [
        (httpx.Response(401), False),
        (httpx.Response(429), True),
        (httpx.Response(503), True),
        (httpx.Response(400), False),
        (ok("not json"), True),
        (ok('{"wrong": 1}'), True),
        (ok('{"answer": "x"}', finish="length"), True),
    ],
)
def test_failures_are_classified(response, retryable):
    with pytest.raises(LLMError) as err:
        call(llm(lambda r: response))
    assert err.value.retryable is retryable


def test_gzip_encoded_reply_is_decoded():
    import gzip

    payload = gzip.compress(
        b'{"id":"r","model":"m","choices":[{"message":{"content":"{\\"answer\\":\\"z\\"}"},'
        b'"finish_reason":"stop"}]}'
    )
    resp = httpx.Response(200, content=payload, headers={"content-encoding": "gzip"})
    assert call(llm(lambda r: resp)).parsed.answer == "z"


def test_strict_schema_forbids_extra_keys_and_requires_every_property():
    from pydantic import BaseModel

    from app.llm.openrouter_provider import strict_schema

    class Inner(BaseModel):
        a: int

    class Outer(BaseModel):
        title: str
        note: str | None = None
        inner: Inner

    schema = strict_schema(Outer.model_json_schema())
    assert schema["additionalProperties"] is False
    assert schema["required"] == ["title", "note", "inner"]
    inner = schema["$defs"]["Inner"]
    assert inner["additionalProperties"] is False and inner["required"] == ["a"]
