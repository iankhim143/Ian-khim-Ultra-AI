import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  apiClient,
  type MemoryCategory,
  type ProjectItem,
  type ProjectMemoryItem,
} from "../services/apiClient";
import { ModuleNotice } from "../components/ModuleNotice";

export function ProjectsPage() {
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [memories, setMemories] = useState<ProjectMemoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [genre, setGenre] = useState("");
  const [description, setDescription] = useState("");
  const [savingProject, setSavingProject] = useState(false);

  const [memCategory, setMemCategory] = useState<MemoryCategory>("architecture");
  const [memTitle, setMemTitle] = useState("");
  const [memContent, setMemContent] = useState("");
  const [savingMemory, setSavingMemory] = useState(false);

  const loadProjects = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const items = await apiClient.listProjects(signal);
      setProjects(items);
      setSelectedId((prev) =>
        prev && items.some((p) => p.id === prev) ? prev : items[0]?.id ?? null
      );
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      setError(err instanceof Error ? err.message : "Failed to load projects.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadProjects(controller.signal);
    return () => controller.abort();
  }, [loadProjects]);

  useEffect(() => {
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

  const handleCreateProject = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setSavingProject(true);
    setError(null);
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
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create project.");
    } finally {
      setSavingProject(false);
    }
  };

  const handleDeleteProject = async (projectId: string) => {
    setError(null);
    try {
      await apiClient.deleteProject(projectId);
      const next = projects.filter((p) => p.id !== projectId);
      setProjects(next);
      if (selectedId === projectId) {
        setSelectedId(next[0]?.id ?? null);
      }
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

  const selectedProject = projects.find((p) => p.id === selectedId) ?? null;

  return (
    <div className="page-stack">
      <section className="panel">
        <div className="panel-head-row">
          <div>
            <span className="phase-pill">Phase 3 · SQLite Live</span>
            <h2 className="panel-title-lg">Roblox Projects &amp; Memory</h2>
            <p className="muted-copy">
              Create and manage persistent Roblox projects and architectural memories stored in SQLite.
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
              className="btn-disabled"
              disabled
              title="ZIP project export arrives in Phase 8"
            >
              Export ZIP (Phase 8)
            </button>
          </div>
        </div>

        {error && <p className="error-note" role="alert">{error}</p>}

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
          <h3 className="panel-title">Saved Projects ({projects.length})</h3>
          {loading ? (
            <p className="muted-copy">Loading projects from SQLite...</p>
          ) : projects.length === 0 ? (
            <p className="muted-copy">No projects saved yet. Create one above.</p>
          ) : (
            <ul className="tree-list">
              {projects.map((project) => (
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
                  <button
                    type="button"
                    className="btn-secondary btn-compact"
                    onClick={() => void handleDeleteProject(project.id)}
                    aria-label={`Delete project ${project.name}`}
                  >
                    Delete
                  </button>
                </li>
              ))}
            </ul>
          )}
        </article>

        <article className="panel">
          <h3 className="panel-title">
            {selectedProject ? `Project Memory: ${selectedProject.name}` : "Project Memory"}
          </h3>
          {selectedProject ? (
            <>
              {selectedProject.description && (
                <p className="muted-copy">{selectedProject.description}</p>
              )}

              <form className="memory-form" onSubmit={(e) => void handleCreateMemory(e)}>
                <div className="form-row-inline">
                  <select
                    className="text-input"
                    aria-label="Memory Category"
                    value={memCategory}
                    onChange={(e) => setMemCategory(e.target.value as MemoryCategory)}
                  >
                    <option value="architecture">architecture</option>
                    <option value="mechanics">mechanics</option>
                    <option value="economy">economy</option>
                    <option value="security">security</option>
                    <option value="constraint">constraint</option>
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
                {memories.length === 0 ? (
                  <li className="muted-copy">No memories recorded for this project yet.</li>
                ) : (
                  memories.map((mem) => (
                    <li key={mem.id} className="memory-card">
                      <div className="panel-head-row">
                        <div>
                          <span className="phase-pill">{mem.category}</span>
                          <div className="memory-title">{mem.title}</div>
                        </div>
                        <button
                          type="button"
                          className="btn-secondary btn-compact"
                          onClick={() => void handleDeleteMemory(mem.id)}
                          aria-label={`Delete memory ${mem.title}`}
                        >
                          Remove
                        </button>
                      </div>
                      <p className="muted-copy">{mem.content}</p>
                    </li>
                  ))
                )}
              </ul>
            </>
          ) : (
            <p className="muted-copy">Select or create a project to manage its persistent memory.</p>
          )}
        </article>
      </section>

      <ModuleNotice
        phase="Phase 8"
        title="Full Project Explorer & ZIP Export"
        summary="Editing multi-file Luau scripts inside the project workspace and streaming Studio-ready ZIP exports with Rojo manifests arrives in Phase 8."
        capabilities={[
          "ServerScriptService / ReplicatedStorage file tree persistence",
          "One-click ZIP archive download",
        ]}
      />
    </div>
  );
}
