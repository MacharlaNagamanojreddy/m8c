"""Dependency checks for the readiness probe.

Each check returns a ComponentHealth rather than raising, so one failing dependency
never hides the state of the others.
"""

import time
from dataclasses import dataclass

from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_engine
from app.schemas.health import ComponentHealth


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 1)


def check_database() -> ComponentHealth:
    started = time.perf_counter()
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return ComponentHealth(status="ok", latency_ms=_elapsed_ms(started))
    except Exception as exc:  # noqa: BLE001 - reported, not raised
        return ComponentHealth(
            status="error", latency_ms=_elapsed_ms(started), detail=type(exc).__name__
        )


def check_redis() -> ComponentHealth:
    url = get_settings().redis_url
    if not url:
        return ComponentHealth(status="not_configured", required=False)
    started = time.perf_counter()
    try:
        import redis  # local import: only needed when Redis is configured

        client = redis.Redis.from_url(url, socket_connect_timeout=2, socket_timeout=2)
        try:
            client.ping()
        finally:
            client.close()
        return ComponentHealth(status="ok", latency_ms=_elapsed_ms(started), required=False)
    except Exception as exc:  # noqa: BLE001
        return ComponentHealth(
            status="error",
            latency_ms=_elapsed_ms(started),
            detail=type(exc).__name__,
            required=False,
        )


def check_llm() -> ComponentHealth:
    """Configuration only: a health probe must not spend money on a model call."""
    settings = get_settings()
    if settings.llm_provider == "none":
        return ComponentHealth(status="not_configured", required=False)
    fallbacks = (
        f" +{len(settings.llm_fallback_models)} fallback" if settings.llm_fallback_models else ""
    )
    return ComponentHealth(
        status="ok", required=False, detail=f"{settings.llm_model}{fallbacks} (not probed)"
    )


@dataclass
class HealthChecker:
    """Bundles the checks so tests can swap them through a FastAPI dependency override."""

    def run(self) -> dict[str, ComponentHealth]:
        return {"database": check_database(), "redis": check_redis(), "llm": check_llm()}


def get_health_checker() -> HealthChecker:
    return HealthChecker()
