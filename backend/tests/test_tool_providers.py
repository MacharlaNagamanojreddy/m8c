"""Providers against fake transports: no network, no mail server."""

import smtplib

import httpx
import pytest

from app.core.config import Settings
from app.tools.errors import ProviderError
from app.tools.providers import (
    OutgoingEmail,
    SmtpEmailProvider,
    TavilySearchProvider,
    build_email_provider,
    build_search_provider,
    clean_text,
)


def tavily(handler) -> TavilySearchProvider:
    return TavilySearchProvider(
        "tvly-test", client=httpx.Client(transport=httpx.MockTransport(handler))
    )


def test_search_parses_results_and_sends_the_key_as_a_header_only():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers["authorization"]
        seen["body"] = request.content.decode()
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "title": "  Report \x00 2026 ",
                        "url": "https://a.example/r",
                        "content": "Body\n\ntext",
                    },
                    {"title": "Bad", "url": "javascript:alert(1)", "content": "x"},
                    {"title": "Also bad", "url": "file:///etc/passwd", "content": "x"},
                ]
            },
        )

    hits = tavily(handler).search("eu market", 5)
    assert [h.url for h in hits] == ["https://a.example/r"]  # non-http(s) links dropped
    assert hits[0].title == "Report 2026" and hits[0].snippet == "Body text"
    assert seen["auth"] == "Bearer tvly-test" and "tvly-test" not in seen["body"]


@pytest.mark.parametrize(
    ("status", "retryable"),
    [(401, False), (403, False), (400, False), (429, True), (500, True), (503, True)],
)
def test_search_http_errors_are_classified(status, retryable):
    with pytest.raises(ProviderError) as exc:
        tavily(lambda r: httpx.Response(status)).search("q", 3)
    assert exc.value.retryable is retryable


def test_search_timeout_is_retryable_and_garbage_is_not():
    def timeout(request):
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(ProviderError) as exc:
        tavily(timeout).search("q", 3)
    assert exc.value.retryable

    with pytest.raises(ProviderError) as exc:
        tavily(lambda r: httpx.Response(200, text="<html>not json</html>")).search("q", 3)
    assert not exc.value.retryable


def test_clean_text_strips_control_chars_and_caps_length():
    assert clean_text("a\x00b\x1fc  d", 50) == "abc d"
    assert len(clean_text("x" * 500, 100)) == 100


# --- SMTP -----------------------------------------------------------------------------------


class FakeSMTP:
    instances: list["FakeSMTP"] = []
    refuse: dict = {}
    login_error: Exception | None = None

    def __init__(self, host, port, timeout):
        self.host, self.port, self.timeout = host, port, timeout
        self.started_tls = False
        self.logged_in = None
        self.message = None
        self.to_addrs = None
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context):
        self.started_tls = True

    def login(self, user, password):
        if FakeSMTP.login_error:
            raise FakeSMTP.login_error
        self.logged_in = (user, password)

    def send_message(self, message, to_addrs):
        self.message, self.to_addrs = message, to_addrs
        return FakeSMTP.refuse


@pytest.fixture
def smtp(monkeypatch):
    FakeSMTP.instances, FakeSMTP.refuse, FakeSMTP.login_error = [], {}, None
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    return FakeSMTP


def provider() -> SmtpEmailProvider:
    return SmtpEmailProvider("smtp.example.com", 587, "bot@acme.example", "user", "pw")


MAIL = OutgoingEmail(to=["a@x.example"], cc=["b@x.example"], subject="Hello", body="Body text")


def test_smtp_sends_over_starttls_and_reports_message_id(smtp):
    sent = provider().send(MAIL)
    conn = smtp.instances[0]
    assert conn.started_tls and conn.logged_in == ("user", "pw") and conn.timeout == 15
    assert conn.message["From"] == "bot@acme.example" and conn.message["Subject"] == "Hello"
    assert conn.to_addrs == ["a@x.example", "b@x.example"]
    assert sent.message_id == conn.message["Message-ID"] and sent.provider == "smtp"
    assert sent.accepted_recipients == ["a@x.example", "b@x.example"]


def test_smtp_partial_refusal_reports_only_accepted_recipients(smtp):
    smtp.refuse = {"b@x.example": (550, b"no such user")}
    assert provider().send(MAIL).accepted_recipients == ["a@x.example"]


def test_smtp_all_refused_is_a_failure_not_a_send(smtp):
    smtp.refuse = {"a@x.example": (550, b""), "b@x.example": (550, b"")}
    with pytest.raises(ProviderError, match="refused every recipient"):
        provider().send(MAIL)


def test_smtp_bad_credentials_are_not_retryable_but_network_errors_are(smtp):
    smtp.login_error = smtplib.SMTPAuthenticationError(535, b"bad")
    with pytest.raises(ProviderError) as exc:
        provider().send(MAIL)
    assert not exc.value.retryable

    smtp.login_error = ConnectionRefusedError()
    with pytest.raises(ProviderError) as exc:
        provider().send(MAIL)
    assert exc.value.retryable


# --- settings -> providers ---------------------------------------------------------------------


def test_providers_are_off_by_default():
    s = Settings(_env_file=None)
    assert build_search_provider(s) is None and build_email_provider(s) is None


def test_configured_providers_are_built(monkeypatch):
    monkeypatch.setenv("SEARCH_PROVIDER", "tavily")
    monkeypatch.setenv("TAVILY_API_KEY", "k")
    monkeypatch.setenv("EMAIL_PROVIDER", "smtp")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("EMAIL_FROM", "bot@acme.example")
    s = Settings(_env_file=None)
    assert build_search_provider(s).name == "tavily" and build_email_provider(s).name == "smtp"


@pytest.mark.parametrize(
    "env",
    [
        {"SEARCH_PROVIDER": "tavily"},
        {"EMAIL_PROVIDER": "smtp"},
        {"EMAIL_PROVIDER": "smtp", "SMTP_HOST": "h"},
    ],
)
def test_selecting_a_provider_without_its_settings_fails_at_startup(monkeypatch, env):
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    with pytest.raises(ValueError):
        Settings(_env_file=None)


def test_disabled_tools_parse_from_a_comma_list(monkeypatch):
    monkeypatch.setenv("DISABLED_TOOLS", " send_email , create_task ,")
    assert Settings(_env_file=None).disabled_tools == ["send_email", "create_task"]
