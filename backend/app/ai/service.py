"""Orchestration service for hardware-aware, provider-independent local inference."""

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import urlparse

from app.ai.base import InferenceProvider
from app.ai.hardware import (
    HARDWARE_PROFILES,
    HardwareProfile,
    detect_host_memory_gb,
    get_hardware_profile,
)
from app.ai.modes import AI_MODE_REGISTRY
from app.ai.orchestrator import ModeOrchestrator, OrchestratedPrompt
from app.ai.registry import create_inference_provider
from app.ai.types import (
    ChatMessage,
    InferenceOptions,
    InferenceResponse,
    ModelInfo,
    ProviderStatus,
    StreamChunk,
)
from app.core.config import Settings
from app.core.exceptions import ValidationDomainError
from app.db.connection import DatabaseManager
from app.schemas.conversations import MessageCreate
from app.services.conversation_service import ConversationService
from app.services.settings_service import SettingsService

ProviderFactory = Callable[[str, str, str], InferenceProvider]


@dataclass(frozen=True)
class EffectiveInferenceConfig:
    """Merged .env defaults + validated SQLite preference overrides."""

    provider: str
    default_model: str
    ollama_base_url: str
    llamacpp_base_url: str
    hardware_profile: HardwareProfile
    threads: int
    context_length: int
    max_tokens: int
    gpu_layers: int
    timeout_seconds: float
    keep_alive: str


def _parse_int_override(
    raw: str | None, fallback: int, *, minimum: int, maximum: int
) -> int:
    if raw is None or not raw.strip():
        return fallback
    try:
        parsed = int(raw.strip())
    except ValueError:
        return fallback
    return max(minimum, min(maximum, parsed))


def _validate_http_url(raw_url: str, label: str) -> str:
    cleaned = raw_url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationDomainError(
            f"{label} must be a valid http:// or https:// URL."
        )
    return cleaned


class InferenceService:
    """Resolves hardware-safe config, checks providers, and executes local inference."""

    def __init__(
        self,
        settings: Settings,
        db: DatabaseManager,
        provider_factory: ProviderFactory | None = None,
    ) -> None:
        self.settings = settings
        self.db = db
        self._provider_factory = provider_factory or self._default_factory

    def _resolve_models_dir(self) -> Path:
        if self.db.is_ready:
            saved = SettingsService(self.db).get_all()
            custom_dir = saved.get("gguf_models_dir", "").strip()
            if custom_dir:
                return Path(custom_dir)
        return self.settings.models_dir

    def _default_factory(
        self,
        provider_name: str,
        ollama_base_url: str,
        llamacpp_base_url: str,
    ) -> InferenceProvider:
        return create_inference_provider(
            provider_name,
            ollama_base_url=ollama_base_url,
            llamacpp_base_url=llamacpp_base_url,
            models_dir=self._resolve_models_dir(),
        )

    def resolve_config(self) -> EffectiveInferenceConfig:
        """Merge .env defaults with safe SQLite settings overrides."""
        saved = SettingsService(self.db).get_all() if self.db.is_ready else {}

        provider_raw = saved.get("inference_provider", self.settings.inference_provider).strip().lower()
        provider = provider_raw if provider_raw in ("ollama", "llamacpp") else self.settings.inference_provider

        profile_raw = saved.get("hardware_profile", self.settings.hardware_profile).strip().lower()
        profile = get_hardware_profile(profile_raw)

        default_model = (
            saved.get("default_model", "").strip() or self.settings.default_model
        )

        ollama_url_raw = saved.get("ollama_base_url", "").strip() or self.settings.ollama_base_url
        ollama_url = _validate_http_url(ollama_url_raw, "ollama_base_url")

        llamacpp_url_raw = saved.get("llamacpp_base_url", "").strip() or self.settings.llamacpp_base_url
        llamacpp_url = _validate_http_url(llamacpp_url_raw, "llamacpp_base_url")

        base_threads = (
            self.settings.inference_threads
            if profile.id == "custom"
            else profile.default_threads
        )
        base_ctx = (
            self.settings.inference_context_length
            if profile.id == "custom"
            else profile.default_context_length
        )
        base_max_tokens = (
            self.settings.inference_max_tokens
            if profile.id == "custom"
            else profile.default_max_tokens
        )
        base_gpu = (
            self.settings.inference_gpu_layers
            if profile.id == "custom"
            else profile.default_gpu_layers
        )

        threads = _parse_int_override(
            saved.get("inference_threads"), base_threads, minimum=1, maximum=64
        )
        context_length = _parse_int_override(
            saved.get("inference_context_length"),
            base_ctx,
            minimum=512,
            maximum=profile.max_context_length,
        )
        max_tokens = _parse_int_override(
            saved.get("inference_max_tokens"),
            base_max_tokens,
            minimum=64,
            maximum=profile.max_output_tokens,
        )
        gpu_layers = _parse_int_override(
            saved.get("inference_gpu_layers"),
            base_gpu,
            minimum=0,
            maximum=128,
        )

        return EffectiveInferenceConfig(
            provider=provider,
            default_model=default_model,
            ollama_base_url=ollama_url,
            llamacpp_base_url=llamacpp_url,
            hardware_profile=profile,
            threads=threads,
            context_length=context_length,
            max_tokens=max_tokens,
            gpu_layers=gpu_layers,
            timeout_seconds=float(self.settings.inference_timeout_seconds),
            keep_alive=self.settings.ollama_keep_alive,
        )

    def resolve_for_mode(
        self, cfg: EffectiveInferenceConfig, mode_id: str | None
    ) -> EffectiveInferenceConfig:
        """Apply persisted per-mode provider/model overrides when configured."""
        if not mode_id or not self.db.is_ready:
            return cfg
        normalized_mode = mode_id.strip().lower()
        if normalized_mode not in AI_MODE_REGISTRY:
            return cfg
        saved = SettingsService(self.db).get_all()
        prov_raw = saved.get(f"mode_model_{normalized_mode}_provider", "").strip().lower()
        model_raw = saved.get(f"mode_model_{normalized_mode}_model", "").strip()
        next_provider = prov_raw if prov_raw in ("ollama", "llamacpp") else cfg.provider
        next_model = model_raw or cfg.default_model
        if next_provider == cfg.provider and next_model == cfg.default_model:
            return cfg
        return replace(cfg, provider=next_provider, default_model=next_model)

    def _get_provider(self, cfg: EffectiveInferenceConfig) -> InferenceProvider:
        return self._provider_factory(
            cfg.provider, cfg.ollama_base_url, cfg.llamacpp_base_url
        )

    async def get_status(self) -> tuple[EffectiveInferenceConfig, ProviderStatus, tuple[float | None, float | None]]:
        cfg = self.resolve_config()
        provider = self._get_provider(cfg)
        status = await provider.health_check(cfg.default_model)
        memory_gb = detect_host_memory_gb()
        return cfg, status, memory_gb

    async def list_models(self) -> tuple[EffectiveInferenceConfig, list[ModelInfo]]:
        cfg = self.resolve_config()
        provider = self._get_provider(cfg)
        models = await provider.list_models()
        return cfg, models

    def list_profiles(self) -> tuple[EffectiveInferenceConfig, list[HardwareProfile], tuple[float | None, float | None]]:
        cfg = self.resolve_config()
        return cfg, list(HARDWARE_PROFILES.values()), detect_host_memory_gb()

    @staticmethod
    def list_modes():
        return list(AI_MODE_REGISTRY.values())

    def _build_messages_and_options(
        self,
        cfg: EffectiveInferenceConfig,
        *,
        mode_id: str | None,
        prompt: str | None,
        messages: list[ChatMessage] | None,
        project_id: str | None,
        conversation_id: str | None,
        model: str | None,
        temperature: float | None,
        max_tokens: int | None,
        use_memory: bool = True,
        use_rag: bool = True,
        rag_top_k: int | None = None,
        rag_domain: str | None = None,
        rag_domains: list[str] | None = None,
    ) -> tuple[OrchestratedPrompt, InferenceOptions]:
        chosen_model = (model or "").strip() or cfg.default_model
        if not chosen_model:
            raise ValidationDomainError("No model name is configured.")

        effective_project_id = (project_id or "").strip() or None
        history_messages: list[ChatMessage] = []
        if conversation_id:
            conv_svc = ConversationService(self.db)
            detail = conv_svc.get_conversation(conversation_id)
            if effective_project_id is None and detail.project_id:
                effective_project_id = detail.project_id
            for msg in detail.messages:
                if msg.role in ("user", "assistant"):
                    history_messages.append(ChatMessage(role=msg.role, content=msg.content))

        input_messages: list[ChatMessage] = []
        if messages:
            for msg in messages:
                if msg.role != "system":
                    input_messages.append(msg)
        elif prompt and prompt.strip():
            input_messages.append(ChatMessage(role="user", content=prompt.strip()))
        else:
            raise ValidationDomainError("Provide a non-empty prompt or messages list.")

        orchestrator = ModeOrchestrator(self.db, self.settings.knowledge_dir)
        orchestrated = orchestrator.assemble(
            mode_id=mode_id,
            input_messages=input_messages,
            history_messages=history_messages,
            profile_id=cfg.hardware_profile.id,
            context_length=cfg.context_length,
            project_id=effective_project_id,
            use_memory=use_memory,
            use_rag=use_rag,
            rag_top_k=rag_top_k,
            rag_domain=rag_domain,
            rag_domains=rag_domains,
        )

        # Ensure safe upper caps defined by active hardware profile.
        effective_max_tokens = min(
            max_tokens if max_tokens is not None else cfg.max_tokens,
            cfg.hardware_profile.max_output_tokens,
        )
        effective_temp = (
            temperature if temperature is not None else orchestrated.mode.default_temperature
        )

        options = InferenceOptions(
            model=chosen_model,
            temperature=effective_temp,
            max_tokens=effective_max_tokens,
            context_length=cfg.context_length,
            threads=cfg.threads,
            gpu_layers=cfg.gpu_layers,
            timeout_seconds=cfg.timeout_seconds,
            keep_alive=cfg.keep_alive,
        )
        return orchestrated, options

    async def generate(
        self,
        *,
        mode_id: str | None,
        prompt: str | None,
        messages: list[ChatMessage] | None,
        project_id: str | None = None,
        conversation_id: str | None,
        model: str | None,
        temperature: float | None,
        max_tokens: int | None,
        use_memory: bool = True,
        use_rag: bool = True,
        rag_top_k: int | None = None,
        rag_domain: str | None = None,
        rag_domains: list[str] | None = None,
    ) -> tuple[InferenceResponse, OrchestratedPrompt]:
        cfg = self.resolve_for_mode(self.resolve_config(), mode_id)
        orchestrated, options = self._build_messages_and_options(
            cfg,
            mode_id=mode_id,
            prompt=prompt,
            messages=messages,
            project_id=project_id,
            conversation_id=conversation_id,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            use_memory=use_memory,
            use_rag=use_rag,
            rag_top_k=rag_top_k,
            rag_domain=rag_domain,
            rag_domains=rag_domains,
        )

        provider = self._get_provider(cfg)
        result = await provider.generate(orchestrated.messages, options)

        if conversation_id:
            conv_svc = ConversationService(self.db)
            user_text = (prompt or "").strip() or (
                messages[-1].content if messages else ""
            )
            if user_text:
                conv_svc.add_message(
                    conversation_id, MessageCreate(role="user", content=user_text)
                )
            if result.content:
                conv_svc.add_message(
                    conversation_id,
                    MessageCreate(
                        role="assistant",
                        content=result.content,
                        model_name=result.model,
                    ),
                )

        return result, orchestrated

    async def stream(
        self,
        *,
        mode_id: str | None,
        prompt: str | None,
        messages: list[ChatMessage] | None,
        project_id: str | None = None,
        conversation_id: str | None,
        model: str | None,
        temperature: float | None,
        max_tokens: int | None,
        use_memory: bool = True,
        use_rag: bool = True,
        rag_top_k: int | None = None,
        rag_domain: str | None = None,
        rag_domains: list[str] | None = None,
    ) -> tuple[InferenceOptions, OrchestratedPrompt, AsyncIterator[StreamChunk]]:
        cfg = self.resolve_for_mode(self.resolve_config(), mode_id)
        orchestrated, options = self._build_messages_and_options(
            cfg,
            mode_id=mode_id,
            prompt=prompt,
            messages=messages,
            project_id=project_id,
            conversation_id=conversation_id,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            use_memory=use_memory,
            use_rag=use_rag,
            rag_top_k=rag_top_k,
            rag_domain=rag_domain,
            rag_domains=rag_domains,
        )
        provider = self._get_provider(cfg)

        async def _iter_and_persist() -> AsyncIterator[StreamChunk]:
            collected: list[str] = []
            had_error = False
            async for chunk in provider.stream(orchestrated.messages, options):
                if chunk.delta:
                    collected.append(chunk.delta)
                if chunk.error_code:
                    had_error = True
                yield chunk

            if conversation_id and not had_error:
                conv_svc = ConversationService(self.db)
                user_text = (prompt or "").strip() or (
                    messages[-1].content if messages else ""
                )
                if user_text:
                    conv_svc.add_message(
                        conversation_id, MessageCreate(role="user", content=user_text)
                    )
                full_reply = "".join(collected)
                if full_reply:
                    conv_svc.add_message(
                        conversation_id,
                        MessageCreate(
                            role="assistant",
                            content=full_reply,
                            model_name=options.model,
                        ),
                    )

        return options, orchestrated, _iter_and_persist()
