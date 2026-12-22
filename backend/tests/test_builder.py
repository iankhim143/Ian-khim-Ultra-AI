"""Comprehensive tests for Phase 7 modular Roblox Game Builder."""

from collections.abc import AsyncIterator
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.ai.base import InferenceProvider
from app.ai.exceptions import ProviderUnavailableError
from app.ai.service import InferenceService
from app.ai.types import (
    ChatMessage,
    InferenceOptions,
    InferenceResponse,
    ModelInfo,
    ProviderStatus,
    StreamChunk,
)
from app.api.v1.builder import get_game_builder_service
from app.api.v1.inference import get_inference_service
from app.builder.generator import GENRE_TEMPLATES, build_game_bundle
from app.builder.service import GameBuilderService
from app.builder.validator import validate_generated_files
from app.core.config import Settings
from app.main import create_app
from app.schemas.builder import GameBuildRequest, GeneratedFileResponse, RemoteSpecResponse

REAL_KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"


class _OfflineProvider(InferenceProvider):
    @property
    def name(self) -> str:
        return "ollama"

    async def health_check(self, configured_model: str) -> ProviderStatus:
        return ProviderStatus(
            provider="ollama",
            available=False,
            base_url="http://127.0.0.1:11434",
            configured_model=configured_model,
            model_available=False,
            error_code="provider_unavailable",
            error_message="Ollama offline.",
        )

    async def list_models(self) -> list[ModelInfo]:
        return []

    async def generate(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> InferenceResponse:
        raise ProviderUnavailableError("Ollama is offline.")

    async def stream(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> AsyncIterator[StreamChunk]:
        yield StreamChunk(error_code="provider_unavailable", error_message="Ollama offline.")


class _PolishProvider(InferenceProvider):
    @property
    def name(self) -> str:
        return "ollama"

    async def health_check(self, configured_model: str) -> ProviderStatus:
        return ProviderStatus(
            provider="ollama",
            available=True,
            base_url="http://127.0.0.1:11434",
            configured_model=configured_model,
            model_available=True,
        )

    async def list_models(self) -> list[ModelInfo]:
        return [ModelInfo(name="qwen2.5-coder:1.5b", provider="ollama")]

    async def generate(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> InferenceResponse:
        return InferenceResponse(
            content="1. Add checkpoint sound feedback. 2. Test late-joiner sync.",
            model=options.model,
            provider="ollama",
            done_reason="stop",
        )

    async def stream(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> AsyncIterator[StreamChunk]:
        yield StreamChunk(done=True, model=options.model, provider="ollama")


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        data_dir=tmp_path / "data",
        database_path=tmp_path / "data" / "test.db",
        knowledge_dir=REAL_KNOWLEDGE_DIR,
        exports_dir=tmp_path / "exports",
        models_dir=tmp_path / "data" / "models",
        logs_dir=tmp_path / "data" / "logs",
    )


@pytest.mark.parametrize("genre", list(GENRE_TEMPLATES.keys()))
def test_all_genre_blueprints_generate_valid_modular_games(genre: str) -> None:
    req = GameBuildRequest(
        title=f"Test {genre.title()} Game",
        genre=genre,  # type: ignore[arg-type]
        core_concept=f"A polished multiplayer {genre} experience with rewards.",
        include_datastore=True,
        include_ui=True,
        include_npcs=(genre == "survival"),
        monetization_enabled=True,
    )
    gdd, folder_tree, remotes, ds, files, edges, studio_steps = build_game_bundle(req)
    assert gdd.title == req.title
    assert len(gdd.core_loop) >= 3
    assert len(remotes) >= 3
    assert ds.enabled is True
    assert len(files) >= 12
    assert edges
    assert studio_steps
    assert "ServerScriptService/Services" in folder_tree
    assert "ReplicatedStorage/Shared" in folder_tree
    assert "StarterPlayer/StarterPlayerScripts/Controllers" in folder_tree
    assert "docs" in folder_tree
    assert all(f.verification_status == "generated_unverified" for f in files)

    # Validate zero errors and zero warnings across every generated genre!
    report = validate_generated_files(files, remotes=remotes)
    assert report.valid is True, f"{genre} errors: {report.issues}"
    assert report.error_count == 0
    assert report.warning_count == 0


def test_datastore_disabled_and_npcs_enabled_emit_clean_modules() -> None:
    req = GameBuildRequest(
        title="NoDS Survival",
        genre="survival",
        core_concept="In-memory wave survival test with NPC pathfinding.",
        include_datastore=False,
        include_ui=False,
        include_npcs=True,
    )
    _, _, remotes, ds, files, _, _ = build_game_bundle(req)
    paths = {f.path: f for f in files}
    assert ds.enabled is False
    assert "ServerScriptService/DataStore/DataService.luau" not in paths
    assert "StarterGui/Controllers/HUDController.client.luau" not in paths
    assert "ServerScriptService/Services/NpcService.luau" in paths
    assert "PathfindingService" in paths["ServerScriptService/Services/NpcService.luau"].content
    assert "InitPlayer" in paths["ServerScriptService/Services/EconomyService.luau"].content
    assert "EconomyService.InitPlayer(player)" in paths["ServerScriptService/Main.server.luau"].content
    assert validate_generated_files(files, remotes=remotes).valid is True


def test_validator_catches_placement_security_cycle_and_deprecated_issues() -> None:
    bad_files = [
        GeneratedFileResponse(
            path="StarterGui/BadServer.server.luau",
            service="StarterGui",
            script_type="Script",
            role="bad",
            content='local ds = game:GetService("DataStoreService")\nwait(1)\n',
            line_count=2,
            depends_on=["ReplicatedStorage/Missing.luau"],
        ),
        GeneratedFileResponse(
            path="ServerScriptService/BadClient.client.luau",
            service="ServerScriptService",
            script_type="LocalScript",
            role="bad",
            content="remote:InvokeClient(p)\nstore:SetAsync('k', 1)\n",
            line_count=2,
            depends_on=["ReplicatedStorage/CycleA.luau"],
        ),
        GeneratedFileResponse(
            path="ReplicatedStorage/CycleA.luau",
            service="ReplicatedStorage",
            script_type="ModuleScript",
            role="cycle",
            content="--!strict\nreturn {}",
            line_count=2,
            depends_on=["ServerScriptService/BadClient.client.luau"],
        ),
    ]
    remotes = [
        RemoteSpecResponse(
            name="UnregisteredRemote",
            remote_type="RemoteEvent",
            direction="client_to_server",
            payload_schema="()",
            validation_rules=[],
            cooldown_seconds=0.5,
        )
    ]

    report = validate_generated_files(bad_files, remotes=remotes)
    codes = {i.code for i in report.issues}
    assert report.valid is False
    assert "invalid_script_placement" in codes
    assert "client_datastore_access" in codes
    assert "missing_strict_pragma" in codes
    assert "deprecated_task_api" in codes
    assert "unsafe_invoke_client" in codes
    assert "prefer_update_async" in codes
    assert "missing_dependency" in codes
    assert "circular_dependency" in codes
    assert "missing_remote_registry" in codes


def test_builder_api_preview_save_iterative_updates_and_validation(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    app = create_app(settings)

    with TestClient(app) as client:
        db = app.state.db
        offline_svc = InferenceService(
            settings=settings, db=db, provider_factory=lambda *_: _OfflineProvider()
        )
        app.dependency_overrides[get_inference_service] = lambda: offline_svc
        app.dependency_overrides[get_game_builder_service] = lambda: GameBuilderService(
            settings=settings, db=db, inference_service=offline_svc
        )

        # 1. Genres endpoint
        genres_res = client.get("/api/v1/builder/genres")
        assert genres_res.status_code == 200
        assert len(genres_res.json()) == 7

        # 2. Preview does not create a project, returns FTS5 citations & honest offline AI status
        preview = client.post(
            "/api/v1/builder/preview",
            json={
                "title": "Skyline Obby",
                "genre": "obby",
                "core_concept": "Checkpoint obby with coins, trails, and DataStore saves.",
                "use_ai_enrichment": True,
            },
        )
        assert preview.status_code == 200
        pv = preview.json()
        assert pv["saved_summary"] is None
        assert pv["verification_status"] == "generated_unverified"
        assert pv["generation_mode"] == "deterministic_blueprint"
        assert pv["ai_enrichment"]["status"] == "unavailable"
        assert pv["knowledge_citations"]
        assert client.get("/api/v1/projects").json() == []

        # 3. Generate & save creates project + modular files + seeded memories
        gen = client.post(
            "/api/v1/builder/generate",
            json={
                "title": "Skyline Obby",
                "genre": "obby",
                "core_concept": "Checkpoint obby with coins and cosmetic trails.",
                "include_npcs": False,
            },
        )
        assert gen.status_code == 200
        summary = gen.json()["saved_summary"]
        project_id = summary["project_id"]
        assert summary["project_created"] is True
        assert summary["files_created"] >= 12
        assert summary["files_kept_existing"] == 0
        assert summary["memories_created"] == 3

        # 4. Customize one existing file, then run iterative update adding NPCs (overwrite_existing=False)
        custom_path = "ServerScriptService/Services/GameplayService.luau"
        custom_code = "--!strict\n-- CUSTOM HAND EDIT\nreturn { Custom = true }\n"
        put_res = client.put(
            f"/api/v1/projects/{project_id}/files",
            json={
                "path": custom_path,
                "service": "ServerScriptService",
                "script_type": "ModuleScript",
                "content": custom_code,
            },
        )
        assert put_res.status_code == 200

        iterative = client.post(
            "/api/v1/builder/generate",
            json={
                "title": "Skyline Obby",
                "genre": "obby",
                "core_concept": "Checkpoint obby with coins, trails, and patrolling NPC hazards.",
                "include_npcs": True,
                "project_id": project_id,
                "overwrite_existing": False,
            },
        )
        assert iterative.status_code == 200
        it_sum = iterative.json()["saved_summary"]
        assert it_sum["project_created"] is False
        assert it_sum["files_created"] == 1  # only NpcService.luau created!
        assert it_sum["files_updated"] == 0
        assert it_sum["files_kept_existing"] >= 12

        saved_files = {f["path"]: f for f in client.get(f"/api/v1/projects/{project_id}/files").json()}
        assert saved_files[custom_path]["content"] == custom_code
        assert "ServerScriptService/Services/NpcService.luau" in saved_files

        # 5. Selective regeneration updates only the selected path
        selective = client.post(
            "/api/v1/builder/generate",
            json={
                "title": "Skyline Obby",
                "genre": "obby",
                "core_concept": "Updated GDD only.",
                "project_id": project_id,
                "overwrite_existing": True,
                "selected_paths": ["docs/GAME_DESIGN.md"],
            },
        )
        assert selective.status_code == 200
        sel_sum = selective.json()["saved_summary"]
        assert sel_sum["files_updated"] == 1
        assert sel_sum["files_created"] == 0
        files_after = {f["path"]: f for f in client.get(f"/api/v1/projects/{project_id}/files").json()}
        assert files_after[custom_path]["content"] == custom_code
        assert "Updated GDD only." in files_after["docs/GAME_DESIGN.md"]["content"]

        # 6. Saved project validation endpoint works cleanly
        val = client.post(f"/api/v1/builder/projects/{project_id}/validate")
        assert val.status_code == 200
        assert val.json()["validation"]["valid"] is True
        assert val.json()["verification_status"] == "unverified_in_studio"

        # Missing project returns clean 404
        assert client.post("/api/v1/builder/projects/missing/validate").status_code == 404


def test_builder_optional_ai_enrichment_applies_when_provider_online(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    app = create_app(settings)

    with TestClient(app) as client:
        db = app.state.db
        online_svc = InferenceService(
            settings=settings, db=db, provider_factory=lambda *_: _PolishProvider()
        )
        app.dependency_overrides[get_game_builder_service] = lambda: GameBuilderService(
            settings=settings, db=db, inference_service=online_svc
        )

        res = client.post(
            "/api/v1/builder/preview",
            json={
                "title": "Neon Arena",
                "genre": "arena",
                "core_concept": "Fast round-based multiplayer laser tag arena.",
                "use_ai_enrichment": True,
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["generation_mode"] == "deterministic_plus_local_ai"
        assert body["ai_enrichment"]["status"] == "applied"
        assert "checkpoint sound feedback" in body["ai_enrichment"]["notes"].lower()
