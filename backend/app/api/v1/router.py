"""Version 1 API router. Each milestone mounts its feature routers here."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    approvals,
    auth,
    health,
    tasks,
    templates,
    tools,
    workflows,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(workflows.router)
api_router.include_router(tasks.router)
api_router.include_router(tools.router)
api_router.include_router(approvals.router)
api_router.include_router(templates.router)
api_router.include_router(admin.router)
