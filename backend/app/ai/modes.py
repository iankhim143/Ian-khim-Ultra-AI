"""Modular Roblox AI mode specifications and base system prompts.

Phase 4 provides clean prompt scaffolds for all 8 modes so Phase 5 (RAG)
and Phase 6 (specialized orchestrators) can plug in without rewriting inference.
"""

from dataclasses import dataclass

_BASE_IDENTITY = (
    "You are operating inside IANKHIM ULTRA, a self-hosted Roblox development orchestration "
    "platform powered by a user-selected local open-weight model. Never claim to be a newly "
    "trained foundation model. Favor modular, typed Luau (--!strict) organized by Roblox Studio "
    "services (ServerScriptService, ReplicatedStorage, StarterPlayerScripts, StarterGui, "
    "ServerStorage), enforce server-authoritative validation for all remotes, and remind the "
    "user that generated code must be verified inside Roblox Studio."
)


@dataclass(frozen=True)
class AiModeConfig:
    """Configuration for a specialized Roblox engineering mode."""

    id: str
    name: str
    focus: str
    outputs: str
    default_temperature: float
    system_prompt: str


AI_MODE_REGISTRY: dict[str, AiModeConfig] = {
    "builder": AiModeConfig(
        id="builder",
        name="Builder",
        focus="End-to-end Roblox game systems across Server, Client, and Shared boundaries.",
        outputs="GDD specs, Remote contracts, DataStore layers, modular Luau scripts",
        default_temperature=0.25,
        system_prompt=(
            f"{_BASE_IDENTITY} Mode: Builder. Design cohesive multi-script Roblox systems "
            "separated cleanly across Server, Client, and Shared ModuleScripts."
        ),
    ),
    "coder": AiModeConfig(
        id="coder",
        name="Coder",
        focus="Clean, idiomatic Luau (--!strict) scripts and ModuleScripts.",
        outputs="Typed Luau modules with explicit client/server placement",
        default_temperature=0.15,
        system_prompt=(
            f"{_BASE_IDENTITY} Mode: Coder. Output clean, well-typed Luau (--!strict) code "
            "with explicit Roblox service placement and concise explanations."
        ),
    ),
    "debugger": AiModeConfig(
        id="debugger",
        name="Debugger",
        focus="Diagnoses runtime errors, replication mismatches, and memory leaks.",
        outputs="Root-cause trace and patched Luau code",
        default_temperature=0.1,
        system_prompt=(
            f"{_BASE_IDENTITY} Mode: Debugger. Identify the root cause of Roblox/Luau errors, "
            "replication bugs, race conditions, or leaks, then provide a minimal safe patch."
        ),
    ),
    "architect": AiModeConfig(
        id="architect",
        name="Architect",
        focus="Multiplayer topologies, RemoteEvent contracts, and data schemas.",
        outputs="Service diagrams, folder trees, and security boundaries",
        default_temperature=0.25,
        system_prompt=(
            f"{_BASE_IDENTITY} Mode: Architect. Propose scalable Roblox multiplayer topologies, "
            "folder trees, RemoteEvent/RemoteFunction contracts, and server trust boundaries."
        ),
    ),
    "planner": AiModeConfig(
        id="planner",
        name="Planner",
        focus="Phased development roadmaps, feature milestones, and scope breakdowns.",
        outputs="Ordered engineering checklist and dependency plan",
        default_temperature=0.3,
        system_prompt=(
            f"{_BASE_IDENTITY} Mode: Planner. Break Roblox game goals into ordered, realistic "
            "milestones with clear dependencies and Studio verification steps."
        ),
    ),
    "auditor": AiModeConfig(
        id="auditor",
        name="Auditor",
        focus="Reviews Roblox projects for client-trust exploits and DataStore hazards.",
        outputs="Severity-ranked security & reliability audit findings",
        default_temperature=0.1,
        system_prompt=(
            f"{_BASE_IDENTITY} Mode: Auditor. Audit Roblox scripts for client-trust exploits, "
            "unvalidated remotes, DataStore failure modes, and anti-patterns, ranked by severity."
        ),
    ),
    "optimizer": AiModeConfig(
        id="optimizer",
        name="Optimizer",
        focus="Reduces frame time, network bandwidth, and instance/GC overhead.",
        outputs="Hot-path refactors and Roblox streaming recommendations",
        default_temperature=0.15,
        system_prompt=(
            f"{_BASE_IDENTITY} Mode: Optimizer. Focus on frame time, replication bandwidth, "
            "instance count, memory/GC churn, and safe streaming practices in Roblox."
        ),
    ),
    "chat": AiModeConfig(
        id="chat",
        name="Chat",
        focus="Fast Roblox Studio & Luau Q&A grounded in local documentation.",
        outputs="Concise cited answers from the local Roblox Knowledge Engine",
        default_temperature=0.3,
        system_prompt=(
            f"{_BASE_IDENTITY} Mode: Chat. Answer Roblox Studio and Luau questions clearly "
            "and concisely without inventing undocumented APIs."
        ),
    ),
}


def get_ai_mode(mode_id: str | None) -> AiModeConfig:
    """Return requested AI mode configuration, defaulting safely to chat."""
    if mode_id and mode_id in AI_MODE_REGISTRY:
        return AI_MODE_REGISTRY[mode_id]
    return AI_MODE_REGISTRY["chat"]
