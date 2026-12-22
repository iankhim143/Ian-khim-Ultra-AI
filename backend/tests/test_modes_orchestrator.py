"""Comprehensive tests for Phase 6 specialized AI mode orchestrators, RAG filtering, and memory injection."""

from collections.abc import AsyncIterator
from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.base import InferenceProvider
from app.ai.exceptions import ProviderUnavailableError
from app.ai.modes import AI_MODE_REGISTRY
from app.ai.orchestrator import get_context_budgets, resolve_rag_domains, select_project_memories
from app.ai.service import InferenceService
from app.ai.types import (
    ChatMessage,
    InferenceOptions,
    InferenceResponse,
    ModelInfo,
    ProviderStatus,
    StreamChunk,
)
from app.api.v1.inference import get_inference_service
from app.core.config import Settings
from app.main import create_app
from app.schemas.projects import ProjectMemoryResponse, ProjectResponse

REAL_KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"


class _CaptureProvider(InferenceProvider):
    def __init__(self) -> None:
        self.last_messages: list[ChatMessage] = []
        self.last_options: InferenceOptions | None = None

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
        self.last_messages = list(messages)
        self.last_options = options
        return InferenceResponse(
            content="Orchestrated response",
            model=options.model,
            provider="ollama",
            done_reason="stop",
        )

    async def stream(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> AsyncIterator[StreamChunk]:
        self.last_messages = list(messages)
        self.last_options = options
        yield StreamChunk(delta="Streamed output", model=options.model, provider="ollama")
        yield StreamChunk(done=True, model=options.model, provider="ollama", done_reason="stop")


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
            error_message="Ollama is not running.",
        )

    async def list_models(self) -> list[ModelInfo]:
        return []

    async def generate(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> InferenceResponse:
        raise ProviderUnavailableError("Ollama is not running at http://127.0.0.1:11434.")

    async def stream(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> AsyncIterator[StreamChunk]:
        yield StreamChunk(
            error_code="provider_unavailable",
            error_message="Ollama is not running at http://127.0.0.1:11434.",
            provider="ollama",
        )


def _make_settings(tmp_path: Path, **overrides) -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        data_dir=tmp_path / "data",
        database_path=tmp_path / "data" / "test.db",
        knowledge_dir=REAL_KNOWLEDGE_DIR,
        exports_dir=tmp_path / "exports",
        models_dir=tmp_path / "data" / "models",
        logs_dir=tmp_path / "data" / "logs",
        **overrides,
    )


def test_all_eight_modes_have_distinct_prompts_outputs_and_domains() -> None:
    expected_ids = {
        "builder",
        "coder",
        "debugger",
        "architect",
        "planner",
        "auditor",
        "optimizer",
        "chat",
    }
    assert set(AI_MODE_REGISTRY.keys()) == expected_ids

    prompts = set()
    for mode_id, cfg in AI_MODE_REGISTRY.items():
        assert cfg.output_sections, f"{mode_id} missing output_sections"
        assert cfg.preferred_memory_categories, f"{mode_id} missing preferred_memory_categories"
        assert "Required output structure:" in cfg.system_prompt
        for section in cfg.output_sections:
            assert section in cfg.system_prompt
        assert "Never claim to be a newly trained foundation model" in cfg.system_prompt
        prompts.add(cfg.system_prompt)
        if mode_id != "chat":
            assert len(cfg.rag_domains) >= 2

    # Every mode must have genuinely distinct system instructions.
    assert len(prompts) == 8


def test_resolve_rag_domains_and_hardware_budgets() -> None:
    auditor = AI_MODE_REGISTRY["auditor"]
    chat = AI_MODE_REGISTRY["chat"]

    assert resolve_rag_domains(auditor, use_rag=False) == ((), "disabled")
    assert resolve_rag_domains(auditor, use_rag=True) == (
        ("security", "remotes", "datastore", "architecture"),
        "mode",
    )
    assert resolve_rag_domains(auditor, use_rag=True, explicit_domain="UI") == (
        ("ui",),
        "explicit",
    )
    assert resolve_rag_domains(
        auditor, use_rag=True, explicit_domains=["Physics", "npcs", "physics"]
    ) == (("physics", "npcs"), "explicit")
    assert resolve_rag_domains(chat, use_rag=True) == ((), "all")

    low = get_context_budgets("low_ram_cpu", 2048)
    legacy = get_context_budgets("legacy_cpu", 4096)
    modern = get_context_budgets("modern_cpu", 8192)
    assert low.rag_max_chars < legacy.rag_max_chars < modern.rag_max_chars
    assert low.memory_max_chars < legacy.memory_max_chars < modern.memory_max_chars


def test_project_memory_ranking_prefers_mode_category_and_query_overlap() -> None:
    project = ProjectResponse(
        id="proj-1",
        name="ObbyLegends",
        description="Fast multiplayer obby with cosmetics and checkpoints.",
        genre="Obby",
        status="active",
        created_at="2026-12-22T00:00:00+00:00",
        updated_at="2026-12-22T00:00:00+00:00",
    )
    memories = [
        ProjectMemoryResponse(
            id="m-econ",
            project_id="proj-1",
            category="economy",
            title="Shop Pricing",
            content="Coins earned per checkpoint; never trust client price.",
            created_at="2026-12-22T00:00:00+00:00",
            updated_at="2026-12-22T00:00:00+00:00",
        ),
        ProjectMemoryResponse(
            id="m-sec",
            project_id="proj-1",
            category="security",
            title="Remote Cooldowns",
            content="Enforce 0.5s RemoteEvent cooldown on server for purchases.",
            created_at="2026-12-22T00:00:00+00:00",
            updated_at="2026-12-22T00:00:00+00:00",
        ),
        ProjectMemoryResponse(
            id="m-mech",
            project_id="proj-1",
            category="mechanics",
            title="Double Jump",
            content="Players can double jump once per airborne state.",
            created_at="2026-12-22T00:00:00+00:00",
            updated_at="2026-12-22T00:00:00+00:00",
        ),
    ]

    block, refs = select_project_memories(
        project,
        memories,
        mode=AI_MODE_REGISTRY["auditor"],
        query="Audit purchase RemoteEvent cooldown",
        max_chars=900,
    )
    assert "ObbyLegends" in block
    assert refs[0].memory_id == "m-sec"
    assert refs[0].ref_id == "MEM-1"
    assert len(block) <= 900


def test_modes_api_rag_filtering_project_memory_and_conversation_inheritance(
    tmp_path: Path,
) -> None:
    settings = _make_settings(tmp_path, hardware_profile="low_ram_cpu")
    app = create_app(settings)
    capture = _CaptureProvider()

    with TestClient(app) as client:
        db = app.state.db
        app.dependency_overrides[get_inference_service] = lambda: InferenceService(
            settings=settings,
            db=db,
            provider_factory=lambda *_: capture,
        )

        # Modes endpoint surfaces full Phase 6 orchestrator metadata.
        modes_res = client.get("/api/v1/inference/modes")
        assert modes_res.status_code == 200
        by_id = {m["id"]: m for m in modes_res.json()["modes"]}
        assert len(by_id) == 8
        assert "security" in by_id["auditor"]["rag_domains"]
        assert "performance" in by_id["optimizer"]["rag_domains"]
        assert by_id["builder"]["output_sections"]

        # Create a real project with memories.
        proj = client.post(
            "/api/v1/projects",
            json={
                "name": "DungeonForge",
                "description": "Co-op RPG with server-authoritative combat.",
                "genre": "RPG",
            },
        ).json()
        client.post(
            f"/api/v1/projects/{proj['id']}/memories",
            json={
                "category": "security",
                "title": "Damage Authority",
                "content": "Compute melee damage strictly on the server with range check.",
            },
        )
        client.post(
            f"/api/v1/projects/{proj['id']}/memories",
            json={
                "category": "constraint",
                "title": "Mobile Budget",
                "content": "Keep active workspace parts minimal and pool hit VFX.",
            },
        )

        # Auditor mode automatically filters security/remotes/datastore/architecture & injects memory.
        audit = client.post(
            "/api/v1/inference/generate",
            json={
                "mode": "auditor",
                "project_id": proj["id"],
                "prompt": "Audit my melee combat RemoteEvent for damage exploits",
                "use_rag": True,
                "use_memory": True,
            },
        )
        assert audit.status_code == 200
        body = audit.json()
        assert body["project_id"] == proj["id"]
        assert body["rag_filter_source"] == "mode"
        assert body["rag_domains_used"] == ["security", "remotes", "datastore", "architecture"]
        assert body["memories_used"]
        assert body["memories_used"][0]["category"] == "security"
        assert body["citations"]
        sys_prompt = capture.last_messages[0].content
        assert "Damage Authority" in sys_prompt
        assert "[MEM-1]" in sys_prompt
        assert "[KB-1]" in sys_prompt
        assert "Mode: Auditor" in sys_prompt

        # Explicit use_memory=False suppresses project memory injection.
        no_mem = client.post(
            "/api/v1/inference/generate",
            json={
                "mode": "optimizer",
                "project_id": proj["id"],
                "prompt": "Optimize VFX pooling and GetDescendants loops",
                "use_memory": False,
            },
        )
        assert no_mem.status_code == 200
        nm_body = no_mem.json()
        assert nm_body["memories_used"] == []
        assert nm_body["rag_domains_used"][0] == "performance"
        assert nm_body["citations"][0]["domain"] == "performance"
        assert "[MEM-1]" not in capture.last_messages[0].content

        # Conversation linked to project inherits project_id automatically during SSE streaming.
        conv = client.post(
            "/api/v1/conversations",
            json={"project_id": proj["id"], "mode": "optimizer", "title": "Perf Thread"},
        ).json()
        stream = client.post(
            "/api/v1/inference/stream",
            json={
                "mode": "optimizer",
                "conversation_id": conv["id"],
                "prompt": "How do I reduce VFX memory churn on mobile?",
            },
        )
        assert stream.status_code == 200
        assert f'"project_id": "{proj["id"]}"' in stream.text
        assert '"rag_filter_source": "mode"' in stream.text
        assert '"memories_used":' in stream.text
        assert "MEM-1" in stream.text
        assert "Mobile Budget" in capture.last_messages[0].content

        # Explicit rag_domain overrides mode filtering.
        override = client.post(
            "/api/v1/inference/generate",
            json={
                "mode": "auditor",
                "prompt": "TweenService ResetOnSpawn Scale",
                "rag_domain": "ui",
            },
        )
        assert override.status_code == 200
        ov = override.json()
        assert ov["rag_filter_source"] == "explicit"
        assert ov["rag_domains_used"] == ["ui"]
        assert all(c["domain"] == "ui" for c in ov["citations"])

        # Nonexistent project_id fails cleanly with 404.
        bad_proj = client.post(
            "/api/v1/inference/generate",
            json={"mode": "chat", "project_id": "missing-id", "prompt": "hi"},
        )
        assert bad_proj.status_code == 404
        assert bad_proj.json()["error"]["code"] == "project_not_found"


def test_offline_provider_is_reported_honestly_without_fake_generation(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    app = create_app(settings)

    with TestClient(app) as client:
        db = app.state.db
        app.dependency_overrides[get_inference_service] = lambda: InferenceService(
            settings=settings,
            db=db,
            provider_factory=lambda *_: _OfflineProvider(),
        )

        gen = client.post(
            "/api/v1/inference/generate",
            json={"mode": "builder", "prompt": "Build a round system"},
        )
        assert gen.status_code == 503
        assert gen.json()["error"]["code"] == "provider_unavailable"

        stream = client.post(
            "/api/v1/inference/stream",
            json={"mode": "builder", "prompt": "Build a round system"},
        )
        assert stream.status_code == 200
        assert "event: error" in stream.text
        assert "provider_unavailable" in stream.text
