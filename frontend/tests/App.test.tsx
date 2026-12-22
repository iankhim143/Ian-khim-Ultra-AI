import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../src/App";
import type { HealthPayload, SystemInfoPayload } from "../src/services/apiClient";

const MOCK_HEALTH: HealthPayload = {
  status: "ok",
  app_name: "IANKHIM ULTRA",
  tagline: "Your Roblox Development Intelligence",
  version: "0.1.0",
  phase: "phase-3-database",
  deployment_mode: "local",
};

const MOCK_SYSTEM: SystemInfoPayload = {
  app_name: "IANKHIM ULTRA",
  version: "0.1.0",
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
      if (url.endsWith("/api/v1/settings")) {
        return { ok: true, status: 200, json: async () => ({ settings: {} }) };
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

    // Verify AI Workspace mode selector & disabled send button
    fireEvent.click(within(nav).getByRole("button", { name: /^AI Workspace/ }));
    fireEvent.click(screen.getByRole("button", { name: /^Auditor/ }));
    expect(screen.getByText("Active Mode: Auditor")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Send to Local Model (Phase 4/6)" })
    ).toBeDisabled();
  });
});
