import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ProjectsPage } from "../src/pages/ProjectsPage";

describe("ProjectsPage (Phase 8)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("creates, edits, archives projects and previews/downloads Rojo ZIP exports", async () => {
    let projectState = {
      id: "proj-1",
      name: "Arena Royale",
      description: "Round-based combat",
      genre: "Fighting",
      status: "active" as "active" | "archived",
      created_at: "2026-12-17T00:00:00Z",
      updated_at: "2026-12-17T00:00:00Z",
    };

    const createObjectUrlSpy = vi.fn(() => "blob:mock-zip");
    const revokeObjectUrlSpy = vi.fn();
    Object.defineProperty(URL, "createObjectURL", { value: createObjectUrlSpy, configurable: true });
    Object.defineProperty(URL, "revokeObjectURL", { value: revokeObjectUrlSpy, configurable: true });
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/v1/projects") && method === "GET") {
        return { ok: true, status: 200, json: async () => [] };
      }
      if (url.endsWith("/api/v1/projects") && method === "POST") {
        return { ok: true, status: 201, json: async () => projectState };
      }
      if (url.endsWith("/api/v1/projects/proj-1") && method === "PATCH") {
        const body = JSON.parse(String(init?.body ?? "{}")) as Partial<typeof projectState>;
        projectState = { ...projectState, ...body };
        return { ok: true, status: 200, json: async () => projectState };
      }
      if (url.endsWith("/api/v1/projects/proj-1/memories") && method === "GET") {
        return { ok: true, status: 200, json: async () => [] };
      }
      if (url.includes("/api/v1/projects/proj-1/export/preview")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            project_id: "proj-1",
            project_name: projectState.name,
            archive_name: "arena-royale-proj-1.zip",
            file_count: 3,
            luau_file_count: 2,
            memory_count: 0,
            total_content_bytes: 512,
            include_memories: true,
            include_docs: true,
            included_paths: ["default.project.json", "README.md", "src/ServerScriptService/Main.server.luau"],
            naming_notes: [],
            rojo_project: { name: "arena-royale", tree: { $className: "DataModel" } },
            verification_status: "unverified_in_studio",
            disclaimer: "Unverified until tested in Roblox Studio.",
          }),
        };
      }
      if (url.includes("/api/v1/projects/proj-1/export")) {
        return {
          ok: true,
          status: 200,
          headers: new Headers({
            "Content-Disposition": 'attachment; filename="arena-royale-proj-1.zip"',
            "X-Export-Archive-Name": "arena-royale-proj-1.zip",
            "X-Export-File-Count": "3",
          }),
          blob: async () => new Blob(["PK-mock"], { type: "application/zip" }),
        };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    });

    vi.stubGlobal("fetch", fetchMock);
    const onOpenEditor = vi.fn();
    render(<ProjectsPage onOpenEditor={onOpenEditor} />);

    await waitFor(() => {
      expect(screen.getByText("Saved Projects (0)")).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText("Project Name"), {
      target: { value: "Arena Royale" },
    });
    fireEvent.change(screen.getByLabelText("Genre"), {
      target: { value: "Fighting" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Project" }));

    await waitFor(() => {
      expect(screen.getByText("Saved Projects (1)")).toBeInTheDocument();
    });
    expect(screen.getByText("Project Memory: Arena Royale")).toBeInTheDocument();
    expect(screen.getByText("proj-1")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Copy Project ID" })).toBeInTheDocument();

    // Archive project
    fireEvent.click(screen.getByRole("button", { name: "Archive" }));
    await waitFor(() => {
      expect(screen.getByText('Project "Arena Royale" marked archived.')).toBeInTheDocument();
    });

    // Preview export
    fireEvent.click(screen.getByRole("button", { name: "Preview Export" }));
    await waitFor(() => {
      expect(screen.getByText("arena-royale-proj-1.zip")).toBeInTheDocument();
    });

    // Trigger live ZIP download
    fireEvent.click(screen.getByRole("button", { name: "Download ZIP" }));
    await waitFor(() => {
      expect(createObjectUrlSpy).toHaveBeenCalledTimes(1);
      expect(clickSpy).toHaveBeenCalledTimes(1);
    });

    // Open in Editor callback
    fireEvent.click(screen.getByRole("button", { name: "Open in Editor" }));
    expect(onOpenEditor).toHaveBeenCalledWith("proj-1");
  });
});
