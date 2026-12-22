"""Pydantic schemas for the Phase 7 modular Roblox Game Builder."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.knowledge import KnowledgeCitationResponse
from app.schemas.projects import ScriptType

GameGenre = Literal["obby", "simulator", "tycoon", "rpg", "arena", "survival", "custom"]
FileAction = Literal["planned", "created", "updated", "kept_existing"]
ValidationSeverity = Literal["error", "warning"]
AiEnrichmentStatus = Literal["not_requested", "applied", "unavailable"]


class GenreTemplateResponse(BaseModel):
    id: GameGenre
    label: str
    description: str
    default_core_loop: list[str]
    default_features: list[str]
    recommended_players: int


class GameBuildRequest(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    genre: GameGenre = "obby"
    core_concept: str = Field(min_length=5, max_length=2000)
    target_players: int = Field(default=12, ge=1, le=100)
    progression_tiers: int = Field(default=5, ge=2, le=20)
    include_datastore: bool = True
    include_ui: bool = True
    include_npcs: bool = False
    monetization_enabled: bool = False
    features: list[str] = Field(default_factory=list, max_length=12)
    project_id: str | None = Field(default=None, max_length=64)
    overwrite_existing: bool = False
    selected_paths: list[str] | None = Field(default=None, max_length=50)
    use_ai_enrichment: bool = False


class RemoteSpecResponse(BaseModel):
    name: str
    remote_type: Literal["RemoteEvent", "RemoteFunction", "UnreliableRemoteEvent"]
    direction: Literal["client_to_server", "server_to_client", "bidirectional"]
    payload_schema: str
    validation_rules: list[str]
    cooldown_seconds: float


class DataStoreFieldResponse(BaseModel):
    name: str
    luau_type: str
    default_value: str
    purpose: str


class DataStoreSpecResponse(BaseModel):
    enabled: bool
    store_name: str
    schema_version: int
    retry_attempts: int
    autosave_seconds: int
    save_triggers: list[str]
    fields: list[DataStoreFieldResponse]


class GameDesignDocResponse(BaseModel):
    title: str
    genre: GameGenre
    core_concept: str
    target_players: int
    core_loop: list[str]
    mechanics: list[str]
    progression: list[str]
    economy: list[str]
    ui_map: list[str]
    multiplayer_notes: list[str]
    monetization_notes: list[str]


class GeneratedFileResponse(BaseModel):
    path: str
    service: str
    script_type: ScriptType
    role: str
    content: str
    line_count: int
    depends_on: list[str]
    verification_status: Literal["generated_unverified"] = "generated_unverified"
    action: FileAction = "planned"


class DependencyEdgeResponse(BaseModel):
    from_path: str
    to_path: str
    reason: str


class ValidationIssueResponse(BaseModel):
    severity: ValidationSeverity
    code: str
    message: str
    path: str | None = None


class ValidationReportResponse(BaseModel):
    valid: bool
    checks_run: list[str]
    error_count: int
    warning_count: int
    issues: list[ValidationIssueResponse]


class AiEnrichmentResponse(BaseModel):
    status: AiEnrichmentStatus
    provider: str | None = None
    model: str | None = None
    notes: str | None = None
    error_code: str | None = None


class SaveSummaryResponse(BaseModel):
    project_id: str
    project_name: str
    project_created: bool
    files_created: int
    files_updated: int
    files_kept_existing: int
    memories_created: int


class GameBuildBundleResponse(BaseModel):
    title: str
    genre: GameGenre
    generation_mode: Literal["deterministic_blueprint", "deterministic_plus_local_ai"]
    verification_status: Literal["generated_unverified"] = "generated_unverified"
    disclaimer: str
    gdd: GameDesignDocResponse
    folder_tree: list[str]
    remotes: list[RemoteSpecResponse]
    datastore: DataStoreSpecResponse
    files: list[GeneratedFileResponse]
    dependencies: list[DependencyEdgeResponse]
    validation: ValidationReportResponse
    studio_instructions: list[str]
    knowledge_citations: list[KnowledgeCitationResponse]
    ai_enrichment: AiEnrichmentResponse
    saved_summary: SaveSummaryResponse | None = None


class ProjectValidationResponse(BaseModel):
    project_id: str
    project_name: str
    file_count: int
    luau_file_count: int
    verification_status: Literal["unverified_in_studio"] = "unverified_in_studio"
    validation: ValidationReportResponse
