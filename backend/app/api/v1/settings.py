"""REST endpoints for persistent non-secret user preferences."""

from fastapi import APIRouter, Depends, Response, status

from app.db.connection import DatabaseManager
from app.db.dependencies import get_db
from app.schemas.settings import SettingsMapResponse, SettingsUpdateRequest
from app.services.settings_service import SettingsService

router = APIRouter(prefix="/settings", tags=["settings"])


def _service(db: DatabaseManager = Depends(get_db)) -> SettingsService:
    return SettingsService(db)


@router.get("", response_model=SettingsMapResponse)
def get_settings_map(svc: SettingsService = Depends(_service)) -> SettingsMapResponse:
    return SettingsMapResponse(settings=svc.get_all())


@router.put("", response_model=SettingsMapResponse)
def update_settings_map(
    payload: SettingsUpdateRequest, svc: SettingsService = Depends(_service)
) -> SettingsMapResponse:
    return SettingsMapResponse(settings=svc.upsert_many(payload.settings))


@router.delete("/{key}", status_code=status.HTTP_204_NO_CONTENT)
def delete_setting(key: str, svc: SettingsService = Depends(_service)) -> Response:
    svc.delete_key(key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
