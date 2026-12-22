import { FormEvent, KeyboardEvent, useCallback, useEffect, useMemo, useState } from "react";
import { LuauCodeHighlighter } from "../components/LuauCodeHighlighter";
import {
  apiClient,
  type ProjectFileItem,
  type ProjectItem,
  type ProjectValidationPayload,
  type ScriptType,
} from "../services/apiClient";
import {
  buildRobloxExplorerTree,
  scriptTypeBadge,
  triggerBrowserDownload,
  type RobloxTreeNode,
} from "../utils/robloxTree";

interface EditorPageProps {
  selectedProjectId?: string | null;
  onSelectProject?: (projectId: string | null) => void;
}

const ROBLOX_SERVICES = [
  "ReplicatedStorage",
  "ServerScriptService",
  "ServerStorage",
  "StarterPlayer",
  "StarterGui",
  "Workspace",
  "docs",
];

const SCRIPT_TYPES: ScriptType[] = ["ModuleScript", "Script", "LocalScript", "Markdown", "JSON"];

function defaultTemplate(scriptType: ScriptType, path: string): string {
  if (scriptType === "Markdown") {
    return `# ${path.split("/").pop() ?? "Document"}\n\nNotes for this Roblox project.\n`;
  }
  if (scriptType === "JSON") {
    return "{\n  \"version\": 1\n}\n";
  }
  return `--!strict\n-- ${path}\n-- Generated in IANKHIM ULTRA (unverified until tested in Roblox Studio)\n\nlocal Module = {}\n\nreturn Module\n`;
}

export function EditorPage({ selectedProjectId, onSelectProject }: EditorPageProps) {
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [internalProjectId, setInternalProjectId] = useState<string | null>(null);
  const activeProjectId =
    selectedProjectId !== undefined ? selectedProjectId : internalProjectId;

  const setActiveProjectId = useCallback(
    (next: string | null) => {
      if (onSelectProject) {
        onSelectProject(next);
      } else {
        setInternalProjectId(next);
      }
    },
    [onSelectProject]
  );

  const [files, setFiles] = useState<ProjectFileItem[]>([]);
  const [selectedFileId, setSelectedFileId] = useState<string | null>(null);
  const [draftContent, setDraftContent] = useState("");
  const [draftPath, setDraftPath] = useState("");
  const [draftService, setDraftService] = useState("ServerScriptService");
  const [draftScriptType, setDraftScriptType] = useState<ScriptType>("ModuleScript");
  const [viewMode, setViewMode] = useState<"edit" | "highlight">("edit");
  const [treeFilter, setTreeFilter] = useState("");
  const [collapsedFolders, setCollapsedFolders] = useState<Record<string, boolean>>({});

  // New file form
  const [showNewFile, setShowNewFile] = useState(false);
  const [newPath, setNewPath] = useState("ServerScriptService/Services/NewService.luau");
  const [newService, setNewService] = useState("ServerScriptService");
  const [newScriptType, setNewScriptType] = useState<ScriptType>("ModuleScript");

  const [loadingProjects, setLoadingProjects] = useState(true);
  const [loadingFiles, setLoadingFiles] = useState(false);
  const [saving, setSaving] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [validating, setValidating] = useState(false);
  const [validation, setValidation] = useState<ProjectValidationPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadProjects = useCallback(
    async (signal?: AbortSignal) => {
      setLoadingProjects(true);
      setError(null);
      try {
        const items = await apiClient.listProjects(signal);
        setProjects(items);
        if (selectedProjectId === undefined) {
          setInternalProjectId((prev) =>
            prev && items.some((p) => p.id === prev) ? prev : items[0]?.id ?? null
          );
        } else if (
          onSelectProject &&
          (!selectedProjectId || !items.some((p) => p.id === selectedProjectId))
        ) {
          onSelectProject(items[0]?.id ?? null);
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load projects.");
      } finally {
        setLoadingProjects(false);
      }
    },
    [onSelectProject, selectedProjectId]
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadProjects(controller.signal);
    return () => controller.abort();
  }, [loadProjects]);

  const loadFiles = useCallback(async (projectId: string, signal?: AbortSignal) => {
    setLoadingFiles(true);
    setError(null);
    try {
      const items = await apiClient.listProjectFiles(projectId, signal);
      setFiles(items);
      setSelectedFileId((prev) =>
        prev && items.some((f) => f.id === prev) ? prev : items[0]?.id ?? null
      );
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      setError(err instanceof Error ? err.message : "Failed to load project files.");
    } finally {
      setLoadingFiles(false);
    }
  }, []);

  useEffect(() => {
    setValidation(null);
    setNotice(null);
    if (!activeProjectId) {
      setFiles([]);
      setSelectedFileId(null);
      return;
    }
    const controller = new AbortController();
    void loadFiles(activeProjectId, controller.signal);
    return () => controller.abort();
  }, [activeProjectId, loadFiles]);

  const selectedFile = useMemo(
    () => files.find((f) => f.id === selectedFileId) ?? null,
    [files, selectedFileId]
  );

  useEffect(() => {
    if (!selectedFile) {
      setDraftContent("");
      setDraftPath("");
      return;
    }
    setDraftContent(selectedFile.content);
    setDraftPath(selectedFile.path);
    setDraftService(selectedFile.service);
    setDraftScriptType(selectedFile.script_type);
  }, [selectedFile]);

  const isDirty = Boolean(
    selectedFile &&
      (draftContent !== selectedFile.content ||
        draftPath !== selectedFile.path ||
        draftService !== selectedFile.service ||
        draftScriptType !== selectedFile.script_type)
  );

  const filteredFiles = useMemo(() => {
    const q = treeFilter.trim().toLowerCase();
    if (!q) return files;
    return files.filter(
      (f) =>
        f.path.toLowerCase().includes(q) ||
        f.service.toLowerCase().includes(q) ||
        f.script_type.toLowerCase().includes(q)
    );
  }, [files, treeFilter]);

  const explorerTree = useMemo(
    () => buildRobloxExplorerTree(filteredFiles),
    [filteredFiles]
  );

  const handleSaveFile = useCallback(async () => {
    if (!activeProjectId || !selectedFile || !draftPath.trim()) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await apiClient.updateProjectFile(activeProjectId, selectedFile.id, {
        path: draftPath.trim(),
        service: draftService.trim(),
        script_type: draftScriptType,
        content: draftContent,
      });
      setFiles((prev) =>
        prev
          .map((f) => (f.id === updated.id ? updated : f))
          .sort((a, b) => a.path.localeCompare(b.path))
      );
      setNotice(`Saved ${updated.path}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save file.");
    } finally {
      setSaving(false);
    }
  }, [activeProjectId, draftContent, draftPath, draftScriptType, draftService, selectedFile]);

  const handleCreateFile = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeProjectId || !newPath.trim()) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const cleanPath = newPath.trim();
      const created = await apiClient.upsertProjectFile(activeProjectId, {
        path: cleanPath,
        service: newService,
        script_type: newScriptType,
        content: defaultTemplate(newScriptType, cleanPath),
      });
      setFiles((prev) => {
        const without = prev.filter((f) => f.id !== created.id);
        return [...without, created].sort((a, b) => a.path.localeCompare(b.path));
      });
      setSelectedFileId(created.id);
      setShowNewFile(false);
      setViewMode("edit");
      setNotice(`Created ${created.path}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create file.");
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteFile = async () => {
    if (!activeProjectId || !selectedFile) return;
    setError(null);
    setNotice(null);
    try {
      await apiClient.deleteProjectFile(activeProjectId, selectedFile.id);
      const next = files.filter((f) => f.id !== selectedFile.id);
      setFiles(next);
      setSelectedFileId(next[0]?.id ?? null);
      setNotice(`Deleted ${selectedFile.path}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete file.");
    }
  };

  const handleValidate = async () => {
    if (!activeProjectId) return;
    setValidating(true);
    setError(null);
    try {
      const result = await apiClient.validateProjectWorkspace(activeProjectId);
      setValidation(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to validate project.");
    } finally {
      setValidating(false);
    }
  };

  const handleExportZip = async () => {
    if (!activeProjectId) return;
    setExporting(true);
    setError(null);
    setNotice(null);
    try {
      const result = await apiClient.downloadProjectExportZip(activeProjectId);
      triggerBrowserDownload(result.blob, result.filename);
      setNotice(`Exported ${result.filename}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export ZIP archive.");
    } finally {
      setExporting(false);
    }
  };

  const handleTextareaKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
      e.preventDefault();
      if (isDirty && !saving) {
        void handleSaveFile();
      }
    }
  };

  const toggleFolder = (key: string) => {
    setCollapsedFolders((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  function renderTreeNodes(nodes: RobloxTreeNode[], depth = 0) {
    return nodes.map((node) => {
      if (node.kind === "folder") {
        const isCollapsed = Boolean(collapsedFolders[node.key]);
        return (
          <li key={node.key}>
            <button
              type="button"
              className="explorer-folder"
              style={{ paddingLeft: `${0.45 + depth * 0.8}rem` }}
              onClick={() => toggleFolder(node.key)}
              aria-expanded={!isCollapsed}
            >
              <span className="explorer-caret" aria-hidden="true">
                {isCollapsed ? "▸" : "▾"}
              </span>
              <span className="explorer-folder-name">{node.name}</span>
              <span className="explorer-count">{node.fileCount}</span>
            </button>
            {!isCollapsed && (
              <ul className="explorer-branch">{renderTreeNodes(node.children, depth + 1)}</ul>
            )}
          </li>
        );
      }

      const isActive = node.file.id === selectedFileId;
      return (
        <li key={node.key}>
          <button
            type="button"
            className={`explorer-file ${isActive ? "explorer-file--active" : ""}`}
            style={{ paddingLeft: `${0.65 + depth * 0.8}rem` }}
            onClick={() => {
              setSelectedFileId(node.file.id);
              setNotice(null);
            }}
          >
            <span className={`script-badge script-badge--${node.file.script_type.toLowerCase()}`}>
              {scriptTypeBadge(node.file.script_type)}
            </span>
            <span className="explorer-file-name">{node.name}</span>
          </button>
        </li>
      );
    });
  }

  const lineCount = draftContent ? draftContent.split("\n").length : 0;

  return (
    <div className="page-stack">
      <section className="panel">
        <div className="panel-head-row">
          <div>
            <span className="phase-pill">Phase 8 · Explorer &amp; Luau Editor</span>
            <h2 className="panel-title-lg">Virtual Roblox Explorer &amp; Code Editor</h2>
            <p className="muted-copy">
              Inspect, create, edit, rename, validate, and export SQLite-persisted project files.
              All generated Luau code remains unverified until tested in Roblox Studio.
            </p>
          </div>
          <div className="hero-actions">
            <select
              className="text-input"
              aria-label="Active Project"
              style={{ minWidth: "210px" }}
              value={activeProjectId ?? ""}
              onChange={(e) => setActiveProjectId(e.target.value || null)}
              disabled={loadingProjects || projects.length === 0}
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
              onClick={() => void handleValidate()}
              disabled={!activeProjectId || validating}
            >
              {validating ? "Validating..." : "Validate"}
            </button>
            <button
              type="button"
              className="btn-primary"
              onClick={() => void handleExportZip()}
              disabled={!activeProjectId || exporting}
            >
              {exporting ? "Exporting..." : "Export ZIP"}
            </button>
          </div>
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

      {validation && (
        <section className="panel">
          <div className="panel-head-row">
            <div className="telemetry-row" style={{ marginTop: 0 }}>
              <span
                className={`phase-pill ${
                  validation.validation.valid ? "phase-pill--memory" : "phase-pill--amber"
                }`}
              >
                {validation.validation.valid ? "Validation Passed" : "Issues Found"}
              </span>
              <span className="phase-pill">{validation.luau_file_count} Luau files</span>
              <span className="phase-pill">{validation.validation.error_count} errors</span>
              <span className="phase-pill">{validation.validation.warning_count} warnings</span>
            </div>
            <button
              type="button"
              className="btn-secondary btn-compact"
              onClick={() => setValidation(null)}
            >
              Dismiss
            </button>
          </div>
          {validation.validation.issues.length > 0 && (
            <ul className="mode-section-list" style={{ marginTop: "0.6rem" }}>
              {validation.validation.issues.map((issue, idx) => (
                <li key={`${issue.code}-${idx}`}>
                  <strong>[{issue.severity}]</strong> {issue.path ? `${issue.path}: ` : ""}
                  {issue.message}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      <section className="editor-split">
        <aside className="panel">
          <div className="panel-head-row" style={{ marginBottom: "0.5rem" }}>
            <h3 className="panel-title">Explorer ({files.length})</h3>
            <button
              type="button"
              className="btn-secondary btn-compact"
              onClick={() => setShowNewFile((v) => !v)}
              disabled={!activeProjectId}
            >
              {showNewFile ? "Close" : "+ New File"}
            </button>
          </div>

          {showNewFile && activeProjectId && (
            <form className="memory-form" style={{ marginBottom: "0.75rem" }} onSubmit={(e) => void handleCreateFile(e)}>
              <select
                className="text-input"
                aria-label="New File Service"
                value={newService}
                onChange={(e) => {
                  const nextSvc = e.target.value;
                  setNewService(nextSvc);
                  const baseName = newPath.split("/").pop() || "NewModule.luau";
                  setNewPath(`${nextSvc}/${baseName}`);
                }}
              >
                {ROBLOX_SERVICES.map((svc) => (
                  <option key={svc} value={svc}>
                    {svc}
                  </option>
                ))}
              </select>
              <select
                className="text-input"
                aria-label="New File Type"
                value={newScriptType}
                onChange={(e) => setNewScriptType(e.target.value as ScriptType)}
              >
                {SCRIPT_TYPES.map((st) => (
                  <option key={st} value={st}>
                    {st}
                  </option>
                ))}
              </select>
              <input
                type="text"
                className="text-input"
                aria-label="New File Path"
                placeholder="ServerScriptService/Services/Shop.luau"
                value={newPath}
                onChange={(e) => setNewPath(e.target.value)}
                required
              />
              <button type="submit" className="btn-primary btn-compact" disabled={saving}>
                Create File
              </button>
            </form>
          )}

          <input
            type="search"
            className="text-input"
            aria-label="Filter Explorer Files"
            placeholder="Filter files..."
            value={treeFilter}
            onChange={(e) => setTreeFilter(e.target.value)}
            style={{ marginBottom: "0.65rem" }}
          />

          {!activeProjectId ? (
            <p className="muted-copy">Create a project in Projects or Game Builder first.</p>
          ) : loadingFiles ? (
            <p className="muted-copy">Loading virtual file tree...</p>
          ) : explorerTree.length === 0 ? (
            <p className="muted-copy">
              {files.length === 0
                ? "No files in this project yet. Click + New File or generate a blueprint in Game Builder."
                : "No files match your filter."}
            </p>
          ) : (
            <ul className="explorer-tree" aria-label="Roblox Explorer tree">
              {renderTreeNodes(explorerTree)}
            </ul>
          )}
        </aside>

        <article className="panel">
          {selectedFile ? (
            <>
              <div className="panel-head-row">
                <div className="telemetry-row" style={{ marginTop: 0 }}>
                  <span className={`script-badge script-badge--${draftScriptType.toLowerCase()}`}>
                    {scriptTypeBadge(draftScriptType)}
                  </span>
                  <span className="phase-pill">{lineCount} lines</span>
                  {isDirty && <span className="phase-pill phase-pill--amber">Unsaved changes</span>}
                </div>
                <div className="hero-actions">
                  <button
                    type="button"
                    className={`btn-secondary btn-compact ${
                      viewMode === "edit" ? "builder-tab--active" : ""
                    }`}
                    onClick={() => setViewMode("edit")}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className={`btn-secondary btn-compact ${
                      viewMode === "highlight" ? "builder-tab--active" : ""
                    }`}
                    onClick={() => setViewMode("highlight")}
                  >
                    Highlighted
                  </button>
                  <button
                    type="button"
                    className="btn-secondary btn-compact"
                    onClick={() => {
                      setDraftContent(selectedFile.content);
                      setDraftPath(selectedFile.path);
                      setDraftService(selectedFile.service);
                      setDraftScriptType(selectedFile.script_type);
                    }}
                    disabled={!isDirty}
                  >
                    Revert
                  </button>
                  <button
                    type="button"
                    className="btn-primary btn-compact"
                    onClick={() => void handleSaveFile()}
                    disabled={!isDirty || saving}
                  >
                    {saving ? "Saving..." : "Save File"}
                  </button>
                  <button
                    type="button"
                    className="btn-secondary btn-compact"
                    onClick={() => void handleDeleteFile()}
                  >
                    Delete File
                  </button>
                </div>
              </div>

              <div className="editor-meta-grid">
                <input
                  type="text"
                  className="text-input"
                  aria-label="File Path"
                  value={draftPath}
                  onChange={(e) => setDraftPath(e.target.value)}
                />
                <select
                  className="text-input"
                  aria-label="File Service"
                  value={draftService}
                  onChange={(e) => setDraftService(e.target.value)}
                >
                  {ROBLOX_SERVICES.map((svc) => (
                    <option key={svc} value={svc}>
                      {svc}
                    </option>
                  ))}
                </select>
                <select
                  className="text-input"
                  aria-label="Script Type"
                  value={draftScriptType}
                  onChange={(e) => setDraftScriptType(e.target.value as ScriptType)}
                >
                  {SCRIPT_TYPES.map((st) => (
                    <option key={st} value={st}>
                      {st}
                    </option>
                  ))}
                </select>
              </div>

              {viewMode === "highlight" ? (
                <LuauCodeHighlighter
                  code={draftContent}
                  path={draftPath}
                  scriptType={draftScriptType}
                />
              ) : (
                <textarea
                  className="code-editor-textarea"
                  aria-label="File Content Editor"
                  value={draftContent}
                  onChange={(e) => setDraftContent(e.target.value)}
                  onKeyDown={handleTextareaKeyDown}
                  spellCheck={false}
                  rows={22}
                />
              )}
              <p className="muted-copy" style={{ marginTop: "0.55rem", fontSize: "0.76rem" }}>
                Tip: press <code>Ctrl+S</code> inside the editor to persist changes directly to
                SQLite. Scripts are marked <code>unverified_in_studio</code> until tested inside
                Roblox Studio.
              </p>
            </>
          ) : (
            <p className="muted-copy">
              Select a file from the Roblox Explorer tree to view syntax-highlighted Luau code or
              edit it live.
            </p>
          )}
        </article>
      </section>
    </div>
  );
}
