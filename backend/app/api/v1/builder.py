"""REST endpoints for the Phase 7 modular Roblox Game Builder."""

from fastapi import APIRouter, Depends

from app.ai.service import InferenceService
from app.api.v1.inference import get_inference_service
from app.builder.service import GameBuilderService
from app.core.config import Settings, get_settings
from app.db.connection import DatabaseManager
from app.db.dependencies import get_db
from app.schemas.builder import (
    GameBuildBundleResponse,
    GameBuildRequest,
    GenreTemplateResponse,
    ProjectValidationResponse,
)

router = APIRouter(prefix="/builder", tags=["builder"])


def get_game_builder_service(
    settings: Settings = Depends(get_settings),
    db: DatabaseManager = Depends(get_db),
    inference_service: InferenceService = Depends(get_inference_service),
) -> GameBuilderService:
    """FastAPI dependency returning a GameBuilderService."""
    return GameBuilderService(
        settings=settings,
        db=db,
        inference_service=inference_service,
    )


@router.get("/genres", response_model=list[GenreTemplateResponse])
def list_builder_genres(
    svc: GameBuilderService = Depends(get_game_builder_service),
) -> list[GenreTemplateResponse]:
    return svc.list_genres()


@router.post("/preview", response_model=GameBuildBundleResponse)
async def preview_game_build(
    payload: GameBuildRequest,
    svc: GameBuilderService = Depends(get_game_builder_service),
) -> GameBuildBundleResponse:
    return await svc.preview(payload)


@router.post("/generate", response_model=GameBuildBundleResponse)
async def generate_and_save_game(
    payload: GameBuildRequest,
    svc: GameBuilderService = Depends(get_game_builder_service),
) -> GameBuildBundleResponse:
    return await svc.build_and_save(payload)


@router.post("/projects/{project_id}/validate", response_model=ProjectValidationResponse)
def validate_saved_project(
    project_id: str,
    svc: GameBuilderService = Depends(get_game_builder_service),
) -> ProjectValidationResponse:
    return svc.validate_saved_project(project_id)
