import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  apiClient,
  type GameBuildBundlePayload,
  type GameGenre,
  type GenreTemplatePayload,
  type ProjectItem,
  type ProjectValidationPayload,
} from "../services/apiClient";

type BuilderTab = "gdd" | "files" | "remotes" | "dependencies" | "studio";

const ACTION_LABELS: Record<string, string> = {
  planned: "planned",
  created: "created",
  updated: "updated",
  kept_existing: "kept",
};

export function GameBuilderPage() {
  const [genres, setGenres] = useState<GenreTemplatePayload[]>([]);
  const [projects, setProjects] = useState<ProjectItem[]>([]);

  const [title, setTitle] = useState("Skyline Obby");
  const [genre, setGenre] = useState<GameGenre>("obby");
  const [coreConcept, setCoreConcept] = useState(
    "A multiplayer checkpoint obby with coins, cosmetic trails, and server-verified stage progression."
  );
  const [targetPlayers, setTargetPlayers] = useState(16);
  const [progressionTiers, setProgressionTiers] = useState(5);
  const [includeDatastore, setIncludeDatastore] = useState(true);
  const [includeUi, setIncludeUi] = useState(true);
  const [includeNpcs, setIncludeNpcs] = useState(false);
  const [monetizationEnabled, setMonetizationEnabled] = useState(false);
  const [targetProjectId, setTargetProjectId] = useState("");
  const [overwriteExisting, setOverwriteExisting] = useState(false);
  const [useAiEnrichment, setUseAiEnrichment] = useState(false);

  const [bundle, setBundle] = useState<GameBuildBundlePayload | null>(null);
  const [projectValidation, setProjectValidation] = useState<ProjectValidationPayload | null>(null);
  const [activeTab, setActiveTab] = useState<BuilderTab>("gdd");
  const [selectedFilePath, setSelectedFilePath] = useState<string>("");

  const [loadingMeta, setLoadingMeta] = useState(true);
  const [running, setRunning] = useState(false);
  const [validating, setValidating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const loadMetadata = useCallback(async (signal?: AbortSignal) => {
    setLoadingMeta(true);
    try {
      const [genreList, projectList] = await Promise.all([
        apiClient.listBuilderGenres(signal).catch(() => [] as GenreTemplatePayload[]),
        apiClient.listProjects(signal).catch(() => [] as ProjectItem[]),
      ]);
      setGenres(genreList);
      setProjects(projectList);
    } finally {
      setLoadingMeta(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadMetadata(controller.signal);
    return () => controller.abort();
  }, [loadMetadata]);

  const buildPayload = () => ({
    title: title.trim(),
    genre,
    core_concept: coreConcept.trim(),
    target_players: targetPlayers,
    progression_tiers: progressionTiers,
    include_datastore: includeDatastore,
    include_ui: includeUi,
    include_npcs: includeNpcs,
    monetization_enabled: monetizationEnabled,
    project_id: targetProjectId || null,
    overwrite_existing: overwriteExisting,
    use_ai_enrichment: useAiEnrichment,
  });

  const handlePreview = async (e?: FormEvent) => {
    e?.preventDefault();
    if (title.trim().length < 2 || coreConcept.trim().length < 5) {
      setError("Provide a game title (2+ chars) and core concept (5+ chars).");
      return;
    }
    setRunning(true);
    setError(null);
    setStatusMessage(null);
    setProjectValidation(null);
    try {
      const result = await apiClient.previewGameBuild(buildPayload());
      setBundle(result);
      setSelectedFilePath(result.files[0]?.path ?? "");
      setActiveTab("gdd");
      setStatusMessage(
        `Preview ready: ${result.files.length} modular files across ${result.folder_tree.length} folders (${result.validation.error_count} errors, ${result.validation.warning_count} warnings).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to preview game blueprint.");
    } finally {
      setRunning(false);
    }
  };

  const handleGenerateAndSave = async () => {
    if (title.trim().length < 2 || coreConcept.trim().length < 5) {
      setError("Provide a game title (2+ chars) and core concept (5+ chars).");
      return;
    }
    setRunning(true);
    setError(null);
    setStatusMessage(null);
    setProjectValidation(null);
    try {
      const result = await apiClient.generateGameBuild(buildPayload());
      setBundle(result);
      setSelectedFilePath(result.files[0]?.path ?? "");
      setActiveTab("files");
      const saved = result.saved_summary;
      if (saved) {
        setStatusMessage(
          `Saved to project "${saved.project_name}" (${saved.files_created} created, ${saved.files_updated} updated, ${saved.files_kept_existing} kept intact, ${saved.memories_created} memories seeded).`
        );
        if (saved.project_created) {
          setTargetProjectId(saved.project_id);
          await loadMetadata();
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save generated game workspace.");
    } finally {
      setRunning(false);
    }
  };

  const handleValidateProject = async () => {
    if (!targetProjectId) {
      setError("Select an existing project first to validate its saved files.");
      return;
    }
    setValidating(true);
    setError(null);
    setStatusMessage(null);
    try {
      const report = await apiClient.validateProjectWorkspace(targetProjectId);
      setProjectValidation(report);
      setStatusMessage(
        `Validated "${report.project_name}" (${report.luau_file_count} Luau / ${report.file_count} total files): ${report.validation.valid ? "PASS" : "ISSUES FOUND"}.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Project validation failed.");
    } finally {
      setValidating(false);
    }
  };

  const selectedFile =
    bundle?.files.find((f) => f.path === selectedFilePath) ?? bundle?.files[0] ?? null;

  return (
    <div className="page-stack">
      <section className="panel">
        <div className="panel-head-row">
          <div>
            <span className="phase-pill phase-pill--amber">
              Generated Code · Unverified in Roblox Studio
            </span>
            <h2 className="panel-title-lg">Complete Roblox Game Builder</h2>
            <p className="muted-copy">
              Produces a modular multi-file Roblox project (GDD, folder tree, strict `--!strict`
              Luau scripts, Remote contracts, DataStore layer, dependency map, validation report,
              and manual Studio checklist) without monolithic scripts. Direct Studio sync arrives
              in Phase 10.
            </p>
          </div>
          <span className="phase-pill">
            {loadingMeta ? "Loading Templates..." : `${genres.length || 7} Genre Templates`}
          </span>
        </div>

        {statusMessage && <p className="success-note">{statusMessage}</p>}
        {error && (
          <p className="error-note" role="alert">
            {error}
          </p>
        )}
      </section>

      <section className="two-col-grid">
        <article className="panel">
          <h3 className="panel-title">Game Specification &amp; Iterative Options</h3>
          <form className="memory-form" onSubmit={(e) => void handlePreview(e)}>
            <label htmlFor="builder-title" className="field-label">
              Game Title
            </label>
            <input
              id="builder-title"
              type="text"
              className="text-input"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Skyline Obby"
              disabled={running}
            />

            <label htmlFor="builder-genre" className="field-label">
              Genre Blueprint
            </label>
            <select
              id="builder-genre"
              className="text-input"
              value={genre}
              onChange={(e) => setGenre(e.target.value as GameGenre)}
              disabled={running}
            >
              {genres.length > 0 ? (
                genres.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.label}
                  </option>
                ))
              ) : (
                <>
                  <option value="obby">Obby (Obstacle Course)</option>
                  <option value="simulator">Simulator</option>
                  <option value="tycoon">Tycoon</option>
                  <option value="rpg">Action RPG</option>
                  <option value="arena">Multiplayer Arena</option>
                  <option value="survival">Survival Waves</option>
                  <option value="custom">Custom Roblox Experience</option>
                </>
              )}
            </select>

            <label htmlFor="builder-concept" className="field-label">
              Core Concept &amp; Goals
            </label>
            <textarea
              id="builder-concept"
              className="code-textarea"
              rows={3}
              value={coreConcept}
              onChange={(e) => setCoreConcept(e.target.value)}
              disabled={running}
            />

            <div className="form-row-inline">
              <div className="field-stack">
                <label htmlFor="builder-players" className="field-label">
                  Target Players
                </label>
                <input
                  id="builder-players"
                  type="number"
                  min={1}
                  max={100}
                  className="text-input"
                  value={targetPlayers}
                  onChange={(e) => setTargetPlayers(Number(e.target.value) || 12)}
                  disabled={running}
                />
              </div>
              <div className="field-stack">
                <label htmlFor="builder-tiers" className="field-label">
                  Progression Tiers
                </label>
                <input
                  id="builder-tiers"
                  type="number"
                  min={2}
                  max={20}
                  className="text-input"
                  value={progressionTiers}
                  onChange={(e) => setProgressionTiers(Number(e.target.value) || 5)}
                  disabled={running}
                />
              </div>
            </div>

            <label htmlFor="builder-project" className="field-label">
              Target Project Workspace (Save / Iterate)
            </label>
            <select
              id="builder-project"
              className="text-input"
              value={targetProjectId}
              onChange={(e) => setTargetProjectId(e.target.value)}
              disabled={running || validating}
            >
              <option value="">Create new project on Save</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                  {p.genre ? ` · ${p.genre}` : ""}
                </option>
              ))}
            </select>

            <div className="builder-toggles">
              <label className="rag-toggle">
                <input
                  type="checkbox"
                  checked={includeDatastore}
                  onChange={(e) => setIncludeDatastore(e.target.checked)}
                />
                <span>Include DataStoreService persistence</span>
              </label>
              <label className="rag-toggle">
                <input
                  type="checkbox"
                  checked={includeUi}
                  onChange={(e) => setIncludeUi(e.target.checked)}
                />
                <span>Include StarterGui HUDController</span>
              </label>
              <label className="rag-toggle">
                <input
                  type="checkbox"
                  checked={includeNpcs}
                  onChange={(e) => setIncludeNpcs(e.target.checked)}
                />
                <span>Include PathfindingService NpcService</span>
              </label>
              <label className="rag-toggle">
                <input
                  type="checkbox"
                  checked={monetizationEnabled}
                  onChange={(e) => setMonetizationEnabled(e.target.checked)}
                />
                <span>Include ethical monetization plan</span>
              </label>
              <label className="rag-toggle">
                <input
                  type="checkbox"
                  checked={overwriteExisting}
                  onChange={(e) => setOverwriteExisting(e.target.checked)}
                />
                <span>Overwrite existing project files (off = iterative safe mode)</span>
              </label>
              <label className="rag-toggle">
                <input
                  type="checkbox"
                  checked={useAiEnrichment}
                  onChange={(e) => setUseAiEnrichment(e.target.checked)}
                />
                <span>Optional local AI polish notes (if provider online)</span>
              </label>
            </div>

            <div className="hero-actions" style={{ marginTop: "0.6rem" }}>
              <button type="submit" className="btn-primary" disabled={running}>
                {running ? "Building..." : "Preview Blueprint"}
              </button>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => void handleGenerateAndSave()}
                disabled={running}
              >
                Save to Project Workspace
              </button>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => void handleValidateProject()}
                disabled={validating || !targetProjectId}
              >
                {validating ? "Validating..." : "Validate Project"}
              </button>
            </div>
          </form>
        </article>

        <article className="panel">
          <h3 className="panel-title">Architecture Summary &amp; Status</h3>
          {bundle ? (
            <>
              <div className="telemetry-row" style={{ marginTop: 0 }}>
                <span className="phase-pill">{bundle.files.length} files</span>
                <span className="phase-pill">{bundle.remotes.length} remotes</span>
                <span className="phase-pill">{bundle.dependencies.length} deps</span>
                <span
                  className={`phase-pill ${
                    bundle.validation.valid ? "" : "phase-pill--amber"
                  }`}
                >
                  {bundle.validation.valid
                    ? "Validation: PASS"
                    : `Errors: ${bundle.validation.error_count}`}
                </span>
                <span className="phase-pill">Mode: {bundle.generation_mode}</span>
              </div>

              {bundle.ai_enrichment.status !== "not_requested" && (
                <p
                  className={
                    bundle.ai_enrichment.status === "applied"
                      ? "success-note"
                      : "muted-copy"
                  }
                  style={{ marginTop: "0.6rem" }}
                >
                  AI Enrichment ({bundle.ai_enrichment.status}): {bundle.ai_enrichment.notes}
                </p>
              )}

              <h4 className="panel-title" style={{ marginTop: "1rem" }}>
                Generated Folder Topology
              </h4>
              <pre className="code-block">{bundle.folder_tree.join("\n")}</pre>
            </>
          ) : (
            <p className="muted-copy">
              Click <strong>Preview Blueprint</strong> to inspect a complete modular Roblox game
              architecture, or <strong>Save to Project Workspace</strong> to persist generated files
              and project memories into SQLite.
            </p>
          )}

          {projectValidation && (
            <div style={{ marginTop: "1rem" }}>
              <h4 className="panel-title">
                Saved Project Validation: {projectValidation.project_name}
              </h4>
              <p className="muted-copy">
                {projectValidation.luau_file_count} Luau / {projectValidation.file_count} total
                files — {projectValidation.validation.error_count} errors,{" "}
                {projectValidation.validation.warning_count} warnings (unverified in Studio).
              </p>
            </div>
          )}
        </article>
      </section>

      {bundle && (
        <section className="panel" aria-label="Game builder inspector">
          <div className="builder-tabs" role="tablist">
            {(
              [
                ["gdd", "GDD & Loop"],
                ["files", `Files (${bundle.files.length})`],
                ["remotes", "Remotes & DataStore"],
                ["dependencies", "Dependencies & Validation"],
                ["studio", "Studio Checklist & Citations"],
              ] as Array<[BuilderTab, string]>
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

          {activeTab === "gdd" && (
            <div className="two-col-grid" style={{ marginTop: "0.9rem" }}>
              <div>
                <h4 className="panel-title">Core Gameplay Loop</h4>
                <ol className="mode-section-list">
                  {bundle.gdd.core_loop.map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                </ol>
                <h4 className="panel-title" style={{ marginTop: "0.85rem" }}>
                  Mechanics
                </h4>
                <ul className="capability-list">
                  {bundle.gdd.mechanics.map((m) => (
                    <li key={m}>{m}</li>
                  ))}
                </ul>
              </div>
              <div>
                <h4 className="panel-title">Progression Tiers</h4>
                <ul className="capability-list">
                  {bundle.gdd.progression.map((p) => (
                    <li key={p}>{p}</li>
                  ))}
                </ul>
                <h4 className="panel-title" style={{ marginTop: "0.85rem" }}>
                  Economy &amp; UI Map
                </h4>
                <ul className="capability-list">
                  {bundle.gdd.economy.map((e) => (
                    <li key={e}>{e}</li>
                  ))}
                  {bundle.gdd.ui_map.map((u) => (
                    <li key={u}>{u}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {activeTab === "files" && (
            <div className="editor-split" style={{ marginTop: "0.9rem" }}>
              <ul className="tree-list">
                {bundle.files.map((f) => (
                  <li key={f.path}>
                    <button
                      type="button"
                      className={`tree-item ${
                        selectedFile?.path === f.path ? "tree-item--active" : ""
                      }`}
                      onClick={() => setSelectedFilePath(f.path)}
                    >
                      <span className="tree-service">
                        {f.script_type} · {ACTION_LABELS[f.action] ?? f.action} · {f.line_count}L
                      </span>
                      <span className="tree-path">{f.path}</span>
                    </button>
                  </li>
                ))}
              </ul>
              <article className="panel" style={{ minWidth: 0 }}>
                {selectedFile && (
                  <>
                    <div className="panel-head-row">
                      <div>
                        <span className="phase-pill">{selectedFile.script_type}</span>
                        <h4 className="panel-title" style={{ marginTop: "0.35rem" }}>
                          {selectedFile.path}
                        </h4>
                        <p className="muted-copy">{selectedFile.role}</p>
                      </div>
                      <span className="phase-pill phase-pill--amber">Unverified in Studio</span>
                    </div>
                    <pre className="code-block">{selectedFile.content}</pre>
                  </>
                )}
              </article>
            </div>
          )}

          {activeTab === "remotes" && (
            <div className="page-stack" style={{ marginTop: "0.9rem" }}>
              <div className="table-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Type</th>
                      <th>Direction</th>
                      <th>Cooldown</th>
                      <th>Payload / Validation</th>
                    </tr>
                  </thead>
                  <tbody>
                    {bundle.remotes.map((r) => (
                      <tr key={r.name}>
                        <td><code>{r.name}</code></td>
                        <td>{r.remote_type}</td>
                        <td>{r.direction}</td>
                        <td>{r.cooldown_seconds}s</td>
                        <td>
                          <div><code>{r.payload_schema}</code></div>
                          <div className="muted-copy">{r.validation_rules.join(" · ")}</div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div>
                <h4 className="panel-title">
                  DataStore Schema ({bundle.datastore.enabled ? bundle.datastore.store_name : "Disabled"})
                </h4>
                {bundle.datastore.enabled ? (
                  <p className="muted-copy">
                    v{bundle.datastore.schema_version} · {bundle.datastore.retry_attempts} retries
                    · autosave {bundle.datastore.autosave_seconds}s · Triggers:{" "}
                    {bundle.datastore.save_triggers.join(", ")}
                  </p>
                ) : (
                  <p className="muted-copy">
                    DataStore disabled; generated EconomyService runs with in-memory player profiles.
                  </p>
                )}
              </div>
            </div>
          )}

          {activeTab === "dependencies" && (
            <div className="page-stack" style={{ marginTop: "0.9rem" }}>
              <div>
                <h4 className="panel-title">
                  Validation Checks ({bundle.validation.error_count} errors,{" "}
                  {bundle.validation.warning_count} warnings)
                </h4>
                <div className="tag-cloud">
                  {bundle.validation.checks_run.map((chk) => (
                    <span key={chk} className="phase-pill">
                      {chk}
                    </span>
                  ))}
                </div>
                {bundle.validation.issues.length > 0 && (
                  <ul className="capability-list">
                    {bundle.validation.issues.map((issue, idx) => (
                      <li key={`${issue.code}-${idx}`}>
                        [{issue.severity}] {issue.code}: {issue.message}
                        {issue.path ? ` (${issue.path})` : ""}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="table-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>From</th>
                      <th>Depends On</th>
                      <th>Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {bundle.dependencies.map((edge, idx) => (
                      <tr key={`${edge.from_path}-${edge.to_path}-${idx}`}>
                        <td><code>{edge.from_path}</code></td>
                        <td><code>{edge.to_path}</code></td>
                        <td>{edge.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === "studio" && (
            <div className="page-stack" style={{ marginTop: "0.9rem" }}>
              <div>
                <h4 className="panel-title">Manual Roblox Studio Integration Checklist</h4>
                <ol className="mode-section-list">
                  {bundle.studio_instructions.map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                </ol>
              </div>
              {bundle.knowledge_citations.length > 0 && (
                <div>
                  <h4 className="panel-title">Local Knowledge Engine Citations</h4>
                  <div className="citation-row">
                    {bundle.knowledge_citations.map((c) => (
                      <span
                        key={c.chunk_id}
                        className="phase-pill"
                        title={`${c.title} — ${c.heading} (${c.source_path})`}
                      >
                        {c.citation_id} · {c.domain}: {c.heading}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
