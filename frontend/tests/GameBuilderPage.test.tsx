import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { GameBuilderPage } from "../src/pages/GameBuilderPage";
import type { GameBuildBundlePayload } from "../src/services/apiClient";

const MOCK_BUNDLE: GameBuildBundlePayload = {
  title: "Skyline Obby",
  genre: "obby",
  generation_mode: "deterministic_blueprint",
  verification_status: "generated_unverified",
  disclaimer: "Unverified in Roblox Studio.",
  gdd: {
    title: "Skyline Obby",
    genre: "obby",
    core_concept: "Checkpoint obby with coins and trails.",
    target_players: 16,
    core_loop: ["Spawn at checkpoint", "Reach next stage", "Earn Coins"],
    mechanics: ["Server-verified sequential checkpoint progression"],
    progression: ["Tier 1: Coins threshold = 250"],
    economy: ["Primary Currency: Coins"],
    ui_map: ["HUDController (ResetOnSpawn=false)"],
    multiplayer_notes: ["Designed for up to 16 concurrent players per server."],
    monetization_notes: ["Monetization disabled by request."],
  },
  folder_tree: ["ReplicatedStorage/Shared", "ServerScriptService/Services", "docs"],
  remotes: [
    {
      name: "ClaimCheckpoint",
      remote_type: "RemoteEvent",
      direction: "client_to_server",
      payload_schema: "{ actionKey: string }",
      validation_rules: ["Per-player os.clock() cooldown check"],
      cooldown_seconds: 0.5,
    },
  ],
  datastore: {
    enabled: true,
    store_name: "Skyline_Obby_PlayerData_v1",
    schema_version: 1,
    retry_attempts: 4,
    autosave_seconds: 90,
    save_triggers: ["PlayerRemoving", "game:BindToClose"],
    fields: [{ name: "Coins", luau_type: "number", default_value: "0", purpose: "Currency" }],
  },
  files: [
    {
      path: "ServerScriptService/Services/GameplayService.luau",
      service: "ServerScriptService",
      script_type: "ModuleScript",
      role: "Genre core loop",
      content: "--!strict\nreturn {}",
      line_count: 2,
      depends_on: ["ReplicatedStorage/Shared/GameConfig.luau"],
      verification_status: "generated_unverified",
      action: "created",
    },
  ],
  dependencies: [
    {
      from_path: "ServerScriptService/Services/GameplayService.luau",
      to_path: "ReplicatedStorage/Shared/GameConfig.luau",
      reason: "GameplayService imports GameConfig",
    },
  ],
  validation: {
    valid: true,
    checks_run: ["luau_strict_pragma", "dependency_integrity_and_cycles"],
    error_count: 0,
    warning_count: 0,
    issues: [],
  },
  studio_instructions: ["Paste modules into matching Roblox Studio services and run a local test."],
  knowledge_citations: [
    {
      citation_id: "KB-1",
      doc_id: "d1",
      chunk_id: "c1",
      title: "Server-Client Architecture",
      domain: "architecture",
      heading: "Authority Rules",
      source_path: "03-server-client-architecture.md",
      score: 4.1,
    },
  ],
  ai_enrichment: {
    status: "not_requested",
    provider: null,
    model: null,
    notes: null,
    error_code: null,
  },
  saved_summary: {
    project_id: "proj-1",
    project_name: "Skyline Obby",
    project_created: true,
    files_created: 1,
    files_updated: 0,
    files_kept_existing: 0,
    memories_created: 3,
  },
};

describe("GameBuilderPage (Phase 7)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("previews modular game blueprint, switches inspector tabs, and saves to project workspace", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/builder/genres")) {
          return {
            ok: true,
            status: 200,
            json: async () => [
              {
                id: "obby",
                label: "Obby (Obstacle Course)",
                description: "Checkpoint obby",
                default_core_loop: ["Spawn", "Jump"],
                default_features: ["checkpoints"],
                recommended_players: 16,
              },
            ],
          };
        }
        if (url.endsWith("/api/v1/projects")) {
          return { ok: true, status: 200, json: async () => [] };
        }
        if (url.endsWith("/api/v1/builder/preview")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({ ...MOCK_BUNDLE, saved_summary: null }),
          };
        }
        if (url.endsWith("/api/v1/builder/generate")) {
          return { ok: true, status: 200, json: async () => MOCK_BUNDLE };
        }
        return { ok: false, status: 404, json: async () => ({}) };
      })
    );

    render(<GameBuilderPage />);
    await waitFor(() => {
      expect(screen.getByText("1 Genre Templates")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Preview Blueprint" }));
    await waitFor(() => {
      expect(screen.getByLabelText("Game builder inspector")).toBeInTheDocument();
    });

    const inspector = screen.getByLabelText("Game builder inspector");
    expect(within(inspector).getByText("Spawn at checkpoint")).toBeInTheDocument();

    fireEvent.click(within(inspector).getByRole("tab", { name: "Remotes & DataStore" }));
    expect(within(inspector).getByText("ClaimCheckpoint")).toBeInTheDocument();

    fireEvent.click(within(inspector).getByRole("tab", { name: "Dependencies & Validation" }));
    expect(within(inspector).getByText("dependency_integrity_and_cycles")).toBeInTheDocument();

    fireEvent.click(within(inspector).getByRole("tab", { name: "Studio Checklist & Citations" }));
    expect(within(inspector).getByText(/KB-1 · architecture/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Save to Project Workspace" }));
    await waitFor(() => {
      expect(screen.getByText(/Saved to project "Skyline Obby"/)).toBeInTheDocument();
    });
  });
});
