import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ModelsPage } from "../src/pages/ModelsPage";
import type { BackendStatusState } from "../src/hooks/useBackendStatus";

const MOCK_BACKEND: BackendStatusState = {
  connection: "online",
  health: {
    status: "ok",
    app_name: "IANKHIM ULTRA",
    tagline: "Your Roblox Development Intelligence",
    version: "0.9.0",
    phase: "phase-9-model-management",
    deployment_mode: "local",
  },
  systemInfo: {
    app_name: "IANKHIM ULTRA",
    version: "0.9.0",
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
    python_version: "3.15.3",
    platform: "Windows-10",
  },
  errorMessage: null,
  lastCheckedAt: "20:00:00",
  refresh: () => {},
};

const MOCK_OVERVIEW = {
  hardware: {
    cpu_name: "Intel Core i3-2100",
    cpu_architecture: "AMD64",
    logical_cores: 4,
    physical_cores: 2,
    ram_total_gb: 12.0,
    ram_available_gb: 8.2,
    gpu_name: "NVIDIA GeForce GTX 660",
    gpu_vram_gb: 2.0,
    os_name: "Windows 10",
    detection_notes: [],
  },
  recommendations: [
    {
      name: "qwen2.5-coder:1.5b",
      provider: "ollama",
      parameter_size: "1.5B",
      quantization: "Q4_K_M",
      approx_size_gb: 1.0,
      min_ram_gb: 5.0,
      recommended_context: 2048,
      notes: "Conservative starter model.",
      installed: false,
    },
  ],
  advisor_disclaimer: "Estimates are approximate.",
  ollama: {
    base_url: "http://127.0.0.1:11434",
    binary_installed: false,
    available: false,
    configured_model: "qwen2.5-coder:3b",
    model_available: false,
    latency_ms: null,
    error_code: "provider_unavailable",
    error_message: "Ollama is not reachable.",
    models: [],
    setup_instructions: ["Install Ollama manually from https://ollama.com."],
  },
  gguf: {
    configured_directory: "data/models",
    resolved_directory: "data/models",
    directory_exists: true,
    accessible: true,
    error_code: null,
    error_message: null,
    preferred_model: null,
    models: [
      {
        filename: "tiny-1.5b-Q4_K_M.gguf",
        relative_path: "tiny-1.5b-Q4_K_M.gguf",
        directory_label: "data/models",
        size_bytes: 900_000_000,
        parameter_hint: "1.5B",
        quantization_hint: "Q4_K_M",
        modified_at: "2026-12-22T00:00:00Z",
        accessible: true,
        error: null,
        is_preferred: false,
        compatibility: "recommended",
        estimated_ram_gb: 2.0,
      },
    ],
    warnings: [],
  },
  library: [
    {
      name: "tiny-1.5b-Q4_K_M.gguf",
      provider: "llamacpp",
      source: "local_gguf",
      size_bytes: 900_000_000,
      parameter_size: "1.5B",
      quantization: "Q4_K_M",
      location: "data/models/tiny-1.5b-Q4_K_M.gguf",
      available: true,
      is_preferred: false,
      compatibility: "recommended",
      estimated_ram_gb: 2.0,
    },
  ],
  mode_configs: {
    default_provider: "ollama",
    default_model: "qwen2.5-coder:3b",
    modes: [
      {
        mode_id: "coder",
        mode_name: "Coder",
        focus: "Strict Luau scripts.",
        override_provider: null,
        override_model: null,
        effective_provider: "ollama",
        effective_model: "qwen2.5-coder:3b",
        is_custom: false,
        available: false,
        availability_note: "Ollama service is offline.",
        compatibility: "recommended",
        estimated_ram_gb: 3.1,
      },
    ],
  },
  auto_download_enabled: false,
  llamacpp_execution_ready: false,
};

describe("ModelsPage (Phase 9)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders library, GGUF scanner, Ollama setup, hardware advisor, and per-mode settings", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/models/overview")) {
        return { ok: true, status: 200, json: async () => MOCK_OVERVIEW };
      }
      if (url.endsWith("/api/v1/models/advisor/estimate") && init?.method === "POST") {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            model_name: "qwen2.5-coder:3b",
            verdict: "recommended",
            estimated_ram_gb: 3.3,
            weights_ram_gb: 1.9,
            kv_cache_gb: 0.5,
            overhead_gb: 0.9,
            usable_budget_gb: 9.0,
            headroom_gb: 5.7,
            parameter_hint: "3B",
            quantization_hint: "Q4_K_M",
            context_length: 4096,
            recommended_context_length: 4096,
            recommended_gpu_layers: 0,
            summary: "Likely fits comfortably.",
            reasons: ["GTX 660 2 GB -> CPU-only recommended."],
            disclaimer: "Estimates are approximate.",
          }),
        };
      }
      if (url.endsWith("/api/v1/models/modes") && init?.method === "PUT") {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            ...MOCK_OVERVIEW.mode_configs,
            modes: [
              {
                ...MOCK_OVERVIEW.mode_configs.modes[0],
                override_model: "qwen2.5-coder:1.5b",
                effective_model: "qwen2.5-coder:1.5b",
                is_custom: true,
              },
            ],
          }),
        };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    });

    vi.stubGlobal("fetch", fetchMock);
    render(<ModelsPage backend={MOCK_BACKEND} />);

    await waitFor(() => {
      expect(screen.getByText("Unified Model Library (1)")).toBeInTheDocument();
    });
    expect(screen.getByText("tiny-1.5b-Q4_K_M.gguf")).toBeInTheDocument();

    // GGUF Scanner tab
    fireEvent.click(screen.getByRole("tab", { name: "GGUF Scanner" }));
    expect(screen.getByText("Local GGUF Directory Scanner")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Set Preferred" })).toBeInTheDocument();

    // Ollama Status tab
    fireEvent.click(screen.getByRole("tab", { name: "Ollama Status" }));
    expect(screen.getByText("Install Ollama manually from https://ollama.com.")).toBeInTheDocument();

    // Hardware Advisor tab
    fireEvent.click(screen.getByRole("tab", { name: "Hardware Advisor" }));
    expect(screen.getByText("Intel Core i3-2100")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Estimate Fit" }));
    await waitFor(() => {
      expect(screen.getByText("Likely fits comfortably.")).toBeInTheDocument();
    });

    // Per-Mode Models tab
    fireEvent.click(screen.getByRole("tab", { name: "Per-Mode Models" }));
    fireEvent.change(screen.getByLabelText("Coder Model"), {
      target: { value: "qwen2.5-coder:1.5b" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save Mode Settings" }));
    await waitFor(() => {
      expect(screen.getByText("Saved per-mode model configuration.")).toBeInTheDocument();
    });
  });
});
