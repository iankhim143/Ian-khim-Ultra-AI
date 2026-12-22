"""Pydantic schemas for Roblox projects, project files, and project memory."""

from typing import Literal
from pydantic import BaseModel, Field

ProjectStatus = Literal["active", "archived"]
ScriptType = Literal["Script", "LocalScript", "ModuleScript", "Markdown", "JSON"]
MemoryCategory = Literal["architecture", "mechanics", "economy", "security", "constraint"]


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    genre: str = Field(default="", max_length=80)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    genre: str | None = Field(default=None, max_length=80)
    status: ProjectStatus | None = None


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: str
    genre: str
    status: ProjectStatus
    created_at: str
    updated_at: str


class ProjectFileUpsert(BaseModel):
    path: str = Field(min_length=1, max_length=260)
    service: str = Field(min_length=1, max_length=80)
    script_type: ScriptType = "ModuleScript"
    content: str = Field(default="", max_length=250_000)


class ProjectFileUpdate(BaseModel):
    path: str | None = Field(default=None, min_length=1, max_length=260)
    service: str | None = Field(default=None, min_length=1, max_length=80)
    script_type: ScriptType | None = None
    content: str | None = Field(default=None, max_length=250_000)


class ProjectFileResponse(BaseModel):
    id: str
    project_id: str
    path: str
    service: str
    script_type: ScriptType
    content: str
    created_at: str
    updated_at: str


class ProjectExportPreviewResponse(BaseModel):
    project_id: str
    project_name: str
    archive_name: str
    file_count: int
    luau_file_count: int
    memory_count: int
    total_content_bytes: int
    include_memories: bool
    include_docs: bool
    included_paths: list[str]
    naming_notes: list[str]
    rojo_project: dict[str, object]
    verification_status: Literal["unverified_in_studio"] = "unverified_in_studio"
    disclaimer: str


class ProjectMemoryCreate(BaseModel):
    category: MemoryCategory = "architecture"
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=10_000)


class ProjectMemoryUpdate(BaseModel):
    category: MemoryCategory | None = None
    title: str | None = Field(default=None, min_length=1, max_length=160)
    content: str | None = Field(default=None, min_length=1, max_length=10_000)


class ProjectMemoryResponse(BaseModel):
    id: str
    project_id: str
    category: MemoryCategory
    title: str
    content: str
    created_at: str
    updated_at: str
