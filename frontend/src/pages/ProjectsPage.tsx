import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  apiClient,
  type MemoryCategory,
  type ProjectExportPreviewPayload,
  type ProjectItem,
  type ProjectMemoryItem,
} from "../services/apiClient";
import { triggerBrowserDownload } from "../utils/robloxTree";

interface ProjectsPageProps {
  selectedProjectId?: string | null;
  onSelectProject?: (projectId: string | null) => void;
  onOpenEditor?: (projectId: string) => void;
}

const MEMORY_CATEGORIES: MemoryCategory[] = [
  "architecture",
  "mechanics",
  "economy",
  "security",
  "constraint",
];

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function ProjectsPage({
  selectedProjectId,
  onSelectProject,
  onOpenEditor,
}: ProjectsPageProps) {
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [internalSelectedId, setInternalSelectedId] = useState<string | null>(null);
  const selectedId = selectedProjectId !== undefined ? selectedProjectId : internalSelectedId;
  const setSelectedId = useCallback(
    (next: string | null | ((prev: string | null) => string | null)) => {
      if (onSelectProject) {
        const resolved = typeof next === "function" ? next(selectedId) : next;
        onSelectProject(resolved);
      } else {
        setInternalSelectedId(next);
      }
    },
    [onSelectProject, selectedId]
  );

  const [memories, setMemories] = useState<ProjectMemoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [statusFilter, setStatusFilter] = useState<"all" | "active" | "archived">("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  // Create project form
  const [name, setName] = useState("");
  const [genre, setGenre] = useState("");
  const [description, setDescription] = useState("");
  const [savingProject, setSavingProject] = useState(false);

  // Edit project form
  const [editingProject, setEditingProject] = useState(false);
  const [editName, setEditName] = useState("");
  const [editGenre, setEditGenre] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);

  // Memory form & edit state
  const [memFilter, setMemFilter] = useState<MemoryCategory | "all">("all");
  const [memCategory, setMemCategory] = useState<MemoryCategory>("architecture");
  const [memTitle, setMemTitle] = useState("");
  const [memContent, setMemContent] = useState("");
  const [savingMemory, setSavingMemory] = useState(false);
  const [editingMemoryId, setEditingMemoryId] = useState<string | null>(null);
  const [editMemCategory, setEditMemCategory] = useState<MemoryCategory>("architecture");
  const [editMemTitle, setEditMemTitle] = useState("");
  const [editMemContent, setEditMemContent] = useState("");

  // Export state
  const [includeMemories, setIncludeMemories] = useState(true);
  const [includeDocs, setIncludeDocs] = useState(true);
  const [saveServerCopy, setSaveServerCopy] = useState(false);
  const [exportPreview, setExportPreview] = useState<ProjectExportPreviewPayload | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [exportingZip, setExportingZip] = useState(false);

  const loadProjects = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const items = await apiClient.listProjects(signal);
      setProjects(items);
      if (selectedProjectId === undefined) {
        setInternalSelectedId((prev) =>
          prev && items.some((p) => p.id === prev) ? prev : items[0]?.id ?? null
        );
      } else if (onSelectProject && (!selectedProjectId || !items.some((p) => p.id === selectedProjectId))) {
        onSelectProject(items[0]?.id ?? null);
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      setError(err instanceof Error ? err.message : "Failed to load projects.");
    } finally {
      setLoading(false);
    }
  }, [onSelectProject, selectedProjectId]);

  useEffect(() => {
    const controller = new AbortController();
    void loadProjects(controller.signal);
    return () => controller.abort();
  }, [loadProjects]);

  useEffect(() => {
    setExportPreview(null);
    setEditingProject(false);
    setEditingMemoryId(null);
    setConfirmDeleteId(null);
    if (!selectedId) {
      setMemories([]);
      return;
    }
    const controller = new AbortController();
    apiClient
      .listProjectMemories(selectedId, controller.signal)
      .then(setMemories)
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load project memories.");
      });
    return () => controller.abort();
  }, [selectedId]);

  const handleCopyProjectId = async (projectId: string) => {
    setError(null);
    try {
      await navigator.clipboard.writeText(projectId);
      setNotice(`Copied Project ID: ${projectId}`);
    } catch {
      setNotice(`Project ID: ${projectId}`);
    }
  };

  const selectedProject = useMemo(
    () => projects.find((p) => p.id === selectedId) ?? null,
    [projects, selectedId]
  );

  const filteredProjects = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return projects.filter((p) => {
      if (statusFilter !== "all" && p.status !== statusFilter) return false;
      if (!q) return true;
      return (
        p.name.toLowerCase().includes(q) ||
        p.genre.toLowerCase().includes(q) ||
        p.description.toLowerCase().includes(q)
      );
    });
  }, [projects, searchQuery, statusFilter]);

  const filteredMemories = useMemo(() => {
    if (memFilter === "all") return memories;
    return memories.filter((m) => m.category === memFilter);
  }, [memFilter, memories]);

  const handleCreateProject = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setSavingProject(true);
    setError(null);
    setNotice(null);
    try {
      const created = await apiClient.createProject({
        name: name.trim(),
        genre: genre.trim(),
        description: description.trim(),
      });
      setProjects((prev) => [created, ...prev]);
      setSelectedId(created.id);
      setName("");
      setGenre("");
      setDescription("");
      setNotice(`Created project "${created.name}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create project.");
    } finally {
      setSavingProject(false);
    }
  };

  const beginEditProject = () => {
    if (!selectedProject) return;
    setEditName(selectedProject.name);
    setEditGenre(selectedProject.genre);
    setEditDescription(selectedProject.description);
    setEditingProject(true);
    setNotice(null);
  };

  const handleSaveProjectEdit = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedProject || !editName.trim()) return;
    setSavingEdit(true);
    setError(null);
    try {
      const updated = await apiClient.updateProject(selectedProject.id, {
        name: editName.trim(),
        genre: editGenre.trim(),
        description: editDescription.trim(),
      });
      setProjects((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      setEditingProject(false);
      setNotice(`Updated project "${updated.name}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update project.");
    } finally {
      setSavingEdit(false);
    }
  };

  const handleToggleArchive = async (project: ProjectItem) => {
    setError(null);
    setNotice(null);
    const nextStatus = project.status === "active" ? "archived" : "active";
    try {
      const updated = await apiClient.updateProject(project.id, { status: nextStatus });
      setProjects((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      setNotice(`Project "${updated.name}" marked ${nextStatus}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update project status.");
    }
  };

  const handleDeleteProject = async (projectId: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiClient.deleteProject(projectId);
      const next = projects.filter((p) => p.id !== projectId);
      setProjects(next);
      setConfirmDeleteId(null);
      if (selectedId === projectId) {
        setSelectedId(next[0]?.id ?? null);
      }
      setNotice("Project deleted.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete project.");
    }
  };

  const handleCreateMemory = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedId || !memTitle.trim() || !memContent.trim()) return;
    setSavingMemory(true);
    setError(null);
    try {
      const created = await apiClient.createProjectMemory(selectedId, {
        category: memCategory,
        title: memTitle.trim(),
        content: memContent.trim(),
      });
      setMemories((prev) => [created, ...prev]);
      setMemTitle("");
      setMemContent("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save memory.");
    } finally {
      setSavingMemory(false);
    }
  };

  const beginEditMemory = (mem: ProjectMemoryItem) => {
    setEditingMemoryId(mem.id);
    setEditMemCategory(mem.category);
    setEditMemTitle(mem.title);
    setEditMemContent(mem.content);
  };

  const handleSaveMemoryEdit = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedId || !editingMemoryId || !editMemTitle.trim() || !editMemContent.trim()) return;
    setError(null);
    try {
      const updated = await apiClient.updateProjectMemory(selectedId, editingMemoryId, {
        category: editMemCategory,
        title: editMemTitle.trim(),
        content: editMemContent.trim(),
      });
      setMemories((prev) => prev.map((m) => (m.id === updated.id ? updated : m)));
      setEditingMemoryId(null);
      setNotice(`Updated memory "${updated.title}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update memory.");
    }
  };

  const handleDeleteMemory = async (memoryId: string) => {
    if (!selectedId) return;
    setError(null);
    try {
      await apiClient.deleteProjectMemory(selectedId, memoryId);
      setMemories((prev) => prev.filter((m) => m.id !== memoryId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete memory.");
    }
  };

  const handlePreviewExport = async () => {
    if (!selectedProject) return;
    setPreviewLoading(true);
    setError(null);
    setNotice(null);
    try {
      const preview = await apiClient.getProjectExportPreview(selectedProject.id, {
        include_memories: includeMemories,
        include_docs: includeDocs,
      });
      setExportPreview(preview);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to preview export.");
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleExportZip = async () => {
    if (!selectedProject) return;
    setExportingZip(true);
    setError(null);
    setNotice(null);
    try {
      const result = await apiClient.downloadProjectExportZip(selectedProject.id, {
        include_memories: includeMemories,
        include_docs: includeDocs,
        save_copy: saveServerCopy,
      });
      triggerBrowserDownload(result.blob, result.filename);
      setNotice(
        `Exported ${result.filename}` +
          (result.fileCount !== null ? ` (${result.fileCount} project files)` : "") +
          (saveServerCopy ? " and saved copy in exports/." : ".")
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export ZIP archive.");
    } finally {
      setExportingZip(false);
    }
  };

  return (
    <div className="page-stack">
      <section className="panel">
        <div className="panel-head-row">
          <div>
            <span className="phase-pill">Phase 8 · SQLite + Rojo Export</span>
            <h2 className="panel-title-lg">Roblox Projects, Memory &amp; Export</h2>
            <p className="muted-copy">
              Create, edit, archive, and export Roblox projects as Rojo-compatible ZIP archives
              with <code>default.project.json</code>, checksums, and persistent project memory.
            </p>
          </div>
          <div className="hero-actions">
            <button
              type="button"
              className="btn-secondary"
              onClick={() => void loadProjects()}
              disabled={loading}
            >
              Refresh Projects
            </button>
            <button
              type="button"
              className="btn-primary"
              onClick={() => void handleExportZip()}
              disabled={!selectedProject || exportingZip}
            >
              {exportingZip ? "Exporting..." : "Export ZIP"}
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

        <form className="form-grid" onSubmit={(e) => void handleCreateProject(e)}>
          <input
            type="text"
            className="text-input"
            aria-label="Project Name"
            placeholder="Project name (e.g. Dungeon Crawler Alpha)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <input
            type="text"
            className="text-input"
            aria-label="Genre"
            placeholder="Genre (e.g. RPG, Obby, Simulator)"
            value={genre}
            onChange={(e) => setGenre(e.target.value)}
          />
          <input
            type="text"
            className="text-input"
            aria-label="Project Description"
            placeholder="Short summary..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <button type="submit" className="btn-primary" disabled={savingProject || !name.trim()}>
            {savingProject ? "Creating..." : "Create Project"}
          </button>
        </form>
      </section>

      <section className="two-col-grid">
        <article className="panel">
          <div className="panel-head-row">
            <h3 className="panel-title">Saved Projects ({filteredProjects.length})</h3>
            <div className="tag-cloud" role="group" aria-label="Filter projects by status">
              {(["all", "active", "archived"] as const).map((status) => (
                <button
                  key={status}
                  type="button"
                  className={`domain-chip domain-chip--btn ${
                    statusFilter === status ? "domain-chip--active" : ""
                  }`}
                  onClick={() => setStatusFilter(status)}
                >
                  {status}
                </button>
              ))}
            </div>
          </div>

          <input
            type="search"
            className="text-input"
            aria-label="Search Projects"
            placeholder="Filter by name, genre, or summary..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            style={{ marginBottom: "0.75rem" }}
          />

          {loading ? (
            <p className="muted-copy">Loading projects from SQLite...</p>
          ) : filteredProjects.length === 0 ? (
            <p className="muted-copy">
              {projects.length === 0
                ? "No projects saved yet. Create one above."
                : "No projects match the current filter."}
            </p>
          ) : (
            <ul className="tree-list">
              {filteredProjects.map((project) => (
                <li key={project.id} className="list-row">
                  <button
                    type="button"
                    className={`tree-item ${project.id === selectedId ? "tree-item--active" : ""}`}
                    onClick={() => setSelectedId(project.id)}
                  >
                    <span className="tree-path">{project.name}</span>
                    <span className="tree-service">
                      {project.genre || "General"} · {project.status}
                    </span>
                  </button>
                  {confirmDeleteId === project.id ? (
                    <div className="hero-actions">
                      <button
                        type="button"
                        className="btn-primary btn-compact"
                        onClick={() => void handleDeleteProject(project.id)}
                        aria-label={`Confirm delete project ${project.name}`}
                      >
                        Confirm
                      </button>
                      <button
                        type="button"
                        className="btn-secondary btn-compact"
                        onClick={() => setConfirmDeleteId(null)}
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      className="btn-secondary btn-compact"
                      onClick={() => setConfirmDeleteId(project.id)}
                      aria-label={`Delete project ${project.name}`}
                    >
                      Delete
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </article>

        <article className="panel">
          {selectedProject ? (
            <>
              <div className="panel-head-row">
                <div>
                  <span className={`phase-pill ${selectedProject.status === "archived" ? "phase-pill--amber" : ""}`}>
                    {selectedProject.status}
                  </span>
                  <h3 className="panel-title" style={{ marginTop: "0.35rem" }}>
                    {selectedProject.name}
                  </h3>
                  <div className="telemetry-row" style={{ marginTop: "0.35rem", alignItems: "center" }}>
                    <span className="muted-copy" style={{ fontSize: "0.78rem" }}>
                      Project ID: <code>{selectedProject.id}</code>
                    </span>
                    <button
                      type="button"
                      className="btn-secondary btn-compact"
                      onClick={() => void handleCopyProjectId(selectedProject.id)}
                      aria-label="Copy Project ID"
                    >
                      Copy ID
                    </button>
                  </div>
                </div>
                <div className="hero-actions">
                  {onOpenEditor && (
                    <button
                      type="button"
                      className="btn-primary btn-compact"
                      onClick={() => onOpenEditor(selectedProject.id)}
                    >
                      Open in Editor
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn-secondary btn-compact"
                    onClick={() => (editingProject ? setEditingProject(false) : beginEditProject())}
                  >
                    {editingProject ? "Cancel Edit" : "Edit Details"}
                  </button>
                  <button
                    type="button"
                    className="btn-secondary btn-compact"
                    onClick={() => void handleToggleArchive(selectedProject)}
                  >
                    {selectedProject.status === "active" ? "Archive" : "Restore"}
                  </button>
                </div>
              </div>

              {editingProject ? (
                <form className="memory-form" onSubmit={(e) => void handleSaveProjectEdit(e)}>
                  <div className="form-row-inline">
                    <input
                      type="text"
                      className="text-input"
                      aria-label="Edit Project Genre"
                      placeholder="Genre"
                      value={editGenre}
                      onChange={(e) => setEditGenre(e.target.value)}
                    />
                    <input
                      type="text"
                      className="text-input"
                      aria-label="Edit Project Name"
                      placeholder="Project name"
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                      required
                    />
                  </div>
                  <textarea
                    className="text-input"
                    aria-label="Edit Project Description"
                    rows={2}
                    placeholder="Project description..."
                    value={editDescription}
                    onChange={(e) => setEditDescription(e.target.value)}
                  />
                  <div className="hero-actions">
                    <button type="submit" className="btn-primary btn-compact" disabled={savingEdit}>
                      {savingEdit ? "Saving..." : "Save Changes"}
                    </button>
                  </div>
                </form>
              ) : (
                <p className="muted-copy">
                  {selectedProject.genre ? `${selectedProject.genre} · ` : ""}
                  {selectedProject.description || "No description set."}
                </p>
              )}

              <div className="export-box">
                <div className="panel-head-row">
                  <h4 className="panel-title">Rojo-Compatible ZIP Export</h4>
                  <span className="phase-pill phase-pill--amber">unverified_in_studio</span>
                </div>
                <div className="builder-toggles">
                  <label className="rag-toggle">
                    <input
                      type="checkbox"
                      checked={includeMemories}
                      onChange={(e) => setIncludeMemories(e.target.checked)}
                    />
                    <span>Include MEMORY.md &amp; memories</span>
                  </label>
                  <label className="rag-toggle">
                    <input
                      type="checkbox"
                      checked={includeDocs}
                      onChange={(e) => setIncludeDocs(e.target.checked)}
                    />
                    <span>Include docs/ folder</span>
                  </label>
                  <label className="rag-toggle">
                    <input
                      type="checkbox"
                      checked={saveServerCopy}
                      onChange={(e) => setSaveServerCopy(e.target.checked)}
                    />
                    <span>Save copy in exports/</span>
                  </label>
                </div>
                <div className="hero-actions" style={{ marginTop: "0.6rem" }}>
                  <button
                    type="button"
                    className="btn-secondary btn-compact"
                    onClick={() => void handlePreviewExport()}
                    disabled={previewLoading}
                  >
                    {previewLoading ? "Building Preview..." : "Preview Export"}
                  </button>
                  <button
                    type="button"
                    className="btn-primary btn-compact"
                    onClick={() => void handleExportZip()}
                    disabled={exportingZip}
                  >
                    {exportingZip ? "Exporting..." : "Download ZIP"}
                  </button>
                </div>

                {exportPreview && (
                  <div className="export-preview-panel">
                    <div className="telemetry-row" style={{ marginTop: 0 }}>
                      <span className="phase-pill">{exportPreview.archive_name}</span>
                      <span className="phase-pill">{exportPreview.file_count} files</span>
                      <span className="phase-pill">{exportPreview.luau_file_count} Luau</span>
                      <span className="phase-pill">{exportPreview.memory_count} memories</span>
                      <span className="phase-pill">
                        {formatBytes(exportPreview.total_content_bytes)}
                      </span>
                    </div>
                    {exportPreview.naming_notes.length > 0 && (
                      <ul className="mode-section-list" style={{ marginTop: "0.5rem" }}>
                        {exportPreview.naming_notes.map((note) => (
                          <li key={note}>{note}</li>
                        ))}
                      </ul>
                    )}
                    <pre className="code-block" style={{ marginTop: "0.5rem", maxHeight: "180px" }}>
                      {JSON.stringify(exportPreview.rojo_project, null, 2)}
                    </pre>
                  </div>
                )}
              </div>

              <div className="mode-spec-panel">
                <div className="panel-head-row">
                  <h4 className="panel-title">Project Memory: {selectedProject.name}</h4>
                  <span className="muted-copy" style={{ fontSize: "0.78rem" }}>
                    {memories.length} recorded
                  </span>
                </div>

                <div className="tag-cloud" role="group" aria-label="Filter memories by category">
                  <button
                    type="button"
                    className={`domain-chip domain-chip--btn ${
                      memFilter === "all" ? "domain-chip--active" : ""
                    }`}
                    onClick={() => setMemFilter("all")}
                  >
                    all
                  </button>
                  {MEMORY_CATEGORIES.map((cat) => (
                    <button
                      key={cat}
                      type="button"
                      className={`domain-chip domain-chip--btn ${
                        memFilter === cat ? "domain-chip--active" : ""
                      }`}
                      onClick={() => setMemFilter(cat)}
                    >
                      {cat}
                    </button>
                  ))}
                </div>

                <form className="memory-form" onSubmit={(e) => void handleCreateMemory(e)}>
                  <div className="form-row-inline">
                    <select
                      className="text-input"
                      aria-label="Memory Category"
                      value={memCategory}
                      onChange={(e) => setMemCategory(e.target.value as MemoryCategory)}
                    >
                      {MEMORY_CATEGORIES.map((cat) => (
                        <option key={cat} value={cat}>
                          {cat}
                        </option>
                      ))}
                    </select>
                    <input
                      type="text"
                      className="text-input"
                      aria-label="Memory Title"
                      placeholder="Decision title..."
                      value={memTitle}
                      onChange={(e) => setMemTitle(e.target.value)}
                      required
                    />
                  </div>
                  <textarea
                    className="text-input"
                    aria-label="Memory Content"
                    rows={2}
                    placeholder="Architectural note or constraint to persist..."
                    value={memContent}
                    onChange={(e) => setMemContent(e.target.value)}
                    required
                  />
                  <button
                    type="submit"
                    className="btn-secondary"
                    disabled={savingMemory || !memTitle.trim() || !memContent.trim()}
                  >
                    {savingMemory ? "Saving..." : "Add Memory"}
                  </button>
                </form>

                <ul className="memory-list">
                  {filteredMemories.length === 0 ? (
                    <li className="muted-copy">No memories match this category yet.</li>
                  ) : (
                    filteredMemories.map((mem) => (
                      <li key={mem.id} className="memory-card">
                        {editingMemoryId === mem.id ? (
                          <form
                            className="memory-form"
                            style={{ marginTop: 0 }}
                            onSubmit={(e) => void handleSaveMemoryEdit(e)}
                          >
                            <div className="form-row-inline">
                              <select
                                className="text-input"
                                aria-label="Edit Memory Category"
                                value={editMemCategory}
                                onChange={(e) =>
                                  setEditMemCategory(e.target.value as MemoryCategory)
                                }
                              >
                                {MEMORY_CATEGORIES.map((cat) => (
                                  <option key={cat} value={cat}>
                                    {cat}
                                  </option>
                                ))}
                              </select>
                              <input
                                type="text"
                                className="text-input"
                                aria-label="Edit Memory Title"
                                value={editMemTitle}
                                onChange={(e) => setEditMemTitle(e.target.value)}
                                required
                              />
                            </div>
                            <textarea
                              className="text-input"
                              aria-label="Edit Memory Content"
                              rows={2}
                              value={editMemContent}
                              onChange={(e) => setEditMemContent(e.target.value)}
                              required
                            />
                            <div className="hero-actions">
                              <button type="submit" className="btn-primary btn-compact">
                                Save Memory
                              </button>
                              <button
                                type="button"
                                className="btn-secondary btn-compact"
                                onClick={() => setEditingMemoryId(null)}
                              >
                                Cancel
                              </button>
                            </div>
                          </form>
                        ) : (
                          <>
                            <div className="panel-head-row">
                              <div>
                                <span className="phase-pill">{mem.category}</span>
                                <div className="memory-title">{mem.title}</div>
                              </div>
                              <div className="hero-actions">
                                <button
                                  type="button"
                                  className="btn-secondary btn-compact"
                                  onClick={() => beginEditMemory(mem)}
                                  aria-label={`Edit memory ${mem.title}`}
                                >
                                  Edit
                                </button>
                                <button
                                  type="button"
                                  className="btn-secondary btn-compact"
                                  onClick={() => void handleDeleteMemory(mem.id)}
                                  aria-label={`Delete memory ${mem.title}`}
                                >
                                  Remove
                                </button>
                              </div>
                            </div>
                            <p className="muted-copy">{mem.content}</p>
                          </>
                        )}
                      </li>
                    ))
                  )}
                </ul>
              </div>
            </>
          ) : (
            <p className="muted-copy">
              Select or create a project to manage its details, memory, and Rojo ZIP export.
            </p>
          )}
        </article>
      </section>
    </div>
  );
}
