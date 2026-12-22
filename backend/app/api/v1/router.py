"""Version 1 API router aggregation."""

from fastapi import APIRouter

from app.api.v1.builder import router as builder_router
from app.api.v1.conversations import router as conversations_router
from app.api.v1.health import router as health_router
from app.api.v1.inference import router as inference_router
from app.api.v1.knowledge import router as knowledge_router
from app.api.v1.models import router as models_router
from app.api.v1.projects import router as projects_router
from app.api.v1.settings import router as settings_router
from app.api.v1.studio import router as studio_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health_router)
api_v1_router.include_router(projects_router)
api_v1_router.include_router(conversations_router)
api_v1_router.include_router(settings_router)
api_v1_router.include_router(inference_router)
api_v1_router.include_router(knowledge_router)
api_v1_router.include_router(builder_router)
api_v1_router.include_router(models_router)
api_v1_router.include_router(studio_router)
