import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import type { BackendStatusState } from "../hooks/useBackendStatus";
import {
  apiClient,
  type AiMode,
  type CompatibilityEstimatePayload,
  type CompatibilityVerdict,
  type ModeModelOverrideInput,
  type ModelManagementOverviewPayload,
  type OllamaTestPayload,
} from "../services/apiClient";

type ModelsTab = "library" | "gguf" | "ollama" | "advisor" | "modes";

interface ModeDraft {
  provider: "" | "ollama" | "llamacpp";
  model: string;
}

function formatBytes(bytes: number | null | undefined): string {
  if (!bytes || bytes <= 0) return "—";
  const gb = bytes / (1024 * 1024 * 1024);
  if (gb >= 1) return `${gb.toFixed(2)} GB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function verdictLabel(verdict: CompatibilityVerdict): string {
  switch (verdict) {
    case "recommended":
      return "Recommended";
    case "tight_fit":
      return "Tight Fit";
    case "too_large":
      return "Too Large";
    default:
      return "Unknown";
  }
}

function verdictPillClass(verdict: CompatibilityVerdict): string {
  if (verdict === "recommended") return "phase-pill phase-pill--memory";
  if (verdict === "tight_fit") return "phase-pill phase-pill--amber";
  if (verdict === "too_large") return "phase-pill phase-pill--danger";
  return "phase-pill";
}

export function ModelsPage({ backend }: { backend: BackendStatusState }) {
  const { systemInfo } = backend;
  const [activeTab, setActiveTab] = useState<ModelsTab>("library");
  const [overview, setOverview] = useState<ModelManagementOverviewPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // GGUF scanner state
  const [ggufDir, setGgufDir] = useState("");
  const [scanningGguf, setScanningGguf] = useState(false);

  // Ollama connection test state
  const [ollamaUrl, setOllamaUrl] = useState("http://127.0.0.1:11434");
  const [testingOllama, setTestingOllama] = useState(false);
  const [ollamaTestResult, setOllamaTestResult] = useState<OllamaTestPayload | null>(null);

  // Compatibility advisor state
  const [estModelName, setEstModelName] = useState("qwen2.5-coder:3b");
  const [estQuant, setEstQuant] = useState("Q4_K_M");
  const [estContext, setEstContext] = useState(4096);
  const [estSimRam, setEstSimRam] = useState("");
  const [estSimVram, setEstSimVram] = useState("");
  const [estimating, setEstimating] = useState(false);
  const [estimateResult, setEstimateResult] = useState<CompatibilityEstimatePayload | null>(null);

  // Per-mode drafts
  const [modeDrafts, setModeDrafts] = useState<Record<string, ModeDraft>>({});
  const [savingModes, setSavingModes] = useState(false);

  const hydrateDrafts = useCallback((data: ModelManagementOverviewPayload) => {
    const next: Record<string, ModeDraft> = {};
    for (const m of data.mode_configs.modes) {
      next[m.mode_id] = {
        provider: m.override_provider ?? "",
        model: m.override_model ?? "",
      };
    }
    setModeDrafts(next);
  }, []);

  const loadOverview = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const data = await apiClient.getModelManagementOverview(signal);
        setOverview(data);
        setGgufDir((prev) => prev || data.gguf.configured_directory);
        setOllamaUrl((prev) => (prev === "http://127.0.0.1:11434" ? data.ollama.base_url : prev));
        setOllamaTestResult(data.ollama);
        hydrateDrafts(data);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load model management overview.");
      } finally {
        setLoading(false);
      }
    },
    [hydrateDrafts]
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadOverview(controller.signal);
    return () => controller.abort();
  }, [loadOverview]);

  const modelSuggestions = useMemo(() => {
    const names = new Set<string>();
    if (overview) {
      for (const entry of overview.library) names.add(entry.name);
      for (const rec of overview.recommendations) names.add(rec.name);
    }
    return Array.from(names).sort((a, b) => a.localeCompare(b));
  }, [overview]);

  const handleScanGguf = async (saveDirectory: boolean) => {
    setScanningGguf(true);
    setError(null);
    setNotice(null);
    try {
      const scan = await apiClient.scanGgufModels(ggufDir.trim() || null, saveDirectory);
      setOverview((prev) => (prev ? { ...prev, gguf: scan } : prev));
      if (saveDirectory && scan.accessible) {
        setNotice(`Saved GGUF directory and found ${scan.models.length} .gguf file(s).`);
      } else if (scan.error_message) {
        setError(scan.error_message);
      } else {
        setNotice(`Scanned directory: ${scan.models.length} .gguf file(s) discovered.`);
      }
      if (saveDirectory && scan.accessible) {
        void loadOverview();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "GGUF directory scan failed.");
    } finally {
      setScanningGguf(false);
    }
  };

  const handleSelectPreferredGguf = async (filename: string) => {
    setError(null);
    setNotice(null);
    try {
      const res = await apiClient.setPreferredGgufModel(filename);
      setNotice(res.message);
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save preferred GGUF model.");
    }
  };

  const handleTestOllama = async () => {
    setTestingOllama(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiClient.testOllamaConnection(ollamaUrl.trim() || null);
      setOllamaTestResult(res);
      setOverview((prev) => (prev ? { ...prev, ollama: res } : prev));
      setNotice(
        res.available
          ? `Connected to Ollama (${res.models.length} model(s), ${res.latency_ms ?? 0} ms).`
          : "Ollama is not currently reachable. Review the setup instructions below."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ollama connection test failed.");
    } finally {
      setTestingOllama(false);
    }
  };

  const handleEstimate = async (e: FormEvent) => {
    e.preventDefault();
    if (!estModelName.trim()) return;
    setEstimating(true);
    setError(null);
    try {
      const simRam = estSimRam.trim() ? Number(estSimRam.trim()) : null;
      const simVram = estSimVram.trim() ? Number(estSimVram.trim()) : null;
      const res = await apiClient.estimateModelCompatibility({
        model_name: estModelName.trim(),
        quantization: estQuant || null,
        context_length: estContext,
        override_ram_total_gb: simRam && Number.isFinite(simRam) ? simRam : null,
        override_vram_gb: simVram !== null && Number.isFinite(simVram) ? simVram : null,
      });
      setEstimateResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to estimate model compatibility.");
    } finally {
      setEstimating(false);
    }
  };

  const handleSaveModes = async () => {
    if (!overview) return;
    setSavingModes(true);
    setError(null);
    setNotice(null);
    try {
      const overrides: ModeModelOverrideInput[] = overview.mode_configs.modes.map((m) => {
        const draft = modeDrafts[m.mode_id] ?? { provider: "", model: "" };
        return {
          mode_id: m.mode_id,
          provider: draft.provider || null,
          model: draft.model.trim() || null,
        };
      });
      const updated = await apiClient.updateModeModelConfigs(overrides);
      setOverview((prev) => (prev ? { ...prev, mode_configs: updated } : prev));
      setNotice("Saved per-mode model configuration.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save per-mode model settings.");
    } finally {
      setSavingModes(false);
    }
  };

  const handleResetSingleMode = async (modeId: AiMode) => {
    setError(null);
    setNotice(null);
    try {
      const updated = await apiClient.resetModeModelConfig(modeId);
      setOverview((prev) => (prev ? { ...prev, mode_configs: updated } : prev));
      setModeDrafts((prev) => ({ ...prev, [modeId]: { provider: "", model: "" } }));
      setNotice(`Reset '${modeId}' mode to global default.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to reset '${modeId}' mode.`);
    }
  };

  const handleResetAllModes = async () => {
    setError(null);
    setNotice(null);
    try {
      const updated = await apiClient.resetAllModeModelConfigs();
      setOverview((prev) => (prev ? { ...prev, mode_configs: updated } : prev));
      const cleared: Record<string, ModeDraft> = {};
      for (const m of updated.modes) {
        cleared[m.mode_id] = { provider: "", model: "" };
      }
      setModeDrafts(cleared);
      setNotice("Reset all 8 AI modes to global defaults.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reset mode settings.");
    }
  };

  const hw = overview?.hardware;
  const ollama = ollamaTestResult ?? overview?.ollama;
  const gguf = overview?.gguf;

  return (
    <div className="page-stack">
      <section className={`panel ${ollama?.available ? "" : "panel--accent"}`}>
        <div className="panel-head-row">
          <div>
            <span className="phase-pill">Phase 9 · Model Management</span>
            <h2 className="panel-title-lg">Local Model Library, Hardware Advisor &amp; Modes</h2>
            <p className="muted-copy">
              Manage local GGUF folders, test Ollama connectivity, estimate hardware compatibility,
              and assign provider/model overrides per Roblox AI mode. Models are never downloaded
              or scanned across your whole PC automatically.
            </p>
          </div>
          <button
            type="button"
            className="btn-secondary"
            onClick={() => void loadOverview()}
            disabled={loading}
          >
            {loading ? "Refreshing..." : "Refresh All"}
          </button>
        </div>

        <div className="telemetry-row">
          <span className={`phase-pill ${ollama?.available ? "phase-pill--memory" : "phase-pill--amber"}`}>
            Ollama: {ollama?.available ? "Connected" : "Offline"}
          </span>
          <span className="phase-pill">GGUF Files: {gguf?.models.length ?? 0}</span>
          <span className="phase-pill">
            RAM: {hw?.ram_total_gb != null ? `${hw.ram_total_gb} GB (${hw.ram_available_gb ?? "?"} GB avail)` : "Unavailable"}
          </span>
          <span className="phase-pill">
            Adapter: {systemInfo?.inference_provider ?? overview?.mode_configs.default_provider ?? "ollama"}
          </span>
          <span className="phase-pill phase-pill--amber">No Auto-Download</span>
        </div>

        {error && (
          <p className="error-note" role="alert">
            {error}
          </p>
        )}
        {notice && (
          <p className="success-note" role="status">
            {notice}
          </p>
        )}
      </section>

      <section className="panel">
        <div className="builder-tabs" role="tablist" aria-label="Model management sections">
          {(
            [
              ["library", "Model Library"],
              ["gguf", "GGUF Scanner"],
              ["ollama", "Ollama Status"],
              ["advisor", "Hardware Advisor"],
              ["modes", "Per-Mode Models"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={activeTab === id}
              className={`btn-secondary btn-compact ${
                activeTab === id ? "builder-tab--active" : ""
              }`}
              onClick={() => setActiveTab(id)}
            >
              {label}
            </button>
          ))}
        </div>

        {activeTab === "library" && (
          <div className="tab-section">
            <h3 className="panel-title">Unified Model Library ({overview?.library.length ?? 0})</h3>
            {overview && overview.library.length > 0 ? (
              <div className="table-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Model</th>
                      <th>Source</th>
                      <th>Size</th>
                      <th>Quant</th>
                      <th>Fit</th>
                      <th>Location</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overview.library.map((entry) => (
                      <tr key={`${entry.source}-${entry.name}-${entry.location}`}>
                        <td>
                          <code>{entry.name}</code>{" "}
                          {entry.is_preferred && <span className="phase-pill">Preferred</span>}
                        </td>
                        <td>{entry.source === "ollama" ? "Ollama" : "Local GGUF"}</td>
                        <td>{formatBytes(entry.size_bytes)}</td>
                        <td>{entry.quantization ?? "—"}</td>
                        <td>
                          <span className={verdictPillClass(entry.compatibility)}>
                            {verdictLabel(entry.compatibility)}
                          </span>
                        </td>
                        <td><code>{entry.location}</code></td>
                        <td>{entry.available ? "Available" : "Unavailable"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="muted-copy">
                No local Ollama or GGUF models are currently installed. The app remains fully
                functional for project management, Game Builder blueprints, RAG search, and export.
                Use the GGUF Scanner or Ollama Status tabs when you choose to add models manually.
              </p>
            )}
          </div>
        )}

        {activeTab === "gguf" && (
          <div className="tab-section">
            <div className="panel-head-row">
              <div>
                <h3 className="panel-title">Local GGUF Directory Scanner</h3>
                <p className="muted-copy">
                  Point to a single folder containing <code>.gguf</code> files. IANKHIM ULTRA only
                  reads filenames and basic metadata inside that folder — it never scans your entire
                  drive or executes unknown model files.
                </p>
              </div>
              <span className="phase-pill phase-pill--amber">
                llama.cpp execution: reserved
              </span>
            </div>

            <div className="kb-search-form" style={{ marginTop: "0.75rem" }}>
              <input
                type="text"
                className="text-input"
                aria-label="GGUF Models Directory"
                placeholder="e.g. data/models or D:\Models\GGUF"
                value={ggufDir}
                onChange={(e) => setGgufDir(e.target.value)}
              />
              <button
                type="button"
                className="btn-secondary"
                onClick={() => void handleScanGguf(false)}
                disabled={scanningGguf}
              >
                {scanningGguf ? "Scanning..." : "Scan Folder"}
              </button>
              <button
                type="button"
                className="btn-primary"
                onClick={() => void handleScanGguf(true)}
                disabled={scanningGguf || !ggufDir.trim()}
              >
                Save &amp; Scan
              </button>
            </div>

            {gguf?.error_message && (
              <p className="error-note" role="alert">
                {gguf.error_message}
              </p>
            )}
            {gguf?.warnings && gguf.warnings.length > 0 && (
              <ul className="mode-section-list" style={{ marginTop: "0.5rem" }}>
                {gguf.warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            )}

            <div style={{ marginTop: "0.9rem" }}>
              {gguf && gguf.models.length > 0 ? (
                <div className="table-scroll">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Filename</th>
                        <th>Size</th>
                        <th>Hints</th>
                        <th>Compatibility</th>
                        <th>Access</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {gguf.models.map((m) => (
                        <tr key={m.relative_path}>
                          <td>
                            <code>{m.filename}</code>
                            <div className="tree-service">{m.directory_label}/{m.relative_path}</div>
                          </td>
                          <td>{formatBytes(m.size_bytes)}</td>
                          <td>
                            {[m.parameter_hint, m.quantization_hint].filter(Boolean).join(" · ") || "—"}
                          </td>
                          <td>
                            <span className={verdictPillClass(m.compatibility)}>
                              {verdictLabel(m.compatibility)}
                            </span>
                            {m.estimated_ram_gb != null && (
                              <span className="muted-copy" style={{ marginLeft: "0.35rem", fontSize: "0.75rem" }}>
                                ~{m.estimated_ram_gb} GB
                              </span>
                            )}
                          </td>
                          <td>{m.accessible ? "Readable" : m.error ?? "Inaccessible"}</td>
                          <td>
                            <button
                              type="button"
                              className="btn-secondary btn-compact"
                              disabled={m.is_preferred || !m.accessible}
                              onClick={() => void handleSelectPreferredGguf(m.filename)}
                            >
                              {m.is_preferred ? "Preferred" : "Set Preferred"}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="muted-copy">
                  {gguf?.directory_exists
                    ? "No .gguf files were found in this directory."
                    : "Choose an existing folder containing .gguf weights to inspect them."}
                </p>
              )}
            </div>
          </div>
        )}

        {activeTab === "ollama" && (
          <div className="tab-section">
            <h3 className="panel-title">Ollama Connection Status &amp; Diagnostics</h3>
            <div className="kb-search-form" style={{ marginTop: "0.65rem" }}>
              <input
                type="url"
                className="text-input"
                aria-label="Ollama Base URL"
                value={ollamaUrl}
                onChange={(e) => setOllamaUrl(e.target.value)}
                placeholder="http://127.0.0.1:11434"
              />
              <button
                type="button"
                className="btn-primary"
                onClick={() => void handleTestOllama()}
                disabled={testingOllama}
              >
                {testingOllama ? "Testing..." : "Test Connection"}
              </button>
            </div>

            <div className="two-col-grid" style={{ marginTop: "0.9rem" }}>
              <dl className="kv-list">
                <dt>Service Status</dt>
                <dd>{ollama?.available ? "Online / Reachable" : "Offline / Unreachable"}</dd>
                <dt>CLI Binary on PATH</dt>
                <dd>{ollama?.binary_installed ? "Detected" : "Not detected"}</dd>
                <dt>Default Model</dt>
                <dd><code>{ollama?.configured_model ?? systemInfo?.default_model ?? "—"}</code></dd>
                <dt>Default Model Installed</dt>
                <dd>{ollama ? (ollama.model_available ? "Yes" : "No") : "Unknown"}</dd>
                <dt>Probe Latency</dt>
                <dd>{ollama?.latency_ms != null ? `${ollama.latency_ms} ms` : "—"}</dd>
              </dl>

              <div>
                <h4 className="panel-title">
                  {ollama?.available
                    ? `Available Ollama Models (${ollama.models.length})`
                    : "Setup Instructions"}
                </h4>
                {ollama?.available && ollama.models.length > 0 ? (
                  <ul className="mode-section-list" style={{ marginTop: "0.45rem" }}>
                    {ollama.models.map((m) => (
                      <li key={m.name}>
                        <code>{m.name}</code> ({formatBytes(m.size_bytes)})
                      </li>
                    ))}
                  </ul>
                ) : (
                  <ol className="mode-section-list" style={{ marginTop: "0.45rem" }}>
                    {(ollama?.setup_instructions ?? []).map((step) => (
                      <li key={step}>{step}</li>
                    ))}
                  </ol>
                )}
              </div>
            </div>
          </div>
        )}

        {activeTab === "advisor" && (
          <div className="tab-section">
            <div className="two-col-grid">
              <article>
                <h3 className="panel-title">Detected Host Hardware</h3>
                <dl className="kv-list" style={{ marginTop: "0.6rem" }}>
                  <dt>CPU</dt>
                  <dd>{hw?.cpu_name ?? "Detecting..."}</dd>
                  <dt>Architecture / Cores</dt>
                  <dd>
                    {hw ? `${hw.cpu_architecture} · ${hw.logical_cores ?? "?"} logical` : "—"}
                  </dd>
                  <dt>System RAM</dt>
                  <dd>
                    {hw?.ram_total_gb != null
                      ? `${hw.ram_total_gb} GB total / ${hw.ram_available_gb ?? "?"} GB available`
                      : "Unavailable"}
                  </dd>
                  <dt>GPU</dt>
                  <dd>{hw?.gpu_name ?? "Not detected"}</dd>
                  <dt>GPU VRAM</dt>
                  <dd>{hw?.gpu_vram_gb != null ? `${hw.gpu_vram_gb} GB` : "Unknown (CPU-first)"}</dd>
                  <dt>OS</dt>
                  <dd>{hw?.os_name ?? "—"}</dd>
                </dl>
                {hw?.detection_notes && hw.detection_notes.length > 0 && (
                  <ul className="mode-section-list" style={{ marginTop: "0.55rem" }}>
                    {hw.detection_notes.map((n) => (
                      <li key={n}>{n}</li>
                    ))}
                  </ul>
                )}
              </article>

              <article>
                <h3 className="panel-title">Conservative Recommendations</h3>
                <div className="memory-list" style={{ marginTop: "0.6rem" }}>
                  {(overview?.recommendations ?? []).map((rec) => (
                    <div key={rec.name} className="memory-card">
                      <div className="panel-head-row">
                        <div>
                          <code>{rec.name}</code>{" "}
                          <span className="phase-pill">{rec.parameter_size} {rec.quantization}</span>
                        </div>
                        <span className={rec.installed ? "phase-pill phase-pill--memory" : "phase-pill"}>
                          {rec.installed ? "Installed" : `~${rec.approx_size_gb} GB`}
                        </span>
                      </div>
                      <p className="muted-copy" style={{ marginTop: "0.35rem" }}>
                        {rec.notes} Recommended ctx: {rec.recommended_context}.
                      </p>
                    </div>
                  ))}
                </div>
              </article>
            </div>

            <form
              className="export-box"
              style={{ marginTop: "1rem" }}
              onSubmit={(e) => void handleEstimate(e)}
            >
              <h3 className="panel-title">Estimate Model Compatibility</h3>
              <div className="form-grid">
                <input
                  type="text"
                  className="text-input"
                  aria-label="Model Name to Estimate"
                  list="model-suggestions-list"
                  value={estModelName}
                  onChange={(e) => setEstModelName(e.target.value)}
                  placeholder="e.g. qwen2.5-coder:3b or 7b.gguf"
                  required
                />
                <datalist id="model-suggestions-list">
                  {modelSuggestions.map((s) => (
                    <option key={s} value={s} />
                  ))}
                </datalist>
                <select
                  className="text-input"
                  aria-label="Quantization"
                  value={estQuant}
                  onChange={(e) => setEstQuant(e.target.value)}
                >
                  <option value="Q4_0">Q4_0</option>
                  <option value="Q4_K_M">Q4_K_M</option>
                  <option value="Q5_K_M">Q5_K_M</option>
                  <option value="Q8_0">Q8_0</option>
                  <option value="F16">F16</option>
                </select>
                <input
                  type="number"
                  className="text-input"
                  aria-label="Context Length"
                  min={512}
                  max={32768}
                  step={512}
                  value={estContext}
                  onChange={(e) => setEstContext(Number(e.target.value) || 4096)}
                />
                <input
                  type="number"
                  className="text-input"
                  aria-label="Simulate RAM GB (optional)"
                  placeholder="Simulate RAM GB (opt.)"
                  min={1}
                  max={512}
                  step={0.5}
                  value={estSimRam}
                  onChange={(e) => setEstSimRam(e.target.value)}
                />
                <input
                  type="number"
                  className="text-input"
                  aria-label="Simulate VRAM GB (optional)"
                  placeholder="Simulate VRAM GB (opt.)"
                  min={0}
                  max={128}
                  step={0.5}
                  value={estSimVram}
                  onChange={(e) => setEstSimVram(e.target.value)}
                />
                <button type="submit" className="btn-primary" disabled={estimating}>
                  {estimating ? "Estimating..." : "Estimate Fit"}
                </button>
              </div>

              {estimateResult && (
                <div className="export-preview-panel">
                  <div className="telemetry-row" style={{ marginTop: 0 }}>
                    <span className={verdictPillClass(estimateResult.verdict)}>
                      {verdictLabel(estimateResult.verdict)}
                    </span>
                    <span className="phase-pill">
                      Est. RAM: {estimateResult.estimated_ram_gb ?? "?"} GB
                    </span>
                    <span className="phase-pill">
                      Budget: {estimateResult.usable_budget_gb ?? "?"} GB
                    </span>
                    <span className="phase-pill">
                      Rec. GPU Layers: {estimateResult.recommended_gpu_layers}
                    </span>
                    <span className="phase-pill">
                      Rec. Context: {estimateResult.recommended_context_length}
                    </span>
                  </div>
                  <p style={{ marginTop: "0.5rem" }}>{estimateResult.summary}</p>
                  <ul className="mode-section-list">
                    {estimateResult.reasons.map((r) => (
                      <li key={r}>{r}</li>
                    ))}
                  </ul>
                  <p className="muted-copy" style={{ marginTop: "0.45rem", fontSize: "0.76rem" }}>
                    {estimateResult.disclaimer}
                  </p>
                </div>
              )}
              {!estimateResult && overview?.advisor_disclaimer && (
                <p className="muted-copy" style={{ marginTop: "0.65rem", fontSize: "0.76rem" }}>
                  {overview.advisor_disclaimer}
                </p>
              )}
            </form>
          </div>
        )}

        {activeTab === "modes" && (
          <div className="tab-section">
            <div className="panel-head-row">
              <div>
                <h3 className="panel-title">Per-Mode Provider &amp; Model Configuration</h3>
                <p className="muted-copy">
                  Global default: <code>{overview?.mode_configs.default_provider ?? "ollama"}</code>{" "}
                  / <code>{overview?.mode_configs.default_model ?? "qwen2.5-coder:3b"}</code>. Leave
                  fields blank to inherit the global default.
                </p>
              </div>
              <div className="hero-actions">
                <button
                  type="button"
                  className="btn-secondary btn-compact"
                  onClick={() => void handleResetAllModes()}
                >
                  Reset All Modes
                </button>
                <button
                  type="button"
                  className="btn-primary btn-compact"
                  onClick={() => void handleSaveModes()}
                  disabled={savingModes}
                >
                  {savingModes ? "Saving..." : "Save Mode Settings"}
                </button>
              </div>
            </div>

            <div className="table-scroll" style={{ marginTop: "0.75rem" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Mode</th>
                    <th>Provider Override</th>
                    <th>Model Override</th>
                    <th>Effective &amp; Status</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {(overview?.mode_configs.modes ?? []).map((m) => {
                    const draft = modeDrafts[m.mode_id] ?? { provider: "", model: "" };
                    return (
                      <tr key={m.mode_id}>
                        <td>
                          <strong>{m.mode_name}</strong>
                          <div className="tree-service">{m.mode_id}</div>
                        </td>
                        <td>
                          <select
                            className="text-input"
                            aria-label={`${m.mode_name} Provider`}
                            value={draft.provider}
                            onChange={(e) =>
                              setModeDrafts((prev) => ({
                                ...prev,
                                [m.mode_id]: {
                                  ...draft,
                                  provider: e.target.value as ModeDraft["provider"],
                                },
                              }))
                            }
                          >
                            <option value="">Default ({overview?.mode_configs.default_provider})</option>
                            <option value="ollama">ollama</option>
                            <option value="llamacpp">llamacpp</option>
                          </select>
                        </td>
                        <td>
                          <input
                            type="text"
                            className="text-input"
                            aria-label={`${m.mode_name} Model`}
                            list="mode-model-datalist"
                            placeholder={`Default (${overview?.mode_configs.default_model})`}
                            value={draft.model}
                            onChange={(e) =>
                              setModeDrafts((prev) => ({
                                ...prev,
                                [m.mode_id]: { ...draft, model: e.target.value },
                              }))
                            }
                          />
                        </td>
                        <td>
                          <div>
                            <code>{m.effective_provider}</code> / <code>{m.effective_model}</code>
                          </div>
                          <div className="telemetry-row" style={{ marginTop: "0.25rem" }}>
                            <span
                              className={
                                m.available ? "phase-pill phase-pill--memory" : "phase-pill phase-pill--amber"
                              }
                            >
                              {m.available ? "Available" : "Unavailable"}
                            </span>
                            <span className={verdictPillClass(m.compatibility)}>
                              {verdictLabel(m.compatibility)}
                            </span>
                          </div>
                          <div className="tree-service">{m.availability_note}</div>
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn-secondary btn-compact"
                            disabled={!m.is_custom}
                            onClick={() => void handleResetSingleMode(m.mode_id)}
                            aria-label={`Reset ${m.mode_name} mode`}
                          >
                            Reset
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <datalist id="mode-model-datalist">
                {modelSuggestions.map((s) => (
                  <option key={s} value={s} />
                ))}
              </datalist>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
