import { env } from "../config/env";
import type { BackendStatusState } from "../hooks/useBackendStatus";
import { NAV_MODULES, type ModuleId } from "../types/navigation";
import { ModuleIcon } from "../components/Icons";

interface DashboardPageProps {
  backend: BackendStatusState;
  onNavigate: (id: ModuleId) => void;
}

export function DashboardPage({ backend, onNavigate }: DashboardPageProps) {
  const { connection, health, systemInfo, errorMessage, refresh } = backend;

  return (
    <div className="page-stack">
      <section className="hero-banner">
        <div>
          <div className="hero-eyebrow">Phase 4 · Local AI &amp; Developer Workspace</div>
          <h2 className="hero-title">
            {health?.app_name ?? "IANKHIM ULTRA"} — {health?.tagline ?? "Your Roblox Development Intelligence"}
          </h2>
          <p className="muted-copy">
            Independent, self-hosted Roblox Studio engineering platform. Designed for CPU-first local
            GGUF inference on modest hardware and zero-dependency own-server deployment.
          </p>
        </div>
        <div className="hero-actions">
          <button
            type="button"
            className="btn-primary"
            onClick={() => onNavigate("workspace")}
          >
            Inspect AI Modes
          </button>
          <button
            type="button"
            className="btn-secondary"
            onClick={refresh}
            disabled={connection === "loading"}
          >
            {connection === "loading" ? "Checking API..." : "Verify Backend"}
          </button>
        </div>
      </section>

      <section className="stats-grid" aria-label="Live platform telemetry">
        <article className="stat-card">
          <div className="stat-label">Backend API</div>
          <div className="stat-value">
            {connection === "online"
              ? "Connected"
              : connection === "loading"
                ? "Connecting..."
                : "Offline"}
          </div>
          <div className="stat-meta">{env.apiBaseUrl}</div>
        </article>

        <article className="stat-card">
          <div className="stat-label">Deployment Mode</div>
          <div className="stat-value">
            {systemInfo ? systemInfo.deployment_mode.toUpperCase() : "Unavailable"}
          </div>
          <div className="stat-meta">
            {systemInfo ? `Env: ${systemInfo.environment}` : "Start FastAPI backend to read"}
          </div>
        </article>

        <article className="stat-card">
          <div className="stat-label">Inference Profile</div>
          <div className="stat-value">
            {systemInfo ? `${systemInfo.inference_provider} · ${systemInfo.inference_device.toUpperCase()}` : "CPU-First"}
          </div>
          <div className="stat-meta">
            {systemInfo
              ? `${systemInfo.default_model} (${systemInfo.inference_threads} threads)`
              : "Target: i3-2100 · 12 GB RAM · 0 GPU layers"}
          </div>
        </article>

        <article className="stat-card">
          <div className="stat-label">Persistence &amp; RAG</div>
          <div className="stat-value">
            {systemInfo?.database_ready ? "SQLite Ready" : "DB Offline"}
          </div>
          <div className="stat-meta">SQLite WAL active · FTS5 RAG in Phase 5</div>
        </article>
      </section>

      {connection === "offline" && (
        <section className="panel panel--error" role="alert">
          <div className="panel-head-row">
            <div>
              <h3 className="panel-title">Backend Connection Unavailable</h3>
              <p className="error-note">
                {errorMessage ?? "Unable to reach /api/v1/health."}
              </p>
              <p className="muted-copy">
                Start the FastAPI backend on <code>{env.apiBaseUrl}</code> with{" "}
                <code>uvicorn app.main:app --reload --host 127.0.0.1 --port 8000</code>, then click
                Retry.
              </p>
            </div>
            <button type="button" className="btn-secondary" onClick={refresh}>
              Retry Connection
            </button>
          </div>
        </section>
      )}

      <section className="two-col-grid">
        <article className="panel">
          <h3 className="panel-title">Live Health &amp; Runtime Details</h3>
          <dl className="kv-list">
            <dt>Health Status</dt>
            <dd>{health?.status ?? "offline"}</dd>
            <dt>Backend Phase</dt>
            <dd>{health?.phase ?? "unavailable"}</dd>
            <dt>Backend Version</dt>
            <dd>{health?.version ?? "unavailable"}</dd>
            <dt>Context Budget</dt>
            <dd>{systemInfo ? `${systemInfo.inference_context_length} tokens` : "4096 tokens (default)"}</dd>
            <dt>GPU Offload Layers</dt>
            <dd>{systemInfo ? systemInfo.inference_gpu_layers : "0 (CPU-only safe)"}</dd>
            <dt>Server Access Token</dt>
            <dd>
              {systemInfo
                ? systemInfo.server_token_configured
                  ? "Configured (masked)"
                  : "Not set (local mode)"
                : "unavailable"}
            </dd>
          </dl>
        </article>

        <article className="panel">
          <h3 className="panel-title">Platform Modules</h3>
          <div className="module-launcher-grid">
            {NAV_MODULES.filter((m) => m.id !== "dashboard").map((mod) => (
              <button
                key={mod.id}
                type="button"
                className="module-tile"
                onClick={() => onNavigate(mod.id)}
              >
                <div className="module-tile-top">
                  <span className="module-tile-icon">
                    <ModuleIcon id={mod.id} size={15} />
                  </span>
                  <span className="module-tile-name">{mod.label}</span>
                  <span
                    className={`nav-item-tag ${
                      mod.status === "live" ? "nav-item-tag--live" : "nav-item-tag--preview"
                    }`}
                  >
                    {mod.phaseLabel}
                  </span>
                </div>
                <p className="module-tile-desc">{mod.description}</p>
              </button>
            ))}
          </div>
        </article>
      </section>
    </div>
  );
}
