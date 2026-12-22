"""Specialized AI mode orchestrator combining mode rules, RAG filtering, and project memory."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from app.ai.modes import AiModeConfig, get_ai_mode
from app.ai.types import ChatMessage
from app.db.connection import DatabaseManager
from app.knowledge.query import extract_query_terms
from app.knowledge.service import KnowledgeCitation, KnowledgeService
from app.schemas.projects import ProjectMemoryResponse, ProjectResponse
from app.services.project_service import ProjectService

RagFilterSource = Literal["explicit", "mode", "all", "disabled"]


@dataclass(frozen=True)
class ContextBudgets:
    """Hardware-aware character budgets preventing context bloat on modest CPUs."""

    rag_max_chars: int
    memory_max_chars: int


@dataclass(frozen=True)
class MemoryReference:
    """Compact citation metadata for a project memory entry injected into a prompt."""

    ref_id: str
    memory_id: str
    project_id: str
    category: str
    title: str
    relevance_score: int


@dataclass(frozen=True)
class OrchestratedPrompt:
    """Final assembled prompt bundle produced by ModeOrchestrator."""

    mode: AiModeConfig
    messages: list[ChatMessage]
    project_id: str | None = None
    rag_domains_used: list[str] = field(default_factory=list)
    rag_filter_source: RagFilterSource = "disabled"
    citations: list[KnowledgeCitation] = field(default_factory=list)
    memories_used: list[MemoryReference] = field(default_factory=list)


def get_context_budgets(profile_id: str, context_length: int) -> ContextBudgets:
    """Select compact prompt budgets suited to the active hardware profile."""
    if profile_id == "low_ram_cpu" or context_length <= 2048:
        return ContextBudgets(rag_max_chars=1200, memory_max_chars=700)
    if profile_id == "legacy_cpu" or context_length <= 4096:
        return ContextBudgets(rag_max_chars=2000, memory_max_chars=1200)
    return ContextBudgets(rag_max_chars=3000, memory_max_chars=2000)


def resolve_rag_domains(
    mode: AiModeConfig,
    *,
    use_rag: bool,
    explicit_domain: str | None = None,
    explicit_domains: list[str] | None = None,
) -> tuple[tuple[str, ...], RagFilterSource]:
    """Determine which knowledge domains to query and report the source."""
    if not use_rag:
        return (), "disabled"

    if explicit_domain and explicit_domain.strip():
        return (explicit_domain.strip().lower(),), "explicit"

    if explicit_domains:
        cleaned = tuple(
            dict.fromkeys(d.strip().lower() for d in explicit_domains if d and d.strip())
        )
        if cleaned:
            return cleaned, "explicit"

    if mode.rag_domains:
        return mode.rag_domains, "mode"

    return (), "all"


def select_project_memories(
    project: ProjectResponse,
    memories: list[ProjectMemoryResponse],
    *,
    mode: AiModeConfig,
    query: str,
    max_chars: int,
    max_items: int = 5,
) -> tuple[str, list[MemoryReference]]:
    """Rank and format relevant project memory within a strict character budget."""
    header = f"Active Roblox Project Context:\n- Name: {project.name}"
    if project.genre:
        header += f" (Genre: {project.genre})"
    if project.description:
        desc = project.description.strip()
        if len(desc) > 220:
            desc = desc[:217].rstrip() + "..."
        header += f"\n- Overview: {desc}"

    if not memories or max_chars < 140:
        return (header if len(header) <= max_chars else ""), []

    query_terms = set(extract_query_terms(query, max_terms=16))
    preferred = {cat: idx for idx, cat in enumerate(mode.preferred_memory_categories)}

    scored: list[tuple[int, int, ProjectMemoryResponse]] = []
    for order_idx, mem in enumerate(memories):
        score = 0
        if mem.category in preferred:
            # Earlier category in preferred tuple receives higher priority.
            score += max(2, 6 - preferred[mem.category])
        if query_terms:
            haystack = f"{mem.title} {mem.content} {mem.category}".lower()
            overlap = sum(1 for term in query_terms if term in haystack)
            score += overlap * 3
        scored.append((score, -order_idx, mem))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)

    lines: list[str] = [header]
    used_chars = len(header)
    refs: list[MemoryReference] = []

    for idx, (score, _, mem) in enumerate(scored[:max_items], start=1):
        ref_id = f"MEM-{idx}"
        prefix = f"[{ref_id}] ({mem.category}) {mem.title}: "
        remaining = max_chars - used_chars - 1  # newline
        if remaining < len(prefix) + 24:
            break
        content_budget = remaining - len(prefix)
        body = " ".join(mem.content.strip().split())
        if len(body) > content_budget:
            body = body[: content_budget - 3].rstrip() + "..."
        entry = f"{prefix}{body}"
        lines.append(entry)
        used_chars += len(entry) + 1
        refs.append(
            MemoryReference(
                ref_id=ref_id,
                memory_id=mem.id,
                project_id=project.id,
                category=mem.category,
                title=mem.title,
                relevance_score=score,
            )
        )

    return "\n".join(lines), refs


class ModeOrchestrator:
    """Assembles mode-specific prompts with automatic RAG domain filtering and project memory."""

    def __init__(self, db: DatabaseManager, knowledge_dir: Path) -> None:
        self.db = db
        self.knowledge_dir = knowledge_dir

    def assemble(
        self,
        *,
        mode_id: str | None,
        input_messages: list[ChatMessage],
        history_messages: list[ChatMessage],
        profile_id: str,
        context_length: int,
        project_id: str | None = None,
        use_memory: bool = True,
        use_rag: bool = True,
        rag_top_k: int | None = None,
        rag_domain: str | None = None,
        rag_domains: list[str] | None = None,
    ) -> OrchestratedPrompt:
        mode = get_ai_mode(mode_id)
        budgets = get_context_budgets(profile_id, context_length)
        latest_user = next(
            (m.content for m in reversed(input_messages) if m.role == "user" and m.content.strip()),
            "",
        )

        system_sections: list[str] = [mode.system_prompt]
        memories_used: list[MemoryReference] = []
        resolved_project_id: str | None = None

        if project_id and self.db.is_ready:
            project_svc = ProjectService(self.db)
            # Validate existence explicitly so stale IDs produce a clean 404.
            project = project_svc.get_project(project_id)
            resolved_project_id = project.id
            if use_memory:
                memories = project_svc.list_memories(project.id)
                mem_block, memories_used = select_project_memories(
                    project,
                    memories,
                    mode=mode,
                    query=latest_user,
                    max_chars=budgets.memory_max_chars,
                )
                if mem_block:
                    system_sections.append(
                        f"{mem_block}\n(Cite relevant project decisions using [MEM-n] when applicable.)"
                    )

        target_domains, filter_source = resolve_rag_domains(
            mode,
            use_rag=use_rag,
            explicit_domain=rag_domain,
            explicit_domains=rag_domains,
        )
        citations: list[KnowledgeCitation] = []
        effective_top_k = rag_top_k if rag_top_k is not None else mode.rag_top_k_default

        if use_rag and self.db.is_ready and latest_user:
            kb_svc = KnowledgeService(self.db, self.knowledge_dir)
            rag = kb_svc.build_rag_context(
                latest_user,
                domains=list(target_domains) if target_domains else None,
                limit=effective_top_k,
                max_chars=budgets.rag_max_chars,
                allow_fallback=(filter_source == "mode"),
            )
            if rag.prompt_block:
                system_sections.append(rag.prompt_block)
                citations = rag.citations

        assembled: list[ChatMessage] = [
            ChatMessage(role="system", content="\n\n".join(system_sections)),
            *history_messages,
            *input_messages,
        ]
        return OrchestratedPrompt(
            mode=mode,
            messages=assembled,
            project_id=resolved_project_id,
            rag_domains_used=list(target_domains),
            rag_filter_source=filter_source,
            citations=citations,
            memories_used=memories_used,
        )
