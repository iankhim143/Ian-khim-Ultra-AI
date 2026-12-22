import { useCallback, useEffect, useState } from "react";
import {
  apiClient,
  type ConflictResolution,
  type LuauValidationReportPayload,
  type ProjectItem,
  type StudioBridgeStatusPayload,
  type StudioEnablePayload,
  type StudioSyncApplyPayload,
  type StudioSyncPreviewPayload,
} from "../services/apiClient";
import { triggerBrowserDownload } from "../utils/robloxTree";

type StudioTab = "bridge" | "sync" | "validator";

interface StudioPageProps {
  selectedProjectId?: string | null;
  onSelectProject?: (projectId: string | null) => void;
}

function stateBadgeClass(state: string): string {
  if (state === "connected") return "phase-pill phase-pill--memory";
  if (state === "waiting_for_studio") return "phase-pill phase-pill--amber";
  return "phase-pill";
}

function stateLabel(state: string): string {
  switch (state) {
    case "connected":
      return "Studio Connected";
    case "waiting_for_studio":
      return "Waiting for Studio";
    case "disconnected":
      return "Disconnected";
    default:
      return "Bridge Disabled";
  }
}

export function StudioPage({ selectedProjectId, onSelectProject }: StudioPageProps) {
  const [activeTab, setActiveTab] = useState<StudioTab>("bridge");
  const [status, setStatus] = useState<StudioBridgeStatusPayload | null>(null);
  const [pairingInfo, setPairingInfo] = useState<StudioEnablePayload | null>(null);
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [internalProjectId, setInternalProjectId] = useState<string | null>(null);
  const projectId = selectedProjectId !== undefined ? selectedProjectId : internalProjectId;

  const setProjectId = useCallback(
    (next: string | null) => {
      if (onSelectProject) {
        onSelectProject(next);
      } else {
        setInternalProjectId(next);
      }
    },
    [onSelectProject]
  );

  const [includeDocs, setIncludeDocs] = useState(false);
  const [preview, setPreview] = useState<StudioSyncPreviewPayload | null>(null);
  const [selectedPaths, setSelectedPaths] = useState<Record<string, boolean>>({});
  const [resolutions, setResolutions] = useState<Record<string, ConflictResolution>>({});
  const [applyResult, setApplyResult] = useState<StudioSyncApplyPayload | null>(null);
  const [validation, setValidation] = useState<LuauValidationReportPayload | null>(null);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAll = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const [st, projs] = await Promise.all([
          apiClient.getStudioStatus(signal),
          apiClient.listProjects(signal),
        ]);
        setStatus(st);
        setProjects(projs);
        if (selectedProjectId === undefined) {
          setInternalProjectId((prev) =>
            prev && projs.some((p) => p.id === prev) ? prev : projs[0]?.id ?? null
          );
        } else if (
          onSelectProject &&
          (!selectedProjectId || !projs.some((p) => p.id === selectedProjectId))
        ) {
          onSelectProject(projs[0]?.id ?? null);
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load Studio Bridge status.");
      } finally {
        setLoading(false);
      }
    },
    [onSelectProject, selectedProjectId]
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadAll(controller.signal);
    return () => controller.abort();
  }, [loadAll]);

  const handleEnableBridge = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const enabled = await apiClient.enableStudioBridge();
      setPairingInfo(enabled);
      const updatedStatus = await apiClient.getStudioStatus();
      setStatus(updatedStatus);
      setNotice("Local Studio Bridge enabled. Copy the pairing token into the Roblox Studio plugin.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to enable Studio Bridge.");
    } finally {
      setBusy(false);
    }
  };

  const handleDisconnect = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const next = await apiClient.disconnectStudioBridge();
      setStatus(next);
      setPairingInfo(null);
      setNotice("Studio Bridge disconnected and pairing token revoked.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to disconnect Studio Bridge.");
    } finally {
      setBusy(false);
    }
  };

  const handleDownloadPlugin = async () => {
    setError(null);
    try {
      const result = await apiClient.downloadStudioPluginScript();
      triggerBrowserDownload(result.blob, result.filename);
      setNotice(`Downloaded ${result.filename}. Place it in your Roblox Studio Plugins folder.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to download Studio plugin script.");
    }
  };

  const handlePreviewSync = async () => {
    if (!projectId) return;
    setBusy(true);
    setError(null);
    setApplyResult(null);
    try {
      const res = await apiClient.previewStudioSync(projectId, includeDocs);
      setPreview(res);
      const nextSel: Record<string, boolean> = {};
      const nextRes: Record<string, ConflictResolution> = {};
      for (const item of res.items) {
        nextSel[item.path] = item.action === "create" || item.action === "update";
        if (item.action === "conflict") {
          nextRes[item.path] = "skip";
        }
      }
      setSelectedPaths(nextSel);
      setResolutions(nextRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to preview sync changes.");
    } finally {
      setBusy(false);
    }
  };

  const handleApplySync = async () => {
    if (!projectId || !preview) return;
    const approved = Object.entries(selectedPaths)
      .filter(([, checked]) => checked)
      .map(([path]) => path);
    if (approved.length === 0) {
      setError("Select at least one file to approve before syncing.");
      return;
    }
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiClient.applyStudioSync(projectId, {
        user_approved: true,
        approved_paths: approved,
        conflict_resolutions: resolutions,
        include_docs: includeDocs,
      });
      setApplyResult(res);
      setNotice(res.summary);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to prepare approved sync payload.");
    } finally {
      setBusy(false);
    }
  };

  const handleCopyProjectId = async (targetId: string) => {
    setError(null);
    try {
      await navigator.clipboard.writeText(targetId);
      setNotice(`Copied Project ID: ${targetId}`);
    } catch {
      setNotice(`Project ID: ${targetId}`);
    }
  };

  const handleValidate = async () => {
    if (!projectId) return;
    setBusy(true);
    setError(null);
    try {
      const report = await apiClient.validateProjectLuauForStudio(projectId);
      setValidation(report);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run static Luau validation.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="page-stack">
      <section className="panel">
        <div className="panel-head-row">
          <div>
            <span className="phase-pill">Phase 10 · Authorized Local Bridge</span>
            <h2 className="panel-title-lg">Roblox Studio Integration</h2>
            <p className="muted-copy">
              Localhost-only pairing bridge for safely previewing, validating, and manually syncing
              project scripts into Roblox Studio via the companion plugin. Scripts are never
              executed automatically.
            </p>
          </div>
          <div className="hero-actions">
            <select
              className="text-input"
              aria-label="Target Roblox Project"
              style={{ minWidth: "200px" }}
              value={projectId ?? ""}
              onChange={(e) => {
                setProjectId(e.target.value || null);
                setPreview(null);
                setValidation(null);
                setApplyResult(null);
              }}
              disabled={loading || projects.length === 0}
            >
              {projects.length === 0 ? (
                <option value="">No projects yet</option>
              ) : (
                projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.status})
                  </option>
                ))
              )}
            </select>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => void loadAll()}
              disabled={loading}
            >
              Refresh Status
            </button>
          </div>
        </div>

        <div className="telemetry-row">
          <span className={stateBadgeClass(status?.state ?? "disabled")}>
            {stateLabel(status?.state ?? "disabled")}
          </span>
          <span className="phase-pill">Localhost Only (127.0.0.1)</span>
          <span className="phase-pill phase-pill--amber">Studio Execution: Unverified</span>
          {projectId && (
            <>
              <span className="phase-pill">
                Project ID: <code>{projectId}</code>
              </span>
              <button
                type="button"
                className="btn-secondary btn-compact"
                onClick={() => void handleCopyProjectId(projectId)}
                aria-label="Copy Project ID"
              >
                Copy ID
              </button>
            </>
          )}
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
        <div className="builder-tabs" role="tablist" aria-label="Studio integration tabs">
          {(
            [
              ["bridge", "Bridge & Setup"],
              ["sync", "Sync Preview"],
              ["validator", "Luau Validator"],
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

        {activeTab === "bridge" && (
          <div className="tab-section">
            <div className="two-col-grid">
              <article>
                <h3 className="panel-title">Connection Controls</h3>
                <div className="hero-actions" style={{ marginTop: "0.75rem" }}>
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={() => void handleEnableBridge()}
                    disabled={busy}
                  >
                    {status?.bridge_enabled ? "Rotate Pairing Token" : "Enable Local Bridge"}
                  </button>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => void handleDisconnect()}
                    disabled={busy || (!status?.bridge_enabled && !status?.connected)}
                  >
                    Disconnect
                  </button>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => void handleDownloadPlugin()}
                  >
                    Download Studio Plugin (.lua)
                  </button>
                </div>

                {pairingInfo && (
                  <div className="export-box">
                    <span className="field-label">One-Time Pairing Token (paste into Roblox Studio)</span>
                    <pre className="code-block" style={{ marginTop: "0.4rem" }}>
                      {pairingInfo.pairing_token}
                    </pre>
                    <p className="muted-copy" style={{ marginTop: "0.4rem", fontSize: "0.76rem" }}>
                      Endpoint: <code>{pairingInfo.localhost_url}</code> · {pairingInfo.expires_note}
                    </p>
                  </div>
                )}

                <dl className="kv-list" style={{ marginTop: "0.85rem" }}>
                  <dt>Connection State</dt>
                  <dd>{stateLabel(status?.state ?? "disabled")}</dd>
                  <dt>Active Client</dt>
                  <dd>{status?.session?.client_name ?? "None connected"}</dd>
                  <dt>Plugin Version</dt>
                  <dd>{status?.session?.plugin_version ?? "—"}</dd>
                  <dt>Last Heartbeat</dt>
                  <dd>{status?.session?.last_heartbeat_at ?? "—"}</dd>
                  <dt>Last Sync</dt>
                  <dd>
                    {status?.last_sync?.applied_at
                      ? `${status.last_sync.written_count ?? 0} file(s) prepared (${status.last_sync.project_name ?? ""})`
                      : "None yet"}
                  </dd>
                </dl>
              </article>

              <article>
                <h3 className="panel-title">Setup Instructions</h3>
                <ol className="mode-section-list" style={{ marginTop: "0.55rem" }}>
                  {(status?.setup_instructions ?? []).map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                </ol>

                <h4 className="panel-title" style={{ marginTop: "0.95rem" }}>Security Guarantees</h4>
                <ul className="mode-section-list" style={{ marginTop: "0.45rem" }}>
                  {(status?.security_notes ?? []).map((note) => (
                    <li key={note}>{note}</li>
                  ))}
                </ul>
              </article>
            </div>
          </div>
        )}

        {activeTab === "sync" && (
          <div className="tab-section">
            <div className="panel-head-row">
              <div>
                <h3 className="panel-title">Dry-Run Sync Preview &amp; Conflict Resolution</h3>
                <p className="muted-copy">
                  Preview changes before approving any file write. Studio-only files are preserved
                  and never deleted automatically.
                </p>
              </div>
              <div className="hero-actions">
                <label className="rag-toggle">
                  <input
                    type="checkbox"
                    checked={includeDocs}
                    onChange={(e) => setIncludeDocs(e.target.checked)}
                  />
                  <span>Include docs/</span>
                </label>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => void handlePreviewSync()}
                  disabled={!projectId || busy}
                >
                  Preview Changes
                </button>
                <button
                  type="button"
                  className="btn-primary"
                  onClick={() => void handleApplySync()}
                  disabled={!projectId || !preview || busy}
                >
                  Approve &amp; Prepare Sync
                </button>
              </div>
            </div>

            {preview && (
              <>
                <div className="telemetry-row">
                  <span className="phase-pill">Create: {preview.create_count}</span>
                  <span className="phase-pill">Update: {preview.update_count}</span>
                  <span className="phase-pill phase-pill--amber">
                    Conflicts: {preview.conflict_count}
                  </span>
                  <span className="phase-pill">Unchanged: {preview.unchanged_count}</span>
                  <span className="phase-pill">Studio-only: {preview.studio_only_count}</span>
                </div>

                <div className="table-scroll" style={{ marginTop: "0.75rem" }}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Approve</th>
                        <th>Path</th>
                        <th>Type</th>
                        <th>Action</th>
                        <th>Resolution</th>
                      </tr>
                    </thead>
                    <tbody>
                      {preview.items.map((item) => (
                        <tr key={item.path}>
                          <td>
                            <input
                              type="checkbox"
                              aria-label={`Approve ${item.path}`}
                              disabled={item.action === "unchanged" || item.action === "studio_only"}
                              checked={Boolean(selectedPaths[item.path])}
                              onChange={(e) =>
                                setSelectedPaths((prev) => ({
                                  ...prev,
                                  [item.path]: e.target.checked,
                                }))
                              }
                            />
                          </td>
                          <td>
                            <code>{item.path}</code>
                            <div className="tree-service">{item.reason}</div>
                          </td>
                          <td>{item.script_type}</td>
                          <td>
                            <span
                              className={
                                item.action === "conflict"
                                  ? "phase-pill phase-pill--amber"
                                  : item.action === "create"
                                    ? "phase-pill phase-pill--memory"
                                    : "phase-pill"
                              }
                            >
                              {item.action}
                            </span>
                          </td>
                          <td>
                            {item.action === "conflict" ? (
                              <select
                                className="text-input"
                                aria-label={`Conflict resolution for ${item.path}`}
                                value={resolutions[item.path] ?? "skip"}
                                onChange={(e) =>
                                  setResolutions((prev) => ({
                                    ...prev,
                                    [item.path]: e.target.value as ConflictResolution,
                                  }))
                                }
                              >
                                <option value="skip">Skip</option>
                                <option value="keep_studio">Keep Studio</option>
                                <option value="overwrite_studio">Overwrite Studio</option>
                              </select>
                            ) : (
                              "—"
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="muted-copy" style={{ marginTop: "0.55rem", fontSize: "0.76rem" }}>
                  {preview.disclaimer}
                </p>
              </>
            )}

            {applyResult && (
              <div className="export-box">
                <strong>{applyResult.summary}</strong>
                <p className="muted-copy" style={{ marginTop: "0.35rem", fontSize: "0.78rem" }}>
                  Files ready: {applyResult.files_to_write.length} · Skipped:{" "}
                  {applyResult.skipped_paths.length} · Auto-executed: No
                </p>
              </div>
            )}
          </div>
        )}

        {activeTab === "validator" && (
          <div className="tab-section">
            <div className="panel-head-row">
              <div>
                <h3 className="panel-title">Static Luau &amp; Architecture Validator</h3>
                <p className="muted-copy">
                  Runs automated static checks (syntax delimiters, missing modules, remote
                  references, client/server boundaries). Distinct from actual Roblox Studio runtime
                  testing.
                </p>
              </div>
              <button
                type="button"
                className="btn-primary"
                onClick={() => void handleValidate()}
                disabled={!projectId || busy}
              >
                Run Static Validation
              </button>
            </div>

            {validation && (
              <div style={{ marginTop: "0.85rem" }}>
                <div className="telemetry-row" style={{ marginTop: 0 }}>
                  <span
                    className={
                      validation.valid
                        ? "phase-pill phase-pill--memory"
                        : "phase-pill phase-pill--danger"
                    }
                  >
                    {validation.valid ? "Static Checks Passed" : "Static Errors Found"}
                  </span>
                  <span className="phase-pill">Errors: {validation.error_count}</span>
                  <span className="phase-pill phase-pill--amber">
                    Warnings: {validation.warning_count}
                  </span>
                  <span className="phase-pill">Info: {validation.info_count}</span>
                  <span className="phase-pill">Check Kind: {validation.check_kind}</span>
                  <span className="phase-pill phase-pill--amber">
                    Studio Verified: {validation.studio_execution_verified ? "Yes" : "No"}
                  </span>
                </div>

                {validation.issues.length > 0 ? (
                  <ul className="memory-list">
                    {validation.issues.map((issue, idx) => (
                      <li key={`${issue.code}-${idx}`} className="memory-card">
                        <span
                          className={
                            issue.severity === "error"
                              ? "phase-pill phase-pill--danger"
                              : issue.severity === "warning"
                                ? "phase-pill phase-pill--amber"
                                : "phase-pill"
                          }
                        >
                          {issue.severity}
                        </span>{" "}
                        <code>{issue.code}</code>
                        {issue.path && (
                          <>
                            {" "}
                            · <code>{issue.path}{issue.line ? `:${issue.line}` : ""}</code>
                          </>
                        )}
                        <p className="muted-copy" style={{ marginTop: "0.3rem" }}>
                          {issue.message}
                        </p>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="success-note" style={{ marginTop: "0.75rem" }}>
                    No static issues detected across {validation.luau_file_count} Luau file(s).
                  </p>
                )}

                <p className="muted-copy" style={{ marginTop: "0.75rem", fontSize: "0.76rem" }}>
                  {validation.disclaimer}
                </p>
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
