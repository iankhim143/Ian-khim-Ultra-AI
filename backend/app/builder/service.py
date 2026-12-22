"""Orchestration service for the Phase 7 modular Roblox Game Builder."""

from app.ai.exceptions import (
    InferenceError,
    ModelNotFoundError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.ai.service import InferenceService
from app.builder.generator import build_game_bundle, list_genre_templates
from app.builder.validator import validate_generated_files, validate_project_files
from app.core.config import Settings
from app.db.connection import DatabaseManager
from app.knowledge.service import KnowledgeService
from app.schemas.builder import (
    AiEnrichmentResponse,
    GameBuildBundleResponse,
    GameBuildRequest,
    GeneratedFileResponse,
    GenreTemplateResponse,
    ProjectValidationResponse,
    SaveSummaryResponse,
)
from app.schemas.knowledge import KnowledgeCitationResponse
from app.schemas.projects import (
    ProjectCreate,
    ProjectFileUpsert,
    ProjectMemoryCreate,
)
from app.services.project_service import ProjectService

_DISCLAIMER = (
    "Generated modular blueprint and Luau scripts are unverified until manually "
    "imported and tested inside Roblox Studio. Direct Studio sync arrives in Phase 10."
)


class GameBuilderService:
    """Coordinates blueprint generation, RAG citations, validation, optional local AI, and iterative saves."""

    def __init__(
        self,
        settings: Settings,
        db: DatabaseManager,
        inference_service: InferenceService | None = None,
    ) -> None:
        self.settings = settings
        self.db = db
        self.inference_service = inference_service

    @staticmethod
    def list_genres() -> list[GenreTemplateResponse]:
        return list_genre_templates()

    def _gather_knowledge_citations(
        self, req: GameBuildRequest
    ) -> list[KnowledgeCitationResponse]:
        if not self.db.is_ready:
            return []
        kb_svc = KnowledgeService(self.db, self.settings.knowledge_dir)
        query = f"{req.genre} {req.title} {req.core_concept} RemoteEvent DataStore --!strict"
        domains = ["architecture", "services", "datastore", "remotes"]
        if req.include_npcs:
            domains.append("npcs")
        if req.include_ui:
            domains.append("ui")
        rag = kb_svc.build_rag_context(
            query,
            domains=domains,
            limit=4,
            max_chars=1800,
            allow_fallback=True,
        )
        return [
            KnowledgeCitationResponse(
                citation_id=c.citation_id,
                doc_id=c.doc_id,
                chunk_id=c.chunk_id,
                title=c.title,
                domain=c.domain,
                heading=c.heading,
                source_path=c.source_path,
                score=c.score,
            )
            for c in rag.citations
        ]

    async def _maybe_enrich_with_local_ai(
        self, req: GameBuildRequest, project_id: str | None
    ) -> AiEnrichmentResponse:
        if not req.use_ai_enrichment:
            return AiEnrichmentResponse(status="not_requested")

        if self.inference_service is None:
            return AiEnrichmentResponse(
                status="unavailable",
                error_code="inference_service_missing",
                notes="Local inference service is not configured; deterministic blueprint returned cleanly.",
            )

        try:
            result, _ = await self.inference_service.generate(
                mode_id="planner",
                prompt=(
                    f"Suggest 3 concise extra polish ideas and Studio edge cases for a Roblox "
                    f"{req.genre} game titled '{req.title}': {req.core_concept}"
                ),
                messages=None,
                project_id=project_id,
                conversation_id=None,
                model=None,
                temperature=0.25,
                max_tokens=320,
                use_memory=bool(project_id),
                use_rag=True,
                rag_top_k=2,
            )
            return AiEnrichmentResponse(
                status="applied",
                provider=result.provider,
                model=result.model,
                notes=result.content,
            )
        except (
            ProviderUnavailableError,
            ModelNotFoundError,
            ProviderTimeoutError,
            InferenceError,
        ) as exc:
            return AiEnrichmentResponse(
                status="unavailable",
                error_code=exc.code,
                notes=f"Local AI enrichment unavailable ({exc.message}); deterministic blueprint returned cleanly.",
            )

    def _apply_iterative_file_actions(
        self,
        files: list[GeneratedFileResponse],
        *,
        existing_paths: set[str],
        overwrite_existing: bool,
        selected_paths: list[str] | None,
    ) -> list[GeneratedFileResponse]:
        selected_set = set(selected_paths) if selected_paths is not None else None
        updated: list[GeneratedFileResponse] = []
        for f in files:
            if selected_set is not None and f.path not in selected_set:
                action = "kept_existing" if f.path in existing_paths else "planned"
            elif f.path in existing_paths and not overwrite_existing:
                action = "kept_existing"
            elif f.path in existing_paths:
                action = "updated"
            else:
                action = "created"
            updated.append(f.model_copy(update={"action": action}))
        return updated

    async def preview(self, req: GameBuildRequest) -> GameBuildBundleResponse:
        gdd, folder_tree, remotes, ds, files, edges, studio_steps = build_game_bundle(req)
        existing_paths: set[str] = set()
        if req.project_id:
            project_svc = ProjectService(self.db)
            existing_files = project_svc.list_files(req.project_id)
            existing_paths = {ef.path for ef in existing_files}
            files = self._apply_iterative_file_actions(
                files,
                existing_paths=existing_paths,
                overwrite_existing=req.overwrite_existing,
                selected_paths=req.selected_paths,
            )

        validation = validate_generated_files(
            files, remotes=remotes, existing_paths=existing_paths
        )
        citations = self._gather_knowledge_citations(req)
        ai_info = await self._maybe_enrich_with_local_ai(req, req.project_id)
        mode_label = (
            "deterministic_plus_local_ai"
            if ai_info.status == "applied"
            else "deterministic_blueprint"
        )

        return GameBuildBundleResponse(
            title=req.title.strip(),
            genre=req.genre,
            generation_mode=mode_label,
            disclaimer=_DISCLAIMER,
            gdd=gdd,
            folder_tree=folder_tree,
            remotes=remotes,
            datastore=ds,
            files=files,
            dependencies=edges,
            validation=validation,
            studio_instructions=studio_steps,
            knowledge_citations=citations,
            ai_enrichment=ai_info,
            saved_summary=None,
        )

    async def build_and_save(self, req: GameBuildRequest) -> GameBuildBundleResponse:
        project_svc = ProjectService(self.db)
        project_created = False

        if req.project_id:
            project = project_svc.get_project(req.project_id)
        else:
            project = project_svc.create_project(
                ProjectCreate(
                    name=req.title.strip(),
                    description=req.core_concept.strip(),
                    genre=req.genre,
                )
            )
            project_created = True

        existing_files = project_svc.list_files(project.id)
        existing_paths = {ef.path for ef in existing_files}

        gdd, folder_tree, remotes, ds, raw_files, edges, studio_steps = build_game_bundle(req)
        files = self._apply_iterative_file_actions(
            raw_files,
            existing_paths=existing_paths,
            overwrite_existing=req.overwrite_existing,
            selected_paths=req.selected_paths,
        )
        validation = validate_generated_files(
            files, remotes=remotes, existing_paths=existing_paths
        )
        citations = self._gather_knowledge_citations(req)
        ai_info = await self._maybe_enrich_with_local_ai(req, project.id)

        files_created = 0
        files_updated = 0
        files_kept = 0
        for f in files:
            if f.action == "created":
                project_svc.upsert_file(
                    project.id,
                    ProjectFileUpsert(
                        path=f.path,
                        service=f.service,
                        script_type=f.script_type,
                        content=f.content,
                    ),
                )
                files_created += 1
            elif f.action == "updated":
                project_svc.upsert_file(
                    project.id,
                    ProjectFileUpsert(
                        path=f.path,
                        service=f.service,
                        script_type=f.script_type,
                        content=f.content,
                    ),
                )
                files_updated += 1
            elif f.action == "kept_existing":
                files_kept += 1

        # Record concise architectural memory on project creation (or when empty) so Phase 6 modes inherit context.
        memories_created = 0
        existing_memories = project_svc.list_memories(project.id)
        if project_created or not existing_memories:
            seed_memories = [
                (
                    "architecture",
                    f"{gdd.title} Modular Topology",
                    f"Genre={gdd.genre}, Players={gdd.target_players}. Folders: {', '.join(folder_tree)}. Bootstrap via Main.server.luau.",
                ),
                (
                    "security",
                    "Remote Authority Rules",
                    "Remotes: " + ", ".join(f"{r.name} ({r.remote_type})" for r in remotes) + ". Server validates types, cooldowns, and prices.",
                ),
            ]
            if ds.enabled:
                seed_memories.append(
                    (
                        "economy",
                        f"DataStore Schema ({ds.store_name})",
                        f"Fields: {', '.join(field.name for field in ds.fields)}. UpdateAsync with {ds.retry_attempts} retries, BindToClose, {ds.autosave_seconds}s autosave.",
                    )
                )
            for category, title, content in seed_memories:
                project_svc.create_memory(
                    project.id,
                    ProjectMemoryCreate(
                        category=category,  # type: ignore[arg-type]
                        title=title,
                        content=content,
                    ),
                )
                memories_created += 1

        mode_label = (
            "deterministic_plus_local_ai"
            if ai_info.status == "applied"
            else "deterministic_blueprint"
        )
        return GameBuildBundleResponse(
            title=req.title.strip(),
            genre=req.genre,
            generation_mode=mode_label,
            disclaimer=_DISCLAIMER,
            gdd=gdd,
            folder_tree=folder_tree,
            remotes=remotes,
            datastore=ds,
            files=files,
            dependencies=edges,
            validation=validation,
            studio_instructions=studio_steps,
            knowledge_citations=citations,
            ai_enrichment=ai_info,
            saved_summary=SaveSummaryResponse(
                project_id=project.id,
                project_name=project.name,
                project_created=project_created,
                files_created=files_created,
                files_updated=files_updated,
                files_kept_existing=files_kept,
                memories_created=memories_created,
            ),
        )

    def validate_saved_project(self, project_id: str) -> ProjectValidationResponse:
        project_svc = ProjectService(self.db)
        project = project_svc.get_project(project_id)
        files = project_svc.list_files(project.id)
        luau_count = sum(
            1 for f in files if f.path.lower().endswith(".luau") or f.path.lower().endswith(".lua")
        )
        return ProjectValidationResponse(
            project_id=project.id,
            project_name=project.name,
            file_count=len(files),
            luau_file_count=luau_count,
            validation=validate_project_files(files),
        )
