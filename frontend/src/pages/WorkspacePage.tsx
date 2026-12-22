import { FormEvent, useEffect, useRef, useState } from "react";
import { useInferenceStatus } from "../hooks/useInferenceStatus";
import { apiClient, type KnowledgeCitationPayload } from "../services/apiClient";
import { AI_MODES } from "../types/navigation";

interface TranscriptMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  mode?: string;
  model?: string;
  streaming?: boolean;
  citations?: KnowledgeCitationPayload[];
}

export function WorkspacePage() {
  const inference = useInferenceStatus();
  const { status, loading: statusLoading, error: statusError, refresh } = inference;

  const [selectedModeId, setSelectedModeId] = useState(AI_MODES[0].id);
  const [selectedModel, setSelectedModel] = useState("");
  const [useRag, setUseRag] = useState(true);
  const [prompt, setPrompt] = useState("");
  const [messages, setMessages] = useState<TranscriptMessage[]>([]);
  const [generating, setGenerating] = useState(false);
  const [runtimeError, setRuntimeError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const activeMode = AI_MODES.find((m) => m.id === selectedModeId) ?? AI_MODES[0];

  useEffect(() => {
    if (!status) return;
    setSelectedModel((prev) => prev || status.configured_model);
  }, [status]);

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
                      citations: meta.citations ?? m.citations,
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
              Orchestrates user-selected local open-weight models via Ollama (CPU-first defaults).
              IANKHIM ULTRA does not auto-download models or claim to be a newly trained foundation model.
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
          <h3 className="panel-title">Select Mode Specification</h3>
          <div className="mode-grid">
            {AI_MODES.map((mode) => (
              <button
                key={mode.id}
                type="button"
                className={`mode-card ${mode.id === activeMode.id ? "mode-card--active" : ""}`}
                aria-pressed={mode.id === activeMode.id}
                onClick={() => setSelectedModeId(mode.id)}
              >
                <div className="mode-card-name">{mode.name}</div>
                <div className="mode-card-focus">{mode.focus}</div>
              </button>
            ))}
          </div>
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
            <dt>Provider</dt>
            <dd>{status ? `${status.provider} (${status.base_url})` : "unavailable"}</dd>
          </dl>

          <form className="composer-preview" onSubmit={(e) => void handleSubmit(e)}>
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
              <span>Ground with Local Roblox Docs (SQLite FTS5 RAG)</span>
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
              Local RAG citations come from the offline SQLite FTS5 Knowledge Base.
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
                  {msg.role === "assistant" && (
                    <span className="phase-pill phase-pill--amber">Unverified in Studio</span>
                  )}
                </div>
                <pre className="transcript-body">
                  {msg.content || (msg.streaming ? "Thinking..." : "(empty response)")}
                </pre>
                {msg.role === "assistant" && msg.citations && msg.citations.length > 0 && (
                  <div className="citation-row" aria-label="Knowledge citations">
                    <span className="field-label">Sources:</span>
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
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
