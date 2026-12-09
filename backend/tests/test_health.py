from app.schemas.health import ComponentHealth
from app.services.health import get_health_checker


class FakeChecker:
    def __init__(self, components: dict[str, ComponentHealth]):
        self.components = components

    def run(self) -> dict[str, ComponentHealth]:
        return self.components


def _override(app, **components: ComponentHealth) -> None:
    app.dependency_overrides[get_health_checker] = lambda: FakeChecker(components)


def test_liveness_reports_service_metadata(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["environment"] == "test"
    assert body["version"]


def test_every_response_carries_a_request_id(client):
    response = client.get("/api/v1/health")
    assert len(response.headers["X-Request-ID"]) == 32


def test_safe_caller_request_id_is_echoed_and_unsafe_one_replaced(client):
    assert (
        client.get("/api/v1/health", headers={"X-Request-ID": "abc-123"}).headers["X-Request-ID"]
        == "abc-123"
    )
    replaced = client.get("/api/v1/health", headers={"X-Request-ID": "bad id\n<script>"})
    assert replaced.headers["X-Request-ID"] != "bad id\n<script>"


def test_readiness_ready_when_dependencies_ok(app, client):
    _override(
        app,
        database=ComponentHealth(status="ok", latency_ms=1.0),
        redis=ComponentHealth(status="not_configured", required=False),
    )
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_readiness_503_when_database_down(app, client):
    _override(
        app,
        database=ComponentHealth(status="error", detail="OperationalError"),
        redis=ComponentHealth(status="not_configured", required=False),
    )
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_readiness_degraded_when_only_optional_dependency_fails(app, client):
    _override(
        app,
        database=ComponentHealth(status="ok"),
        redis=ComponentHealth(status="error", required=False, detail="ConnectionError"),
    )
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "degraded"


def test_unknown_route_returns_structured_error(client):
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_unhandled_exception_is_not_leaked(app):
    from fastapi.testclient import TestClient

    @app.get("/boom")
    def boom():
        raise RuntimeError("secret internal detail")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/boom")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret internal detail" not in response.text
