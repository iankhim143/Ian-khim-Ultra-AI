import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { StudioPage } from "../src/pages/StudioPage";

describe("StudioPage (Phase 10)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("enables local bridge, previews sync changes, approves sync, and runs static Luau validation", async () => {
    let bridgeEnabled = false;

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/v1/projects") && method === "GET") {
        return {
          ok: true,
          status: 200,
          json: async () => [
            {
              id: "proj-1",
              name: "Obby Sync",
              description: "Test",
              genre: "Obby",
              status: "active",
              created_at: "2026-12-22T00:00:00Z",
              updated_at: "2026-12-22T00:00:00Z",
            },
          ],
        };
      }
      if (url.endsWith("/api/v1/studio/status")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            state: bridgeEnabled ? "waiting_for_studio" : "disabled",
            localhost_only: true,
            bridge_enabled: bridgeEnabled,
            token_configured: bridgeEnabled,
            connected: false,
            session: null,
            studio_runtime_verified: false,
            setup_instructions: ["Download IANKHIM_ULTRA_StudioBridge.lua."],
            security_notes: ["Localhost-only by default."],
            last_sync: null,
          }),
        };
      }
      if (url.endsWith("/api/v1/studio/session/enable") && method === "POST") {
        bridgeEnabled = true;
        return {
          ok: true,
          status: 200,
          json: async () => ({
            state: "waiting_for_studio",
            pairing_token: "test-token-1234567890",
            token_hint: "test…7890",
            expires_note: "Valid until disconnected.",
            localhost_url: "http://127.0.0.1:8000",
            setup_instructions: [],
          }),
        };
      }
      if (url.endsWith("/api/v1/studio/projects/proj-1/preview") && method === "POST") {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            project_id: "proj-1",
            project_name: "Obby Sync",
            total_local_files: 1,
            create_count: 1,
            update_count: 0,
            unchanged_count: 0,
            conflict_count: 0,
            studio_only_count: 0,
            items: [
              {
                path: "ServerScriptService/Main.server.luau",
                service: "ServerScriptService",
                script_type: "Script",
                action: "create",
                local_hash: "abc12345",
                studio_hash: null,
                local_bytes: 40,
                reason: "File does not exist in Studio yet.",
                requires_resolution: false,
              },
            ],
            verification_status: "unverified_in_studio",
            disclaimer: "Sync only writes approved files.",
          }),
        };
      }
      if (url.endsWith("/api/v1/studio/projects/proj-1/apply") && method === "POST") {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            project_id: "proj-1",
            project_name: "Obby Sync",
            applied_at: "2026-12-22T12:00:00Z",
            files_to_write: [
              {
                path: "ServerScriptService/Main.server.luau",
                service: "ServerScriptService",
                script_type: "Script",
                action: "create",
                content_hash: "abc12345",
                content: "--!strict\nprint('ok')",
              },
            ],
            skipped_paths: [],
            preserved_studio_only_paths: [],
            auto_executed: false,
            verification_status: "unverified_in_studio",
            summary: "Prepared 1 approved file(s) for Studio sync.",
          }),
        };
      }
      if (url.endsWith("/api/v1/studio/projects/proj-1/validate") && method === "POST") {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            project_id: "proj-1",
            project_name: "Obby Sync",
            file_count: 1,
            luau_file_count: 1,
            valid: true,
            checks_run: ["luau_delimiter_and_string_syntax"],
            error_count: 0,
            warning_count: 0,
            info_count: 0,
            issues: [],
            remotes_found: [],
            check_kind: "automated_static_check",
            studio_execution_verified: false,
            disclaimer: "Static check only.",
          }),
        };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    });

    vi.stubGlobal("fetch", fetchMock);
    render(<StudioPage />);

    await waitFor(() => {
      expect(screen.getAllByText("Bridge Disabled").length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getByText("proj-1")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Copy Project ID" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Enable Local Bridge" }));
    await waitFor(() => {
      expect(screen.getByText("test-token-1234567890")).toBeInTheDocument();
    });

    // Switch to Sync Preview
    fireEvent.click(screen.getByRole("tab", { name: "Sync Preview" }));
    fireEvent.click(screen.getByRole("button", { name: "Preview Changes" }));
    await waitFor(() => {
      expect(screen.getByText("ServerScriptService/Main.server.luau")).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: "Approve & Prepare Sync" }));
    await waitFor(() => {
      expect(screen.getAllByText("Prepared 1 approved file(s) for Studio sync.").length).toBeGreaterThanOrEqual(1);
    });

    // Switch to Luau Validator
    fireEvent.click(screen.getByRole("tab", { name: "Luau Validator" }));
    fireEvent.click(screen.getByRole("button", { name: "Run Static Validation" }));
    await waitFor(() => {
      expect(screen.getByText("Static Checks Passed")).toBeInTheDocument();
      expect(screen.getByText("Studio Verified: No")).toBeInTheDocument();
    });
  });
});
