import type { BackendStatusState } from "../hooks/useBackendStatus";
import { useInferenceStatus } from "../hooks/useInferenceStatus";
import { ModuleNotice } from "../components/ModuleNotice";

export { EditorPage } from "./EditorPage";
export { GameBuilderPage } from "./GameBuilderPage";
export { KnowledgePage } from "./KnowledgePage";
export { WorkspacePage } from "./WorkspacePage";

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
