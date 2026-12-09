"""External integrations behind small interfaces: web search and outbound email.

Both are optional. A provider reports success only when the external service confirms it.
"""

import re
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from typing import Protocol
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel

from app.core.config import Settings
from app.tools.errors import ProviderError

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(value: str, limit: int) -> str:
    """Normalise untrusted text: drop control characters, collapse whitespace, cap length."""
    value = _CONTROL.sub("", value)
    value = " ".join(value.split())
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


class SearchHit(BaseModel):
    title: str
    url: str
    snippet: str


class SearchProvider(Protocol):
    name: str

    def search(self, query: str, max_results: int) -> list[SearchHit]: ...


class OutgoingEmail(BaseModel):
    to: list[str]
    cc: list[str] = []
    subject: str
    body: str


class SentEmail(BaseModel):
    provider: str
    message_id: str
    accepted_recipients: list[str]


class EmailProvider(Protocol):
    name: str

    def send(self, email: OutgoingEmail) -> SentEmail: ...


class TavilySearchProvider:
    name = "tavily"
    _URL = "https://api.tavily.com/search"

    def __init__(self, api_key: str, client: httpx.Client | None = None) -> None:
        self._api_key = api_key
        self._client = client or httpx.Client(timeout=httpx.Timeout(15.0, connect=5.0))

    def search(self, query: str, max_results: int) -> list[SearchHit]:
        try:
            response = self._client.post(
                self._URL,
                json={"query": query, "max_results": max_results, "search_depth": "basic"},
                headers={"Authorization": f"Bearer {self._api_key}"},
            )
        except httpx.TimeoutException as exc:
            raise ProviderError("The search provider timed out.", retryable=True) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                "The search provider could not be reached.", retryable=True
            ) from exc

        if response.status_code in (401, 403):
            raise ProviderError("The search provider rejected the API key.", retryable=False)
        if response.status_code == 429 or response.status_code >= 500:
            raise ProviderError(
                f"The search provider is unavailable (HTTP {response.status_code}).", retryable=True
            )
        if response.status_code >= 400:
            raise ProviderError(
                f"The search provider refused the request (HTTP {response.status_code}).",
                retryable=False,
            )
        try:
            raw = response.json()["results"]
        except (ValueError, KeyError, TypeError) as exc:
            raise ProviderError("The search provider returned an unreadable response.") from exc

        hits: list[SearchHit] = []
        for item in raw[:max_results]:
            url = str(item.get("url", ""))
            # Only http(s) links are kept: no javascript:, data: or file: URLs reach the UI.
            if urlparse(url).scheme not in ("http", "https"):
                continue
            hits.append(
                SearchHit(
                    title=clean_text(str(item.get("title", "")), 200) or url,
                    url=url,
                    snippet=clean_text(str(item.get("content", "")), 1000),
                )
            )
        return hits


class SmtpEmailProvider:
    name = "smtp"

    def __init__(
        self,
        host: str,
        port: int,
        sender: str,
        username: str | None = None,
        password: str | None = None,
        use_starttls: bool = True,
    ) -> None:
        self._host, self._port, self._sender = host, port, sender
        self._username, self._password, self._starttls = username, password, use_starttls

    def send(self, email: OutgoingEmail) -> SentEmail:
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = ", ".join(email.to)
        if email.cc:
            message["Cc"] = ", ".join(email.cc)
        message["Subject"] = email.subject
        message["Date"] = formatdate(localtime=True)
        message_id = make_msgid(domain=self._sender.rsplit("@", 1)[-1])
        message["Message-ID"] = message_id
        message.set_content(email.body)

        recipients = [*email.to, *email.cc]
        try:
            with smtplib.SMTP(self._host, self._port, timeout=15) as smtp:
                if self._starttls:
                    smtp.starttls(context=ssl.create_default_context())
                if self._username and self._password:
                    smtp.login(self._username, self._password)
                refused = smtp.send_message(message, to_addrs=recipients)
        except smtplib.SMTPAuthenticationError as exc:
            raise ProviderError("The mail server rejected the credentials.") from exc
        except smtplib.SMTPRecipientsRefused as exc:
            raise ProviderError("The mail server refused every recipient.") from exc
        except (smtplib.SMTPServerDisconnected, TimeoutError, OSError) as exc:
            raise ProviderError("The mail server could not be reached.", retryable=True) from exc
        except smtplib.SMTPException as exc:
            raise ProviderError(
                f"The mail server reported an error ({type(exc).__name__})."
            ) from exc

        accepted = [r for r in recipients if r not in refused]
        if not accepted:
            raise ProviderError("The mail server refused every recipient.")
        return SentEmail(provider=self.name, message_id=message_id, accepted_recipients=accepted)


def build_search_provider(settings: Settings) -> SearchProvider | None:
    if settings.search_provider == "tavily" and settings.tavily_api_key:
        return TavilySearchProvider(settings.tavily_api_key.get_secret_value())
    return None


def build_email_provider(settings: Settings) -> EmailProvider | None:
    if settings.email_provider == "smtp" and settings.smtp_host and settings.email_from:
        return SmtpEmailProvider(
            host=settings.smtp_host,
            port=settings.smtp_port,
            sender=settings.email_from,
            username=settings.smtp_username,
            password=settings.smtp_password.get_secret_value() if settings.smtp_password else None,
            use_starttls=settings.smtp_use_starttls,
        )
    return None
