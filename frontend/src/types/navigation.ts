export type ModuleId =
  | "dashboard"
  | "workspace"
  | "builder"
  | "projects"
  | "editor"
  | "studio"
  | "knowledge"
  | "models"
  | "settings";

export type NavGroup = "Core" | "Project & Code" | "Intelligence & Runtime";

export interface NavModule {
  id: ModuleId;
  label: string;
  group: NavGroup;
  description: string;
  phaseLabel: string;
  status: "live" | "preview";
}

export interface AiModeSpec {
  id: string;
  name: string;
  focus: string;
  outputs: string;
}

export const NAV_MODULES: NavModule[] = [
  {
    id: "dashboard",
    label: "Dashboard",
    group: "Core",
    description: "Live backend telemetry, hardware profile, and platform readiness.",
    phaseLabel: "Live",
    status: "live",
  },
  {
    id: "workspace",
    label: "AI Workspace",
    group: "Core",
    description: "8 specialized Roblox mode orchestrators with auto RAG filtering & project memory.",
    phaseLabel: "Live",
    status: "live",
  },
  {
    id: "builder",
    label: "Game Builder",
    group: "Core",
    description: "Multi-file Roblox game architecture, Luau scripts, Remotes, DataStores & validation.",
    phaseLabel: "Live",
    status: "live",
  },
  {
    id: "projects",
    label: "Projects",
    group: "Project & Code",
    description: "Persistent game projects, conversation history, project memory, and ZIP export.",
    phaseLabel: "Live",
    status: "live",
  },
  {
    id: "editor",
    label: "Code Viewer & Editor",
    group: "Project & Code",
    description: "Virtual Roblox Explorer tree, syntax-highlighted Luau editor, and ZIP export.",
    phaseLabel: "Live",
    status: "live",
  },
  {
    id: "studio",
    label: "Studio Bridge",
    group: "Project & Code",
    description: "Authorized localhost Roblox Studio plugin bridge, sync preview, conflict checks & Luau validator.",
    phaseLabel: "Live",
    status: "live",
  },
  {
    id: "knowledge",
    label: "Knowledge Base",
    group: "Intelligence & Runtime",
    description: "Local Roblox & Luau documentation indexed with SQLite FTS5 RAG.",
    phaseLabel: "Live",
    status: "live",
  },
  {
    id: "models",
    label: "Model Manager",
    group: "Intelligence & Runtime",
    description: "Local GGUF library, Ollama connection test, hardware advisor & per-mode model settings.",
    phaseLabel: "Live",
    status: "live",
  },
  {
    id: "settings",
    label: "Settings",
    group: "Intelligence & Runtime",
    description: "Sanitized runtime configuration, deployment mode, and SQLite-backed preferences.",
    phaseLabel: "Live",
    status: "live",
  },
];

export const AI_MODES: AiModeSpec[] = [
  {
    id: "builder",
    name: "Builder",
    focus: "End-to-end Roblox game systems across Server, Client, and Shared boundaries.",
    outputs: "GDD specs, Remote contracts, DataStore layers, modular Luau scripts",
  },
  {
    id: "coder",
    name: "Coder",
    focus: "Clean, idiomatic Luau (--!strict) scripts and ModuleScripts.",
    outputs: "Typed Luau modules with explicit client/server placement",
  },
  {
    id: "debugger",
    name: "Debugger",
    focus: "Diagnoses runtime errors, replication mismatches, and memory leaks.",
    outputs: "Root-cause trace and patched Luau code",
  },
  {
    id: "architect",
    name: "Architect",
    focus: "Multiplayer topologies, RemoteEvent contracts, and data schemas.",
    outputs: "Service diagrams, folder trees, and security boundaries",
  },
  {
    id: "planner",
    name: "Planner",
    focus: "Phased development roadmaps, feature milestones, and scope breakdowns.",
    outputs: "Ordered engineering checklist and dependency plan",
  },
  {
    id: "auditor",
    name: "Auditor",
    focus: "Reviews Roblox projects for client-trust exploits and DataStore hazards.",
    outputs: "Severity-ranked security & reliability audit findings",
  },
  {
    id: "optimizer",
    name: "Optimizer",
    focus: "Reduces frame time, network payload size, and instance/GC overhead.",
    outputs: "Hot-path refactors and Roblox streaming recommendations",
  },
  {
    id: "chat",
    name: "Chat",
    focus: "Fast Roblox Studio & Luau Q&A grounded in local documentation.",
    outputs: "Concise cited answers from the local Roblox Knowledge Engine",
  },
];
