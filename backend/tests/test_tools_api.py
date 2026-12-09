import pytest

from app.core.config import get_settings
from tests.factories import auth_headers, make_user

URL = "/api/v1/tools"


@pytest.fixture
def api(db_client, db):
    db_client.headers.update(auth_headers(make_user(db)))
    return db_client


def by_name(api):
    return {t["name"]: t for t in api.get(URL).json()}


def test_requires_authentication(db_client):
    assert db_client.get(URL).status_code == 401


def test_lists_every_tool_with_schema_and_rules(api):
    tools = by_name(api)
    assert len(tools) == 9
    send = tools["send_email"]
    assert send["requires_approval"] is True and send["side_effect"] == "external_write"
    assert send["approval_reason"] and "to" in send["input_schema"]["properties"]
    assert send["workflow_types"] == ["email_draft", "general"]
    assert tools["list_tasks"]["requires_approval"] is False


def test_unconfigured_integrations_are_reported_unavailable(api):
    tools = by_name(api)
    assert tools["send_email"]["available"] is False
    assert "No email provider" in tools["send_email"]["unavailable_reason"]
    assert tools["search_information"]["available"] is False
    # Drafting does not depend on a provider, so it stays available.
    assert tools["generate_email_draft"]["available"] is True


def test_configured_providers_make_tools_available(api, monkeypatch):
    monkeypatch.setenv("SEARCH_PROVIDER", "tavily")
    monkeypatch.setenv("TAVILY_API_KEY", "k")
    get_settings.cache_clear()
    try:
        assert by_name(api)["search_information"]["available"] is True
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_kill_switch_shows_as_unavailable(api, monkeypatch):
    monkeypatch.setenv("DISABLED_TOOLS", "list_tasks")
    get_settings.cache_clear()
    try:
        tool = by_name(api)["list_tasks"]
        assert tool["available"] is False and "administrator" in tool["unavailable_reason"]
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_there_is_no_endpoint_that_runs_a_tool_directly(api):
    for method, path in [
        ("post", f"{URL}/send_email"),
        ("post", f"{URL}/send_email/execute"),
        ("post", URL),
    ]:
        assert getattr(api, method)(path, json={}).status_code in (404, 405)
