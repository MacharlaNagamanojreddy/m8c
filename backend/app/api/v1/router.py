"""Version 1 API router. Each milestone mounts its feature routers here."""

from fastapi import APIRouter

from app.api.v1.endpoints import health

api_router = APIRouter()
api_router.include_router(health.router)
