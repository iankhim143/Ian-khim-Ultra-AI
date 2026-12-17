import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ProjectsPage } from "../src/pages/ProjectsPage";

describe("ProjectsPage (Phase 3)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("loads projects and creates a new project via /api/v1/projects", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/projects") && (!init?.method || init.method === "GET")) {
        return { ok: true, status: 200, json: async () => [] };
      }
      if (url.endsWith("/api/v1/projects") && init?.method === "POST") {
        return {
          ok: true,
          status: 201,
          json: async () => ({
            id: "proj-1",
            name: "Arena Royale",
            description: "Round-based combat",
            genre: "Fighting",
            status: "active",
            created_at: "2026-12-17T00:00:00Z",
            updated_at: "2026-12-17T00:00:00Z",
          }),
        };
      }
      if (url.endsWith("/api/v1/projects/proj-1/memories")) {
        return { ok: true, status: 200, json: async () => [] };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    });

    vi.stubGlobal("fetch", fetchMock);
    render(<ProjectsPage />);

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
    expect(screen.getByRole("button", { name: "Export ZIP (Phase 8)" })).toBeDisabled();
  });
});
