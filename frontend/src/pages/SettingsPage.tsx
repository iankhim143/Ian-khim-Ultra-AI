import { FormEvent, useCallback, useEffect, useState } from "react";
import { env } from "../config/env";
import type { BackendStatusState } from "../hooks/useBackendStatus";
import { apiClient } from "../services/apiClient";

export function SettingsPage({ backend }: { backend: BackendStatusState }) {
  const { systemInfo, health, refresh, connection } = backend;

  const [defaultModel, setDefaultModel] = useState("qwen2.5-coder:3b");
  const [inferenceProvider, setInferenceProvider] = useState("ollama");
  const [inferenceThreads, setInferenceThreads] = useState("4");
  const [contextLength, setContextLength] = useState("4096");
  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadPersistedSettings = useCallback(async () => {
    try {
      const res = await apiClient.getSettings();
      if (res.settings.default_model) setDefaultModel(res.settings.default_model);
      if (res.settings.inference_provider) setInferenceProvider(res.settings.inference_provider);
      if (res.settings.inference_threads) setInferenceThreads(res.settings.inference_threads);
      if (res.settings.inference_context_length) {
        setContextLength(res.settings.inference_context_length);
      }
    } catch {
      // Backend may be offline in isolated preview; keep defaults cleanly.
    }
  }, []);

  useEffect(() => {
    void loadPersistedSettings();
  }, [loadPersistedSettings]);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setStatusMessage(null);
    try {
      await apiClient.updateSettings({
        default_model: defaultModel.trim(),
        inference_provider: inferenceProvider,
        inference_threads: inferenceThreads.trim(),
        inference_context_length: contextLength.trim(),
      });
      setStatusMessage("Preferences saved to SQLite.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save settings.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="page-stack">
      <section className="panel">
        <div className="panel-head-row">
          <div>
            <span className="phase-pill">Phase 3 · SQLite Live</span>
            <h2 className="panel-title-lg">Runtime &amp; Deployment Configuration</h2>
            <p className="muted-copy">
              Live sanitized view from <code>/api/v1/system/info</code>. Secrets are never exposed to
              the browser.
            </p>
          </div>
          <button
            type="button"
            className="btn-secondary"
            onClick={refresh}
            disabled={connection === "loading"}
          >
            Refresh Config
          </button>
        </div>

        <dl className="kv-list">
          <dt>Frontend API Base URL</dt>
          <dd>{env.apiBaseUrl}</dd>
          <dt>Backend Status</dt>
          <dd>{health ? `${health.status} (${health.phase})` : "offline"}</dd>
          <dt>SQLite Database</dt>
          <dd>{systemInfo?.database_ready ? "Ready (WAL mode)" : "unavailable"}</dd>
          <dt>Deployment Mode</dt>
          <dd>{systemInfo?.deployment_mode ?? "unavailable"}</dd>
          <dt>Environment</dt>
          <dd>{systemInfo?.environment ?? "unavailable"}</dd>
          <dt>Python Runtime</dt>
          <dd>{systemInfo?.python_version ?? "unavailable"}</dd>
          <dt>Host Platform</dt>
          <dd>{systemInfo?.platform ?? "unavailable"}</dd>
          <dt>Server Token Configured</dt>
          <dd>
            {systemInfo
              ? systemInfo.server_token_configured
                ? "Yes (value masked on server)"
                : "No"
              : "unavailable"}
          </dd>
        </dl>
      </section>

      <section className="panel">
        <h3 className="panel-title">Persistent Local Preferences</h3>
        <p className="muted-copy">
          Stored in SQLite (<code>/api/v1/settings</code>). Secret keys remain restricted to server{" "}
          <code>.env</code> configuration.
        </p>

        {error && <p className="error-note" role="alert">{error}</p>}
        {statusMessage && <p className="success-note">{statusMessage}</p>}

        <form className="settings-form" onSubmit={(e) => void handleSave(e)}>
          <label className="field-stack">
            <span className="field-label">Inference Adapter</span>
            <select
              className="text-input"
              aria-label="Inference Adapter"
              value={inferenceProvider}
              onChange={(e) => setInferenceProvider(e.target.value)}
            >
              <option value="ollama">ollama</option>
              <option value="llamacpp">llamacpp</option>
            </select>
          </label>

          <label className="field-stack">
            <span className="field-label">Default Model</span>
            <input
              type="text"
              className="text-input"
              aria-label="Default Model"
              value={defaultModel}
              onChange={(e) => setDefaultModel(e.target.value)}
              required
            />
          </label>

          <label className="field-stack">
            <span className="field-label">CPU Threads</span>
            <input
              type="number"
              min={1}
              max={64}
              className="text-input"
              aria-label="CPU Threads"
              value={inferenceThreads}
              onChange={(e) => setInferenceThreads(e.target.value)}
              required
            />
          </label>

          <label className="field-stack">
            <span className="field-label">Context Length</span>
            <input
              type="number"
              min={512}
              max={32768}
              className="text-input"
              aria-label="Context Length"
              value={contextLength}
              onChange={(e) => setContextLength(e.target.value)}
              required
            />
          </label>

          <div>
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? "Saving..." : "Save Settings"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
