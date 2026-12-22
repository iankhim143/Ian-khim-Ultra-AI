import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { EditorPage } from "../src/pages/EditorPage";

describe("EditorPage (Phase 8)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders Roblox Explorer tree, edits and saves Luau files, highlights syntax, and validates", async () => {
    let files = [
      {
        id: "f-1",
        project_id: "p-1",
        path: "ServerScriptService/Main.server.luau",
        service: "ServerScriptService",
        script_type: "Script" as const,
        content: "--!strict\nlocal ok = true\nprint(ok)\n",
        created_at: "2026-12-22T00:00:00Z",
        updated_at: "2026-12-22T00:00:00Z",
      },
      {
        id: "f-2",
        project_id: "p-1",
        path: "ReplicatedStorage/Shared/Config.luau",
        service: "ReplicatedStorage",
        script_type: "ModuleScript" as const,
        content: "--!strict\nreturn { Version = 1 }\n",
        created_at: "2026-12-22T00:00:00Z",
        updated_at: "2026-12-22T00:00:00Z",
      },
    ];

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/v1/projects") && method === "GET") {
        return {
          ok: true,
          status: 200,
          json: async () => [
            {
              id: "p-1",
              name: "Obby Pro",
              description: "Test",
              genre: "Obby",
              status: "active",
              created_at: "2026-12-22T00:00:00Z",
              updated_at: "2026-12-22T00:00:00Z",
            },
          ],
        };
      }
      if (url.endsWith("/api/v1/projects/p-1/files") && method === "GET") {
        return { ok: true, status: 200, json: async () => files };
      }
      if (url.endsWith("/api/v1/projects/p-1/files/f-1") && method === "PATCH") {
        const body = JSON.parse(String(init?.body ?? "{}")) as { content?: string };
        files = files.map((f) =>
          f.id === "f-1" ? { ...f, content: body.content ?? f.content } : f
        );
        return { ok: true, status: 200, json: async () => files[0] };
      }
      if (url.endsWith("/api/v1/builder/projects/p-1/validate") && method === "POST") {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            project_id: "p-1",
            project_name: "Obby Pro",
            file_count: 2,
            luau_file_count: 2,
            verification_status: "unverified_in_studio",
            validation: {
              valid: true,
              checks_run: ["strict_pragma", "placement"],
              error_count: 0,
              warning_count: 0,
              issues: [],
            },
          }),
        };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    });

    vi.stubGlobal("fetch", fetchMock);
    render(<EditorPage />);

    await waitFor(() => {
      expect(screen.getByText("Explorer (2)")).toBeInTheDocument();
    });

    const tree = screen.getByRole("list", { name: "Roblox Explorer tree" });
    expect(within(tree).getByText("ReplicatedStorage")).toBeInTheDocument();
    expect(within(tree).getByText("ServerScriptService")).toBeInTheDocument();

    // Select ServerScriptService/Main.server.luau and edit
    fireEvent.click(screen.getByRole("button", { name: /Main\.server\.luau/ }));
    const editor = screen.getByLabelText("File Content Editor") as HTMLTextAreaElement;
    fireEvent.change(editor, { target: { value: "--!strict\nprint('updated')\n" } });
    expect(screen.getByText("Unsaved changes")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Save File" }));
    await waitFor(() => {
      expect(screen.getByText("Saved ServerScriptService/Main.server.luau")).toBeInTheDocument();
    });

    // Switch to syntax-highlighted view
    fireEvent.click(screen.getByRole("button", { name: "Highlighted" }));
    expect(
      screen.getByRole("region", {
        name: "Highlighted source for ServerScriptService/Main.server.luau",
      })
    ).toBeInTheDocument();

    // Validate project
    fireEvent.click(screen.getByRole("button", { name: "Validate" }));
    await waitFor(() => {
      expect(screen.getByText("Validation Passed")).toBeInTheDocument();
    });
  });
});
