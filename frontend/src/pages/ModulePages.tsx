import { useState } from "react";
import type { BackendStatusState } from "../hooks/useBackendStatus";
import { AI_MODES } from "../types/navigation";
import { ModuleNotice } from "../components/ModuleNotice";

const SAMPLE_SCRIPTS = [
  {
    path: "ServerScriptService/RoundService.server.luau",
    service: "ServerScriptService",
    code: `--!strict
-- Sample modular Roblox script preview (read-only until Phase 8)
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Remotes = ReplicatedStorage:WaitForChild("Remotes")
local RoundStateEvent = Remotes:WaitForChild("RoundStateChanged") :: RemoteEvent

local RoundService = {}

function RoundService.BroadcastState(phaseName: string, secondsLeft: number)
\tRoundStateEvent:FireAllClients({
\t\tPhase = phaseName,
\t\tRemaining = secondsLeft,
\t})
end

Players.PlayerAdded:Connect(function(player: Player)
\tRoundStateEvent:FireClient(player, { Phase = "Lobby", Remaining = 0 })
end)

return RoundService`,
  },
  {
    path: "ReplicatedStorage/Shared/EconomyConfig.luau",
    service: "ReplicatedStorage",
    code: `--!strict
-- Shared immutable configuration ModuleScript
export type CurrencyId = "Coins" | "Gems"

local EconomyConfig = {
\tStartingCoins = 100,
\tMaxTransactionBatch = 50,
\tRewards = {
\t\tRoundWin = 50,
\t\tParticipation = 15,
\t},
}

return table.freeze(EconomyConfig)`,
  },
];

export function WorkspacePage() {
  const [selectedModeId, setSelectedModeId] = useState(AI_MODES[0].id);
  const activeMode = AI_MODES.find((m) => m.id === selectedModeId) ?? AI_MODES[0];

  return (
    <div className="page-stack">
      <ModuleNotice
        phase="Phase 4 & Phase 6"
        title="AI Workspace — 8 Specialized Roblox Modes"
        summary="Select a specialized mode below to inspect its engineering role and output contract. Live local LLM inference (Ollama / llama.cpp) connects in Phase 4, and mode orchestrators activate in Phase 6."
        capabilities={[
          "Local-only inference via replaceable Ollama and llama.cpp adapters",
          "Grounded in SQLite FTS5 Roblox documentation (Phase 5)",
          "Project memory injection and persistent conversation threads (Phase 3)",
        ]}
        actionLabel="Run AI Prompt"
      />

      <section className="two-col-grid">
        <article className="panel">
          <h3 className="panel-title">Select Mode Specification</h3>
          <div className="mode-grid">
            {AI_MODES.map((mode) => (
              <button
                key={mode.id}
                type="button"
                className={`mode-card ${mode.id === activeMode.id ? "mode-card--active" : ""}`}
                aria-pressed={mode.id === activeMode.id}
                onClick={() => setSelectedModeId(mode.id)}
              >
                <div className="mode-card-name">{mode.name}</div>
                <div className="mode-card-focus">{mode.focus}</div>
              </button>
            ))}
          </div>
        </article>

        <article className="panel">
          <h3 className="panel-title">Active Mode: {activeMode.name}</h3>
          <dl className="kv-list">
            <dt>Responsibility</dt>
            <dd>{activeMode.focus}</dd>
            <dt>Expected Output</dt>
            <dd>{activeMode.outputs}</dd>
            <dt>Inference Status</dt>
            <dd>Disabled (awaiting Phase 4 adapter)</dd>
          </dl>

          <div className="composer-preview">
            <label htmlFor="workspace-prompt-preview" className="field-label">
              Prompt Input (Available in Phase 4/6)
            </label>
            <textarea
              id="workspace-prompt-preview"
              className="code-textarea"
              rows={4}
              disabled
              placeholder={`[${activeMode.name} Mode] Describe a Roblox system, script, or error once Phase 4/6 is active...`}
            />
            <button type="button" className="btn-disabled" disabled>
              Send to Local Model (Phase 4/6)
            </button>
          </div>
        </article>
      </section>
    </div>
  );
}

export function GameBuilderPage() {
  return (
    <div className="page-stack">
      <ModuleNotice
        phase="Phase 7"
        title="Roblox Game Builder"
        summary="Generates structured multi-script Roblox games instead of putting an entire game into one script. Produces a Game Design Document, service tree, modular Luau scripts, Remote contracts, DataStore layer, and a manual Roblox Studio testing checklist."
        capabilities={[
          "ServerScriptService / ReplicatedStorage / StarterPlayerScripts / StarterGui separation",
          "Explicit RemoteEvent & RemoteFunction server-authoritative validation",
          "DataStore session & retry pattern scaffolding",
          "Studio-ready ZIP export (Phase 8)",
        ]}
        actionLabel="Generate Game Architecture"
      />

      <section className="panel">
        <h3 className="panel-title">Target Output Folder Topology</h3>
        <pre className="code-block">
{`game-project/
├── docs/
│   ├── GAME_DESIGN.md
│   └── STUDIO_TEST_CHECKLIST.md
├── ReplicatedStorage/
│   ├── Remotes/
│   └── Shared/
├── ServerScriptService/
│   ├── Services/
│   └── DataStore/
├── ServerStorage/
│   └── Templates/
├── StarterPlayer/
│   └── StarterPlayerScripts/
└── StarterGui/
    └── Controllers/`}
        </pre>
      </section>
    </div>
  );
}

export function EditorPage() {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const current = SAMPLE_SCRIPTS[selectedIndex];

  return (
    <div className="page-stack">
      <ModuleNotice
        phase="Phase 8"
        title="Code Viewer & Luau Editor"
        summary="Interactive preview of the modular Roblox Explorer and Luau code pane. Below are read-only architectural samples; live file editing and project persistence unlock in Phase 3 & Phase 8."
        capabilities={[
          "Roblox Service tree navigation",
          "Typed Luau (--!strict) inspection with server/client placement clarity",
          "Export-ready file saving (Phase 8)",
        ]}
        actionLabel="Save Script Changes"
      />

      <section className="editor-split">
        <aside className="panel">
          <h3 className="panel-title">Sample Explorer</h3>
          <ul className="tree-list">
            {SAMPLE_SCRIPTS.map((file, idx) => (
              <li key={file.path}>
                <button
                  type="button"
                  className={`tree-item ${idx === selectedIndex ? "tree-item--active" : ""}`}
                  onClick={() => setSelectedIndex(idx)}
                >
                  <span className="tree-service">{file.service}</span>
                  <span className="tree-path">{file.path.split("/").slice(1).join("/")}</span>
                </button>
              </li>
            ))}
          </ul>
        </aside>

        <article className="panel">
          <div className="panel-head-row">
            <h3 className="panel-title">{current.path}</h3>
            <span className="phase-pill">Read-Only Sample</span>
          </div>
          <pre className="code-block">{current.code}</pre>
        </article>
      </section>
    </div>
  );
}

export function KnowledgePage() {
  const domains = [
    "Roblox Services",
    "Luau --!strict Syntax",
    "Server-Client Architecture",
    "DataStoreService & Retries",
    "RemoteEvents & Security",
    "UI & TweenService",
    "Physics & Raycasting",
    "NPCs & PathfindingService",
    "Multiplayer Replication",
    "Exploit Mitigation",
    "Performance Optimization",
  ];

  return (
    <div className="page-stack">
      <ModuleNotice
        phase="Phase 5"
        title="Roblox Knowledge Engine (Local RAG)"
        summary="Offline documentation retrieval powered by SQLite FTS5 BM25 ranking so local models retrieve accurate Roblox API patterns without external internet dependencies."
        capabilities={[
          "Zero cloud vector DB overhead — fast FTS5 retrieval on Core i3-2100",
          "Source citations surfaced alongside generated Luau code",
        ]}
        actionLabel="Search Knowledge Index"
      />

      <section className="panel">
        <h3 className="panel-title">Planned Knowledge Domains (11)</h3>
        <div className="tag-cloud">
          {domains.map((domain) => (
            <span key={domain} className="domain-chip">
              {domain}
            </span>
          ))}
        </div>
      </section>
    </div>
  );
}

export function ModelsPage({ backend }: { backend: BackendStatusState }) {
  const { systemInfo } = backend;

  return (
    <div className="page-stack">
      <ModuleNotice
        phase="Phase 4 & Phase 9"
        title="Model Manager (Ollama & llama.cpp GGUF)"
        summary="Manage locally hosted open-weight GGUF models with RAM safety checks tuned for 12 GB RAM and CPU-first execution (no AVX2 assumption on Sandy Bridge i3-2100)."
        capabilities={[
          "Inspect Ollama tags and local .gguf files in data/models/",
          "Switch adapters between Ollama and llama.cpp without touching frontend code",
          "Recommended quantization sizing (1.5B–4B Q4_K_M) for 12 GB RAM",
        ]}
        actionLabel="Switch Active Model"
      />

      <section className="panel">
        <h3 className="panel-title">Current Configured Adapter</h3>
        <dl className="kv-list">
          <dt>Active Provider</dt>
          <dd>{systemInfo?.inference_provider ?? "ollama (backend offline)"}</dd>
          <dt>Default Model</dt>
          <dd>{systemInfo?.default_model ?? "qwen2.5-coder:3b (default)"}</dd>
          <dt>Device / Threads</dt>
          <dd>
            {systemInfo
              ? `${systemInfo.inference_device} / ${systemInfo.inference_threads} threads`
              : "cpu / 4 threads (default)"}
          </dd>
          <dt>GPU Layers</dt>
          <dd>{systemInfo ? systemInfo.inference_gpu_layers : "0"}</dd>
        </dl>
      </section>
    </div>
  );
}
