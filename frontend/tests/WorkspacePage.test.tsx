import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorkspacePage } from "../src/pages/WorkspacePage";
import type { InferenceStatusPayload } from "../src/services/apiClient";

const ONLINE_STATUS: InferenceStatusPayload = {
  provider: "ollama",
  base_url: "http://127.0.0.1:11434",
  available: true,
  configured_model: "qwen2.5-coder:1.5b",
  model_available: true,
  latency_ms: 12.4,
  error_code: null,
  error_message: null,
  hardware_profile: {
    id: "low_ram_cpu",
    label: "Low-RAM CPU (6–8 GB usable)",
    description: "Safe defaults for modest RAM.",
    device: "cpu",
    default_threads: 4,
    default_context_length: 2048,
    max_context_length: 4096,
    default_max_tokens: 512,
    max_output_tokens: 1024,
    default_gpu_layers: 0,
    recommended_model_range: "1.5B–2B Q4_K_M",
    recommended_examples: ["qwen2.5-coder:1.5b"],
    estimated_ram_budget_gb: 2.0,
    avx2_assumed: false,
  },
  effective_threads: 4,
  effective_context_length: 2048,
  effective_max_tokens: 512,
  effective_gpu_layers: 0,
  host_memory: { total_gb: 8.0, available_gb: 5.9 },
  models: [
    {
      name: "qwen2.5-coder:1.5b",
      provider: "ollama",
      size_bytes: 986000000,
      parameter_size: "1.5B",
      quantization: "Q4_K_M",
      family: "qwen2",
      modified_at: null,
    },
  ],
  auto_download_enabled: false,
  is_foundation_model: false,
};

const OFFLINE_STATUS: InferenceStatusPayload = {
  ...ONLINE_STATUS,
  available: false,
  model_available: false,
  models: [],
  error_code: "provider_unavailable",
  error_message: "Ollama is not reachable at http://127.0.0.1:11434.",
};

function makeSseStream(chunks: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk));
      }
      controller.close();
    },
  });
}

describe("WorkspacePage (Phase 4)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("shows honest offline error and keeps send disabled when Ollama is unreachable", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: true,
        status: 200,
        json: async () => OFFLINE_STATUS,
      }))
    );

    render(<WorkspacePage />);
    await waitFor(() => {
      expect(screen.getByText("Provider Offline")).toBeInTheDocument();
    });
    expect(screen.getByRole("alert")).toHaveTextContent("Ollama is not reachable");
    expect(screen.getByRole("button", { name: "Send to Local Model" })).toBeDisabled();
  });

  it("streams mocked SSE tokens cleanly when provider and model are available", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/inference/status")) {
          return { ok: true, status: 200, json: async () => ONLINE_STATUS };
        }
        if (url.endsWith("/api/v1/inference/stream")) {
          return {
            ok: true,
            status: 200,
            body: makeSseStream([
              'event: meta\ndata: {"model":"qwen2.5-coder:1.5b","mode":"coder","context_length":2048,"max_tokens":512,"citations":[{"citation_id":"KB-1","doc_id":"doc-1","chunk_id":"chunk-1","title":"Luau Strict","domain":"luau","heading":"Types","source_path":"02-luau-strict.md","score":2.5}]}\n\n',
              'event: token\ndata: {"delta":"--!strict\\n"}\n\n',
              'event: token\ndata: {"delta":"return {}"}\n\n',
              'event: done\ndata: {"model":"qwen2.5-coder:1.5b","provider":"ollama","completion_tokens":4,"done_reason":"stop"}\n\n',
            ]),
          };
        }
        return { ok: false, status: 404, json: async () => ({}) };
      })
    );

    render(<WorkspacePage />);
    await waitFor(() => {
      expect(screen.getByText("Local Ready · ollama")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /^Coder/ }));
    fireEvent.change(screen.getByLabelText("Prompt Input (Coder Mode)"), {
      target: { value: "Return an empty Luau module" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send to Local Model" }));

    await waitFor(() => {
      expect(screen.getByText("Session Transcript")).toBeInTheDocument();
    });
    const transcript = screen.getByLabelText("Inference transcript");
    expect(within(transcript).getByText(/--!strict/)).toBeInTheDocument();
    expect(within(transcript).getByText(/return \{\}/)).toBeInTheDocument();
    expect(within(transcript).getByText("Unverified in Studio")).toBeInTheDocument();
    expect(within(transcript).getByText("KB-1 · luau")).toBeInTheDocument();
  });
});
