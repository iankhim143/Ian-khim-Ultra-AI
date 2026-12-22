import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../src/App";
import type { HealthPayload, SystemInfoPayload } from "../src/services/apiClient";

const MOCK_HEALTH: HealthPayload = {
  status: "ok",
  app_name: "IANKHIM ULTRA",
  tagline: "Your Roblox Development Intelligence",
  version: "0.10.0",
  phase: "phase-10-studio-integration",
  deployment_mode: "local",
};

const MOCK_SYSTEM: SystemInfoPayload = {
  app_name: "IANKHIM ULTRA",
  version: "0.10.0",
  environment: "development",
  deployment_mode: "local",
  inference_provider: "ollama",
  inference_device: "cpu",
  inference_threads: 4,
  inference_context_length: 4096,
  inference_gpu_layers: 0,
  default_model: "qwen2.5-coder:3b",
  server_token_configured: false,
  database_ready: true,
  python_version: "3.11.9",
  platform: "Windows-10",
};

function mockOnlineBackend() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/health")) {
        return { ok: true, status: 200, json: async () => MOCK_HEALTH };
      }
      if (url.endsWith("/api/v1/system/info")) {
        return { ok: true, status: 200, json: async () => MOCK_SYSTEM };
      }
      if (url.endsWith("/api/v1/projects")) {
        return { ok: true, status: 200, json: async () => [] };
      }
      if (url.includes("/files")) {
        return { ok: true, status: 200, json: async () => [] };
      }
      if (url.endsWith("/api/v1/settings")) {
        return { ok: true, status: 200, json: async () => ({ settings: {} }) };
      }
      if (url.endsWith("/api/v1/knowledge/stats")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            total_documents: 11,
            total_chunks: 24,
            domains: ["datastore", "luau", "remotes"],
            fts5_ready: true,
            last_updated_at: "2026-12-22T12:00:00+00:00",
          }),
        };
      }
      if (url.includes("/api/v1/knowledge/documents")) {
        return { ok: true, status: 200, json: async () => [] };
      }
      if (url.endsWith("/api/v1/inference/modes")) {
        return { ok: true, status: 200, json: async () => ({ modes: [] }) };
      }
      if (url.endsWith("/api/v1/builder/genres")) {
        return { ok: true, status: 200, json: async () => [] };
      }
      if (url.endsWith("/api/v1/studio/status")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            state: "disabled",
            localhost_only: true,
            bridge_enabled: false,
            token_configured: false,
            connected: false,
            session: null,
            studio_runtime_verified: false,
            setup_instructions: [],
            security_notes: [],
            last_sync: null,
          }),
        };
      }
      if (url.endsWith("/api/v1/models/modes")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            default_provider: "ollama",
            default_model: "qwen2.5-coder:3b",
            modes: [],
          }),
        };
      }
      if (url.endsWith("/api/v1/models/overview")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            hardware: {
              cpu_name: "Test CPU",
              cpu_architecture: "AMD64",
              logical_cores: 4,
              physical_cores: null,
              ram_total_gb: 8.0,
              ram_available_gb: 5.9,
              gpu_name: null,
              gpu_vram_gb: null,
              os_name: "Windows 10",
              detection_notes: [],
            },
            recommendations: [],
            advisor_disclaimer: "Approximate.",
            ollama: {
              base_url: "http://127.0.0.1:11434",
              binary_installed: false,
              available: false,
              configured_model: "qwen2.5-coder:3b",
              model_available: false,
              latency_ms: null,
              error_code: "provider_unavailable",
              error_message: "Offline",
              models: [],
              setup_instructions: [],
            },
            gguf: {
              configured_directory: "data/models",
              resolved_directory: "data/models",
              directory_exists: true,
              accessible: true,
              error_code: null,
              error_message: null,
              preferred_model: null,
              models: [],
              warnings: [],
            },
            library: [],
            mode_configs: {
              default_provider: "ollama",
              default_model: "qwen2.5-coder:3b",
              modes: [],
            },
            auto_download_enabled: false,
            llamacpp_execution_ready: false,
          }),
        };
      }
      if (url.endsWith("/api/v1/inference/status")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            provider: "ollama",
            base_url: "http://127.0.0.1:11434",
            available: false,
            configured_model: "qwen2.5-coder:3b",
            model_available: false,
            latency_ms: null,
            error_code: "provider_unavailable",
            error_message: "Ollama is not reachable at http://127.0.0.1:11434.",
            hardware_profile: {
              id: "legacy_cpu",
              label: "Legacy CPU (i3-2100 / 12 GB RAM)",
              description: "Conservative CPU-first defaults.",
              device: "cpu",
              default_threads: 4,
              default_context_length: 4096,
              max_context_length: 8192,
              default_max_tokens: 1024,
              max_output_tokens: 2048,
              default_gpu_layers: 0,
              recommended_model_range: "1.5B–3B Q4_K_M",
              recommended_examples: ["qwen2.5-coder:1.5b"],
              estimated_ram_budget_gb: 3.2,
              avx2_assumed: false,
            },
            effective_threads: 4,
            effective_context_length: 4096,
            effective_max_tokens: 1024,
            effective_gpu_layers: 0,
            host_memory: { total_gb: 8.0, available_gb: 5.9 },
            models: [],
            auto_download_enabled: false,
            is_foundation_model: false,
          }),
        };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    })
  );
}

describe("IANKHIM ULTRA IDE shell", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders loading state then online dashboard telemetry", async () => {
    const resolvers: Array<() => void> = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input);
        return new Promise((resolve) => {
          resolvers.push(() => {
            if (url.endsWith("/api/v1/health")) {
              resolve({ ok: true, json: async () => MOCK_HEALTH });
            } else if (url.endsWith("/api/v1/system/info")) {
              resolve({ ok: true, json: async () => MOCK_SYSTEM });
            } else {
              resolve({ ok: false, status: 404, json: async () => ({}) });
            }
          });
        });
      })
    );

    render(<App />);
    expect(screen.getByText("CHECKING")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Refresh backend status" })).toBeDisabled();

    resolvers.forEach((fn) => fn());

    await waitFor(() => {
      expect(screen.getByText("API ONLINE")).toBeInTheDocument();
    });
    expect(screen.getByText("Connected")).toBeInTheDocument();
    expect(within(screen.getByRole("main")).getByText(/qwen2\.5-coder:3b/)).toBeInTheDocument();
  });

  it("renders offline state and retries cleanly when backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("Connection refused")));

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("API OFFLINE")).toBeInTheDocument();
    });
    expect(screen.getByRole("alert")).toHaveTextContent("Connection refused");

    mockOnlineBackend();
    fireEvent.click(screen.getByRole("button", { name: "Retry Connection" }));

    await waitFor(() => {
      expect(screen.getByText("API ONLINE")).toBeInTheDocument();
    });
  });

  it("navigates across all 8 modules and enforces honest disabled states", async () => {
    mockOnlineBackend();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("API ONLINE")).toBeInTheDocument();
    });

    const navLabels = [
      "AI Workspace",
      "Game Builder",
      "Projects",
      "Code Viewer & Editor",
      "Studio Bridge",
      "Knowledge Base",
      "Model Manager",
      "Settings",
      "Dashboard",
    ];

    const nav = screen.getByRole("navigation", { name: "Primary module navigation" });
    for (const label of navLabels) {
      fireEvent.click(within(nav).getByRole("button", { name: new RegExp(`^${label}`) }));
      expect(screen.getByRole("heading", { level: 1, name: label })).toBeInTheDocument();
    }

    // Verify AI Workspace mode selector & disabled send button when Ollama is offline
    fireEvent.click(within(nav).getByRole("button", { name: /^AI Workspace/ }));
    fireEvent.click(screen.getByRole("button", { name: /^Auditor/ }));
    expect(screen.getByText("Active Mode: Auditor")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Send to Local Model" })
    ).toBeDisabled();
  });
});
