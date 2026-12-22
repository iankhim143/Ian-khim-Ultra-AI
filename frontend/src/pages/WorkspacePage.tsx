import { FormEvent, useEffect, useRef, useState } from "react";
import { useInferenceStatus } from "../hooks/useInferenceStatus";
import {
  apiClient,
  type AiModeSpecPayload,
  type KnowledgeCitationPayload,
  type MemoryReferencePayload,
  type ProjectItem,
  type RagFilterSource,
} from "../services/apiClient";
import { AI_MODES } from "../types/navigation";

interface TranscriptMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  mode?: string;
  model?: string;
  streaming?: boolean;
  ragFilterSource?: RagFilterSource;
  ragDomainsUsed?: string[];
  citations?: KnowledgeCitationPayload[];
  memoriesUsed?: MemoryReferencePayload[];
}

export function WorkspacePage() {
  const inference = useInferenceStatus();
  const { status, loading: statusLoading, error: statusError, refresh } = inference;

  const [modeSpecs, setModeSpecs] = useState<AiModeSpecPayload[]>([]);
  const [modeModelOverrides, setModeModelOverrides] = useState<Record<string, string>>({});
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [selectedModeId, setSelectedModeId] = useState(AI_MODES[0].id);
  const [selectedModel, setSelectedModel] = useState("");
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [useMemory, setUseMemory] = useState(true);
  const [useRag, setUseRag] = useState(true);
  const [prompt, setPrompt] = useState("");
  const [messages, setMessages] = useState<TranscriptMessage[]>([]);
  const [generating, setGenerating] = useState(false);
  const [runtimeError, setRuntimeError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const displayModes = modeSpecs.length > 0 ? modeSpecs : AI_MODES;
  const activeMode = displayModes.find((m) => m.id === selectedModeId) ?? displayModes[0];
  const activeModeSpec = modeSpecs.find((m) => m.id === activeMode.id);

  useEffect(() => {
    if (!status) return;
    setSelectedModel((prev) => prev || status.configured_model);
  }, [status]);

  useEffect(() => {
    const controller = new AbortController();
    void (async () => {
      try {
        const [modesRes, projectsRes, modeModelsRes] = await Promise.all([
          apiClient.listAiModes(controller.signal).catch(() => null),
          apiClient.listProjects(controller.signal).catch(() => null),
          apiClient.getModeModelConfigs(controller.signal).catch(() => null),
        ]);
        if (modesRes && Array.isArray(modesRes.modes) && modesRes.modes.length > 0) {
          setModeSpecs(modesRes.modes);
        }
        if (Array.isArray(projectsRes)) {
          setProjects(projectsRes);
        }
        if (modeModelsRes && Array.isArray(modeModelsRes.modes)) {
          const map: Record<string, string> = {};
          for (const entry of modeModelsRes.modes) {
            if (entry.override_model) {
              map[entry.mode_id] = entry.override_model;
            }
          }
          setModeModelOverrides(map);
        }
      } catch {
        // Fallback silently to static mode metadata when backend is unreachable.
      }
    })();
    return () => controller.abort();
  }, []);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const canSend =
    !generating &&
    prompt.trim().length > 0 &&
    Boolean(status?.available) &&
    Boolean(selectedModel.trim());

  const handleStop = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setGenerating(false);
    setMessages((prev) => prev.map((m) => (m.streaming ? { ...m, streaming: false } : m)));
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = prompt.trim();
    if (!trimmed || !canSend) return;

    const userMsgId = `u-${Date.now()}`;
    const assistantMsgId = `a-${Date.now()}`;
    const historyPayload = [
      ...messages.map((m) => ({ role: m.role, content: m.content })),
      { role: "user" as const, content: trimmed },
    ];

    setRuntimeError(null);
    setPrompt("");
    setGenerating(true);
    setMessages((prev) => [
      ...prev,
      { id: userMsgId, role: "user", content: trimmed, mode: activeMode.id },
      {
        id: assistantMsgId,
        role: "assistant",
        content: "",
        mode: activeMode.id,
        model: selectedModel.trim(),
        streaming: true,
      },
    ]);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await apiClient.streamInference(
        {
          messages: historyPayload,
          mode: activeMode.id,
          model: selectedModel.trim(),
          project_id: selectedProjectId || null,
          use_memory: Boolean(selectedProjectId) && useMemory,
          use_rag: useRag,
        },
        {
          onMeta: (meta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      model: meta.model || m.model,
                      ragFilterSource: meta.rag_filter_source,
                      ragDomainsUsed: meta.rag_domains_used,
                      citations: meta.citations ?? m.citations,
                      memoriesUsed: meta.memories_used ?? m.memoriesUsed,
                    }
                  : m
              )
            );
          },
          onToken: (delta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId ? { ...m, content: m.content + delta } : m
              )
            );
          },
          onDone: (meta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? { ...m, model: meta.model || m.model, streaming: false }
                  : m
              )
            );
          },
          onError: (err) => {
            setRuntimeError(`${err.code}: ${err.message}`);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId ? { ...m, streaming: false } : m
              )
            );
          },
        },
        controller.signal
      );
    } catch (err) {
      if (!(err instanceof DOMException && err.name === "AbortError")) {
        setRuntimeError(
          err instanceof Error ? err.message : "Failed to reach local inference backend."
        );
      }
      setMessages((prev) =>
        prev.map((m) => (m.id === assistantMsgId ? { ...m, streaming: false } : m))
      );
    } finally {
      abortRef.current = null;
      setGenerating(false);
    }
  };

  return (
    <div className="page-stack">
      <section className={`panel ${status?.available && status.model_available ? "" : "panel--accent"}`}>
        <div className="panel-head-row">
          <div>
            <span className={`phase-pill ${status?.available && status.model_available ? "" : "phase-pill--amber"}`}>
              {statusLoading
                ? "Checking Local Provider..."
                : status?.available && status.model_available
                  ? `Local Ready · ${status.provider}`
                  : status?.available
                    ? "Model Missing"
                    : "Provider Offline"}
            </span>
            <h2 className="panel-title-lg">AI Workspace — 8 Specialized Roblox Modes</h2>
            <p className="muted-copy">
              Each mode applies dedicated system instructions, structured outputs, automatic Roblox
              Knowledge Base RAG domain filtering, and optional project memory injection on top of
              your selected local open-weight model.
            </p>
          </div>
          <button
            type="button"
            className="btn-secondary"
            onClick={refresh}
            disabled={statusLoading || generating}
          >
            {statusLoading ? "Checking..." : "Refresh Provider"}
          </button>
        </div>

        {(statusError || status?.error_message) && (
          <p className="error-note" role="alert">
            {statusError ?? status?.error_message}
          </p>
        )}

        {status && (
          <div className="telemetry-row">
            <span className="phase-pill">Profile: {status.hardware_profile.id}</span>
            <span className="phase-pill">Context: {status.effective_context_length}</span>
            <span className="phase-pill">Max Output: {status.effective_max_tokens}</span>
            <span className="phase-pill">Threads: {status.effective_threads}</span>
            <span className="phase-pill">GPU Layers: {status.effective_gpu_layers}</span>
          </div>
        )}
      </section>

      <section className="two-col-grid">
        <article className="panel">
          <h3 className="panel-title">Select Mode Orchestrator</h3>
          <div className="mode-grid">
            {displayModes.map((mode) => (
              <button
                key={mode.id}
                type="button"
                className={`mode-card ${mode.id === activeMode.id ? "mode-card--active" : ""}`}
                aria-pressed={mode.id === activeMode.id}
                onClick={() => {
                  setSelectedModeId(mode.id);
                  const overrideModel = modeModelOverrides[mode.id];
                  if (overrideModel) {
                    setSelectedModel(overrideModel);
                  } else if (status?.configured_model) {
                    setSelectedModel(status.configured_model);
                  }
                }}
              >
                <div className="mode-card-name">{mode.name}</div>
                <div className="mode-card-focus">{mode.focus}</div>
              </button>
            ))}
          </div>

          {activeModeSpec && (
            <div className="mode-spec-panel">
              <div className="mode-spec-group">
                <span className="field-label">Structured Output Contract</span>
                <ol className="mode-section-list">
                  {activeModeSpec.output_sections.map((section) => (
                    <li key={section}>{section}</li>
                  ))}
                </ol>
              </div>
              <div className="mode-spec-group">
                <span className="field-label">Auto RAG Domains</span>
                <div className="tag-cloud">
                  {activeModeSpec.rag_domains.length > 0 ? (
                    activeModeSpec.rag_domains.map((domain) => (
                      <span key={domain} className="phase-pill">
                        {domain}
                      </span>
                    ))
                  ) : (
                    <span className="phase-pill">All domains</span>
                  )}
                </div>
              </div>
              <div className="mode-spec-group">
                <span className="field-label">Priority Project Memory</span>
                <div className="tag-cloud">
                  {activeModeSpec.preferred_memory_categories.map((cat) => (
                    <span key={cat} className="phase-pill">
                      {cat}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          )}
        </article>

        <article className="panel">
          <div className="panel-head-row">
            <h3 className="panel-title">Active Mode: {activeMode.name}</h3>
            {messages.length > 0 && (
              <button
                type="button"
                className="btn-secondary btn-compact"
                onClick={() => {
                  setMessages([]);
                  setRuntimeError(null);
                }}
                disabled={generating}
              >
                Clear Transcript
              </button>
            )}
          </div>
          <dl className="kv-list">
            <dt>Responsibility</dt>
            <dd>{activeMode.focus}</dd>
            <dt>Expected Output</dt>
            <dd>{activeMode.outputs}</dd>
            <dt>Temperature</dt>
            <dd>{activeModeSpec ? activeModeSpec.default_temperature.toFixed(2) : "—"}</dd>
            <dt>Provider</dt>
            <dd>{status ? `${status.provider} (${status.base_url})` : "unavailable"}</dd>
          </dl>

          <form className="composer-preview" onSubmit={(e) => void handleSubmit(e)}>
            <label htmlFor="workspace-project-select" className="field-label">
              Project Context (Optional)
            </label>
            <select
              id="workspace-project-select"
              className="text-input"
              value={selectedProjectId}
              onChange={(e) => setSelectedProjectId(e.target.value)}
              disabled={generating}
            >
              <option value="">No active project (skip memory)</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                  {p.genre ? ` · ${p.genre}` : ""}
                </option>
              ))}
            </select>

            <label htmlFor="workspace-model-input" className="field-label">
              Active Model
            </label>
            {status && status.models.length > 0 ? (
              <select
                id="workspace-model-input"
                className="text-input"
                value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)}
                disabled={generating}
              >
                {!status.models.some((m) => m.name === status.configured_model) && (
                  <option value={status.configured_model}>
                    {status.configured_model} (not installed)
                  </option>
                )}
                {status.models.map((m) => (
                  <option key={m.name} value={m.name}>
                    {m.name}
                    {m.parameter_size ? ` (${m.parameter_size})` : ""}
                  </option>
                ))}
              </select>
            ) : (
              <input
                id="workspace-model-input"
                type="text"
                className="text-input"
                value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)}
                placeholder="e.g. qwen2.5-coder:1.5b"
                disabled={generating}
              />
            )}

            <label htmlFor="workspace-prompt-input" className="field-label">
              Prompt Input ({activeMode.name} Mode)
            </label>
            <textarea
              id="workspace-prompt-input"
              className="code-textarea"
              rows={4}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              disabled={generating || !status?.available}
              placeholder={
                status?.available
                  ? `[${activeMode.name} Mode] Describe a Roblox system, Luau script, or error...`
                  : "Start Ollama (or configure a running local provider in Settings) to send prompts..."
              }
            />

            <label className="rag-toggle">
              <input
                type="checkbox"
                checked={useRag}
                onChange={(e) => setUseRag(e.target.checked)}
                disabled={generating}
              />
              <span>Ground with Local Roblox Docs (mode-filtered FTS5 RAG)</span>
            </label>

            <label className="rag-toggle">
              <input
                type="checkbox"
                checked={useMemory}
                onChange={(e) => setUseMemory(e.target.checked)}
                disabled={generating || !selectedProjectId}
              />
              <span>Inject Relevant Project Memory ([MEM-n])</span>
            </label>

            {runtimeError && (
              <p className="error-note" role="alert">
                {runtimeError}
              </p>
            )}

            <div className="hero-actions">
              <button type="submit" className="btn-primary" disabled={!canSend}>
                {generating ? "Generating..." : "Send to Local Model"}
              </button>
              {generating && (
                <button type="button" className="btn-secondary" onClick={handleStop}>
                  Stop Generation
                </button>
              )}
            </div>
            <p className="muted-copy">
              Note: Generated Luau code is marked unverified until tested inside Roblox Studio.
              IANKHIM ULTRA never simulates AI replies when no local provider is available.
            </p>
          </form>
        </article>
      </section>

      {messages.length > 0 && (
        <section className="panel" aria-label="Inference transcript">
          <h3 className="panel-title">Session Transcript</h3>
          <ul className="transcript-list">
            {messages.map((msg) => (
              <li
                key={msg.id}
                className={`transcript-item ${
                  msg.role === "user" ? "transcript-item--user" : "transcript-item--assistant"
                }`}
              >
                <div className="transcript-meta">
                  <span>{msg.role === "user" ? "You" : `Local Model (${msg.model ?? selectedModel})`}</span>
                  {msg.mode && <span className="phase-pill">{msg.mode}</span>}
                  {msg.role === "assistant" && msg.ragFilterSource && msg.ragFilterSource !== "disabled" && (
                    <span className="phase-pill">
                      RAG: {msg.ragFilterSource}
                      {msg.ragDomainsUsed && msg.ragDomainsUsed.length > 0
                        ? ` (${msg.ragDomainsUsed.join(", ")})`
                        : ""}
                    </span>
                  )}
                  {msg.role === "assistant" && (
                    <span className="phase-pill phase-pill--amber">Unverified in Studio</span>
                  )}
                </div>
                <pre className="transcript-body">
                  {msg.content || (msg.streaming ? "Thinking..." : "(empty response)")}
                </pre>
                {msg.role === "assistant" && msg.citations && msg.citations.length > 0 && (
                  <div className="citation-row" aria-label="Knowledge citations">
                    <span className="field-label">Docs:</span>
                    {msg.citations.map((c) => (
                      <span
                        key={c.chunk_id}
                        className="phase-pill"
                        title={`${c.title} — ${c.heading} (${c.source_path})`}
                      >
                        {c.citation_id} · {c.domain}
                      </span>
                    ))}
                  </div>
                )}
                {msg.role === "assistant" && msg.memoriesUsed && msg.memoriesUsed.length > 0 && (
                  <div className="citation-row" aria-label="Project memory references">
                    <span className="field-label">Memory:</span>
                    {msg.memoriesUsed.map((mem) => (
                      <span
                        key={mem.memory_id}
                        className="phase-pill phase-pill--memory"
                        title={`${mem.title} (${mem.category})`}
                      >
                        {mem.ref_id} · {mem.category}: {mem.title}
                      </span>
                    ))}
                  </div>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
