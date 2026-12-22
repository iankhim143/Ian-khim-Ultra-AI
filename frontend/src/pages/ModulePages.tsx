import { useState } from "react";
import type { BackendStatusState } from "../hooks/useBackendStatus";
import { useInferenceStatus } from "../hooks/useInferenceStatus";
import { ModuleNotice } from "../components/ModuleNotice";

export { WorkspacePage } from "./WorkspacePage";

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
        summary="Interactive preview of the modular Roblox Explorer and Luau code pane. Below are read-only architectural samples; backend project_files persistence is live, and the interactive editor UI unlocks in Phase 8."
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

function formatBytes(bytes: number | null): string {
  if (!bytes || bytes <= 0) return "—";
  const gb = bytes / (1024 * 1024 * 1024);
  if (gb >= 1) return `${gb.toFixed(2)} GB`;
  return `${(bytes / (1024 * 1024)).toFixed(0)} MB`;
}

export function ModelsPage({ backend }: { backend: BackendStatusState }) {
  const { systemInfo } = backend;
  const { status, loading, error, refresh } = useInferenceStatus();

  return (
    <div className="page-stack">
      <section className={`panel ${status?.available ? "" : "panel--accent"}`}>
        <div className="panel-head-row">
          <div>
            <span className={`phase-pill ${status?.available ? "" : "phase-pill--amber"}`}>
              {loading
                ? "Probing Provider..."
                : status?.available
                  ? `Connected · ${status.provider}`
                  : "Provider Offline"}
            </span>
            <h2 className="panel-title-lg">Model Manager (Ollama &amp; Pluggable Adapters)</h2>
            <p className="muted-copy">
              Inspect already-installed local models and hardware-safe defaults. Models are never
              downloaded or loaded automatically during startup.
            </p>
          </div>
          <button
            type="button"
            className="btn-secondary"
            onClick={refresh}
            disabled={loading}
          >
            {loading ? "Checking..." : "Refresh Models"}
          </button>
        </div>

        {(error || status?.error_message) && (
          <p className="error-note" role="alert">
            {error ?? status?.error_message}
          </p>
        )}
      </section>

      <section className="two-col-grid">
        <article className="panel">
          <h3 className="panel-title">Active Adapter &amp; Hardware Profile</h3>
          <dl className="kv-list">
            <dt>Active Provider</dt>
            <dd>{status?.provider ?? systemInfo?.inference_provider ?? "ollama"}</dd>
            <dt>Endpoint</dt>
            <dd>{status?.base_url ?? "http://127.0.0.1:11434"}</dd>
            <dt>Configured Model</dt>
            <dd>{status?.configured_model ?? systemInfo?.default_model ?? "qwen2.5-coder:3b"}</dd>
            <dt>Model Installed</dt>
            <dd>{status ? (status.model_available ? "Yes" : "No") : "Unknown"}</dd>
            <dt>Hardware Profile</dt>
            <dd>{status?.hardware_profile.label ?? "legacy_cpu (default)"}</dd>
            <dt>Host RAM (Total / Avail)</dt>
            <dd>
              {status?.host_memory.total_gb != null
                ? `${status.host_memory.total_gb} GB / ${status.host_memory.available_gb ?? "?"} GB`
                : "Unavailable"}
            </dd>
            <dt>Effective Threads / Ctx</dt>
            <dd>
              {status
                ? `${status.effective_threads}T / ${status.effective_context_length} tokens`
                : `${systemInfo?.inference_threads ?? 4}T / ${systemInfo?.inference_context_length ?? 4096} tokens`}
            </dd>
            <dt>Max Output / GPU Layers</dt>
            <dd>
              {status
                ? `${status.effective_max_tokens} tokens / ${status.effective_gpu_layers} GPU`
                : `1024 tokens / ${systemInfo?.inference_gpu_layers ?? 0} GPU`}
            </dd>
            <dt>Recommended Range</dt>
            <dd>{status?.hardware_profile.recommended_model_range ?? "1.5B–3B Q4_K_M"}</dd>
          </dl>
        </article>

        <article className="panel">
          <h3 className="panel-title">Installed Local Models ({status?.models.length ?? 0})</h3>
          {status && status.models.length > 0 ? (
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Model</th>
                    <th>Params</th>
                    <th>Quant</th>
                    <th>Size</th>
                  </tr>
                </thead>
                <tbody>
                  {status.models.map((m) => (
                    <tr key={m.name}>
                      <td><code>{m.name}</code></td>
                      <td>{m.parameter_size ?? "—"}</td>
                      <td>{m.quantization ?? "—"}</td>
                      <td>{formatBytes(m.size_bytes)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="muted-copy">
              No models detected. When Ollama is running, pull a compact model manually, for example:
            </p>
          )}
          <pre className="code-block" style={{ marginTop: "0.75rem" }}>
{`# Safe for 6–8 GB usable RAM:
ollama pull qwen2.5-coder:1.5b

# Suitable for 12 GB RAM (i3-2100 target):
ollama pull qwen2.5-coder:3b`}
          </pre>
        </article>
      </section>

      <ModuleNotice
        phase="Phase 9"
        title="Advanced Model Management & llama.cpp GGUF"
        summary="Full local .gguf file scanning, llama.cpp server management, and per-mode model assignment arrive in Phase 9."
        capabilities={[
          "Local .gguf scanner inside data/models/",
          "Automatic RAM-fit estimator for 12 GB and future Ryzen laptops",
        ]}
      />
    </div>
  );
}
