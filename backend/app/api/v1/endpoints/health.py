"""Liveness and readiness probes.

- GET /health        the process is up (no dependency calls; cheap enough for Docker).
- GET /health/ready  required dependencies answer; 503 when any required one fails.
"""

from fastapi import APIRouter, Depends, Response, status

from app.core.config import Settings, get_settings
from app.schemas.health import LivenessResponse, ReadinessResponse
from app.services.health import HealthChecker, get_health_checker

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=LivenessResponse, summary="Liveness probe")
def liveness(settings: Settings = Depends(get_settings)) -> LivenessResponse:
    return LivenessResponse(
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    summary="Readiness probe",
    responses={503: {"model": ReadinessResponse, "description": "A required dependency failed"}},
)
def readiness(
    response: Response, checker: HealthChecker = Depends(get_health_checker)
) -> ReadinessResponse:
    components = checker.run()
    required_failed = any(c.status == "error" and c.required for c in components.values())
    optional_failed = any(c.status == "error" and not c.required for c in components.values())

    if required_failed:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        overall = "not_ready"
    elif optional_failed:
        overall = "degraded"
    else:
        overall = "ready"
    return ReadinessResponse(status=overall, components=components)
