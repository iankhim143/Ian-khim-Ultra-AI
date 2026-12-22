"""REST endpoints for Roblox projects, project files, memories, and ZIP exports."""

import io

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import StreamingResponse

from app.core.config import Settings, get_settings
from app.db.connection import DatabaseManager
from app.db.dependencies import get_db
from app.schemas.projects import (
    ProjectCreate,
    ProjectExportPreviewResponse,
    ProjectFileResponse,
    ProjectFileUpdate,
    ProjectFileUpsert,
    ProjectMemoryCreate,
    ProjectMemoryResponse,
    ProjectMemoryUpdate,
    ProjectResponse,
    ProjectUpdate,
)
from app.services.export_service import build_project_export
from app.services.project_service import ProjectService

router = APIRouter(prefix="/projects", tags=["projects"])
_STREAM_CHUNK_SIZE = 65_536


def _service(db: DatabaseManager = Depends(get_db)) -> ProjectService:
    return ProjectService(db)


def _iter_bytes(data: bytes, chunk_size: int = _STREAM_CHUNK_SIZE):
    view = io.BytesIO(data)
    while chunk := view.read(chunk_size):
        yield chunk


@router.get("", response_model=list[ProjectResponse])
def list_projects(svc: ProjectService = Depends(_service)) -> list[ProjectResponse]:
    return svc.list_projects()


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate, svc: ProjectService = Depends(_service)
) -> ProjectResponse:
    return svc.create_project(payload)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: str, svc: ProjectService = Depends(_service)) -> ProjectResponse:
    return svc.get_project(project_id)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str, payload: ProjectUpdate, svc: ProjectService = Depends(_service)
) -> ProjectResponse:
    return svc.update_project(project_id, payload)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str, svc: ProjectService = Depends(_service)) -> Response:
    svc.delete_project(project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{project_id}/files", response_model=list[ProjectFileResponse])
def list_project_files(
    project_id: str, svc: ProjectService = Depends(_service)
) -> list[ProjectFileResponse]:
    return svc.list_files(project_id)


@router.put("/{project_id}/files", response_model=ProjectFileResponse)
def upsert_project_file(
    project_id: str, payload: ProjectFileUpsert, svc: ProjectService = Depends(_service)
) -> ProjectFileResponse:
    return svc.upsert_file(project_id, payload)


@router.patch("/{project_id}/files/{file_id}", response_model=ProjectFileResponse)
def update_project_file(
    project_id: str,
    file_id: str,
    payload: ProjectFileUpdate,
    svc: ProjectService = Depends(_service),
) -> ProjectFileResponse:
    return svc.update_file(project_id, file_id, payload)


@router.delete("/{project_id}/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project_file(
    project_id: str, file_id: str, svc: ProjectService = Depends(_service)
) -> Response:
    svc.delete_file(project_id, file_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{project_id}/memories", response_model=list[ProjectMemoryResponse])
def list_project_memories(
    project_id: str, svc: ProjectService = Depends(_service)
) -> list[ProjectMemoryResponse]:
    return svc.list_memories(project_id)


@router.post(
    "/{project_id}/memories",
    response_model=ProjectMemoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project_memory(
    project_id: str, payload: ProjectMemoryCreate, svc: ProjectService = Depends(_service)
) -> ProjectMemoryResponse:
    return svc.create_memory(project_id, payload)


@router.patch("/{project_id}/memories/{memory_id}", response_model=ProjectMemoryResponse)
def update_project_memory(
    project_id: str,
    memory_id: str,
    payload: ProjectMemoryUpdate,
    svc: ProjectService = Depends(_service),
) -> ProjectMemoryResponse:
    return svc.update_memory(project_id, memory_id, payload)


@router.delete("/{project_id}/memories/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project_memory(
    project_id: str, memory_id: str, svc: ProjectService = Depends(_service)
) -> Response:
    svc.delete_memory(project_id, memory_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{project_id}/export/preview",
    response_model=ProjectExportPreviewResponse,
    summary="Preview Rojo-compatible ZIP export contents",
)
def preview_project_export(
    project_id: str,
    include_memories: bool = Query(default=True),
    include_docs: bool = Query(default=True),
    svc: ProjectService = Depends(_service),
) -> ProjectExportPreviewResponse:
    project = svc.get_project(project_id)
    files = svc.list_files(project_id)
    memories = svc.list_memories(project_id)
    bundle = build_project_export(
        project,
        files,
        memories,
        include_memories=include_memories,
        include_docs=include_docs,
    )
    return bundle.preview


@router.get(
    "/{project_id}/export",
    summary="Stream Rojo-compatible ZIP project export",
)
def export_project_zip(
    project_id: str,
    include_memories: bool = Query(default=True),
    include_docs: bool = Query(default=True),
    save_copy: bool = Query(default=False),
    svc: ProjectService = Depends(_service),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    project = svc.get_project(project_id)
    files = svc.list_files(project_id)
    memories = svc.list_memories(project_id)
    bundle = build_project_export(
        project,
        files,
        memories,
        include_memories=include_memories,
        include_docs=include_docs,
        save_dir=settings.exports_dir if save_copy else None,
    )
    headers = {
        "Content-Disposition": f'attachment; filename="{bundle.archive_name}"',
        "X-Export-Archive-Name": bundle.archive_name,
        "X-Export-File-Count": str(bundle.preview.file_count),
        "X-Verification-Status": "unverified_in_studio",
    }
    return StreamingResponse(
        _iter_bytes(bundle.zip_bytes),
        media_type="application/zip",
        headers=headers,
    )
