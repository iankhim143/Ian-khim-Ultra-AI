"""REST and SSE streaming endpoints for provider-independent local AI inference."""

from collections.abc import AsyncIterator
import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.ai.hardware import HardwareProfile
from app.ai.orchestrator import MemoryReference
from app.ai.service import InferenceService
from app.ai.types import ChatMessage, ModelInfo
from app.core.config import Settings, get_settings
from app.db.connection import DatabaseManager
from app.db.dependencies import get_db
from app.knowledge.service import KnowledgeCitation
from app.schemas.inference import (
    AiModeResponse,
    AiModesResponse,
    GenerateRequest,
    GenerateResponse,
    HardwareProfileResponse,
    HardwareProfilesResponse,
    HostMemoryResponse,
    InferenceStatusResponse,
    MemoryReferenceResponse,
    ModelInfoResponse,
    ModelsListResponse,
)
from app.schemas.knowledge import KnowledgeCitationResponse

router = APIRouter(prefix="/inference", tags=["inference"])


def get_inference_service(
    settings: Settings = Depends(get_settings),
    db: DatabaseManager = Depends(get_db),
) -> InferenceService:
    """FastAPI dependency returning an InferenceService instance."""
    return InferenceService(settings=settings, db=db)


def _to_profile_schema(profile: HardwareProfile) -> HardwareProfileResponse:
    return HardwareProfileResponse(
        id=profile.id,
        label=profile.label,
        description=profile.description,
        device=profile.device,
        default_threads=profile.default_threads,
        default_context_length=profile.default_context_length,
        max_context_length=profile.max_context_length,
        default_max_tokens=profile.default_max_tokens,
        max_output_tokens=profile.max_output_tokens,
        default_gpu_layers=profile.default_gpu_layers,
        recommended_model_range=profile.recommended_model_range,
        recommended_examples=list(profile.recommended_examples),
        estimated_ram_budget_gb=profile.estimated_ram_budget_gb,
        avx2_assumed=profile.avx2_assumed,
    )


def _to_model_schema(model: ModelInfo) -> ModelInfoResponse:
    return ModelInfoResponse(
        name=model.name,
        provider=model.provider,
        size_bytes=model.size_bytes,
        parameter_size=model.parameter_size,
        quantization=model.quantization,
        family=model.family,
        modified_at=model.modified_at,
    )


def _format_sse(event: str, payload: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


@router.get("/status", response_model=InferenceStatusResponse)
async def get_inference_status(
    svc: InferenceService = Depends(get_inference_service),
) -> InferenceStatusResponse:
    cfg, status, (total_gb, avail_gb) = await svc.get_status()
    return InferenceStatusResponse(
        provider=status.provider,
        base_url=status.base_url,
        available=status.available,
        configured_model=status.configured_model,
        model_available=status.model_available,
        latency_ms=status.latency_ms,
        error_code=status.error_code,
        error_message=status.error_message,
        hardware_profile=_to_profile_schema(cfg.hardware_profile),
        effective_threads=cfg.threads,
        effective_context_length=cfg.context_length,
        effective_max_tokens=cfg.max_tokens,
        effective_gpu_layers=cfg.gpu_layers,
        host_memory=HostMemoryResponse(total_gb=total_gb, available_gb=avail_gb),
        models=[_to_model_schema(m) for m in status.models],
    )


@router.get("/models", response_model=ModelsListResponse)
async def list_inference_models(
    svc: InferenceService = Depends(get_inference_service),
) -> ModelsListResponse:
    cfg, models = await svc.list_models()
    base_url = cfg.ollama_base_url if cfg.provider == "ollama" else cfg.llamacpp_base_url
    return ModelsListResponse(
        provider=cfg.provider,
        base_url=base_url,
        models=[_to_model_schema(m) for m in models],
    )


@router.get("/profiles", response_model=HardwareProfilesResponse)
def list_hardware_profiles(
    svc: InferenceService = Depends(get_inference_service),
) -> HardwareProfilesResponse:
    cfg, profiles, (total_gb, avail_gb) = svc.list_profiles()
    return HardwareProfilesResponse(
        active_profile_id=cfg.hardware_profile.id,
        host_memory=HostMemoryResponse(total_gb=total_gb, available_gb=avail_gb),
        profiles=[_to_profile_schema(p) for p in profiles],
    )


@router.get("/modes", response_model=AiModesResponse)
def list_ai_modes(
    svc: InferenceService = Depends(get_inference_service),
) -> AiModesResponse:
    return AiModesResponse(
        modes=[
            AiModeResponse(
                id=m.id,  # type: ignore[arg-type]
                name=m.name,
                focus=m.focus,
                outputs=m.outputs,
                default_temperature=m.default_temperature,
                rag_domains=list(m.rag_domains),
                preferred_memory_categories=list(m.preferred_memory_categories),
                output_sections=list(m.output_sections),
                rag_top_k_default=m.rag_top_k_default,
            )
            for m in svc.list_modes()
        ]
    )


def _to_citation_schema(citation: KnowledgeCitation) -> KnowledgeCitationResponse:
    return KnowledgeCitationResponse(
        citation_id=citation.citation_id,
        doc_id=citation.doc_id,
        chunk_id=citation.chunk_id,
        title=citation.title,
        domain=citation.domain,
        heading=citation.heading,
        source_path=citation.source_path,
        score=citation.score,
    )


def _to_memory_schema(ref: MemoryReference) -> MemoryReferenceResponse:
    return MemoryReferenceResponse(
        ref_id=ref.ref_id,
        memory_id=ref.memory_id,
        project_id=ref.project_id,
        category=ref.category,
        title=ref.title,
        relevance_score=ref.relevance_score,
    )


@router.post("/generate", response_model=GenerateResponse)
async def generate_completion(
    payload: GenerateRequest,
    svc: InferenceService = Depends(get_inference_service),
) -> GenerateResponse:
    messages = (
        [ChatMessage(role=m.role, content=m.content) for m in payload.messages]
        if payload.messages
        else None
    )
    result, orchestrated = await svc.generate(
        mode_id=payload.mode,
        prompt=payload.prompt,
        messages=messages,
        project_id=payload.project_id,
        conversation_id=payload.conversation_id,
        model=payload.model,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        use_memory=payload.use_memory,
        use_rag=payload.use_rag,
        rag_top_k=payload.rag_top_k,
        rag_domain=payload.rag_domain,
        rag_domains=payload.rag_domains,
    )
    return GenerateResponse(
        content=result.content,
        model=result.model,
        provider=result.provider,
        mode=payload.mode,
        project_id=orchestrated.project_id,
        done_reason=result.done_reason,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        duration_ms=result.duration_ms,
        verified=result.verified,
        rag_domains_used=orchestrated.rag_domains_used,
        rag_filter_source=orchestrated.rag_filter_source,
        citations=[_to_citation_schema(c) for c in orchestrated.citations],
        memories_used=[_to_memory_schema(m) for m in orchestrated.memories_used],
    )


@router.post("/stream")
async def stream_completion(
    payload: GenerateRequest,
    svc: InferenceService = Depends(get_inference_service),
) -> StreamingResponse:
    messages = (
        [ChatMessage(role=m.role, content=m.content) for m in payload.messages]
        if payload.messages
        else None
    )
    options, orchestrated, chunk_iter = await svc.stream(
        mode_id=payload.mode,
        prompt=payload.prompt,
        messages=messages,
        project_id=payload.project_id,
        conversation_id=payload.conversation_id,
        model=payload.model,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        use_memory=payload.use_memory,
        use_rag=payload.use_rag,
        rag_top_k=payload.rag_top_k,
        rag_domain=payload.rag_domain,
        rag_domains=payload.rag_domains,
    )

    async def event_stream() -> AsyncIterator[str]:
        yield _format_sse(
            "meta",
            {
                "model": options.model,
                "mode": orchestrated.mode.id,
                "project_id": orchestrated.project_id,
                "context_length": options.context_length,
                "max_tokens": options.max_tokens,
                "verified": False,
                "rag_domains_used": orchestrated.rag_domains_used,
                "rag_filter_source": orchestrated.rag_filter_source,
                "citations": [_to_citation_schema(c).model_dump() for c in orchestrated.citations],
                "memories_used": [
                    _to_memory_schema(m).model_dump() for m in orchestrated.memories_used
                ],
            },
        )
        async for chunk in chunk_iter:
            if chunk.error_code:
                yield _format_sse(
                    "error",
                    {
                        "code": chunk.error_code,
                        "message": chunk.error_message or "Local inference failed.",
                    },
                )
                return
            if chunk.delta:
                yield _format_sse("token", {"delta": chunk.delta})
            if chunk.done:
                yield _format_sse(
                    "done",
                    {
                        "model": chunk.model or options.model,
                        "provider": chunk.provider,
                        "done_reason": chunk.done_reason,
                        "prompt_tokens": chunk.prompt_tokens,
                        "completion_tokens": chunk.completion_tokens,
                        "verified": False,
                    },
                )
                return

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
