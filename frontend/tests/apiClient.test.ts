import { afterEach, describe, expect, it, vi } from "vitest";
import { apiClient, ApiClientError } from "../src/services/apiClient";

describe("apiClient", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("parses health payload on 200 OK", async () => {
    const payload = {
      status: "ok",
      app_name: "IANKHIM ULTRA",
      tagline: "Your Roblox Development Intelligence",
      version: "0.1.0",
      phase: "phase-1-foundation",
      deployment_mode: "local",
    };

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => payload,
      })
    );

    const res = await apiClient.getHealth();
    expect(res).toEqual(payload);
  });

  it("throws ApiClientError with structured backend error envelope", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 503,
        json: async () => ({
          error: { code: "service_unavailable", message: "Backend initializing" },
        }),
      })
    );

    await expect(apiClient.getSystemInfo()).rejects.toMatchObject({
      name: "ApiClientError",
      status: 503,
      code: "service_unavailable",
      message: "Backend initializing",
    });

    try {
      await apiClient.getSystemInfo();
    } catch (err) {
      expect(err).toBeInstanceOf(ApiClientError);
    }
  });

  it("propagates network errors when backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(apiClient.getHealth()).rejects.toThrow("Failed to fetch");
  });

  it("wires project file, patch, conversation, message, and deleteSetting endpoints", async () => {
    const calls: Array<{ url: string; method: string }> = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        calls.push({ url: String(input), method: init?.method ?? "GET" });
        const status = init?.method === "DELETE" ? 204 : 200;
        return {
          ok: true,
          status,
          json: async () => ({}),
        };
      })
    );

    await apiClient.updateProject("p1", { name: "Renamed" });
    await apiClient.listProjectFiles("p1");
    await apiClient.upsertProjectFile("p1", {
      path: "ServerScriptService/Main.server.luau",
      service: "ServerScriptService",
      script_type: "Script",
      content: "--!strict",
    });
    await apiClient.deleteProjectFile("p1", "f1");
    await apiClient.updateProjectMemory("p1", "m1", { title: "Updated" });
    await apiClient.listConversations("p1");
    await apiClient.createConversation({ project_id: "p1", mode: "coder", title: "Thread" });
    await apiClient.getConversation("c1");
    await apiClient.updateConversation("c1", { title: "Thread v2" });
    await apiClient.addMessage("c1", { role: "user", content: "Hello" });
    await apiClient.deleteConversation("c1");
    await apiClient.deleteSetting("default_model");

    expect(calls).toEqual([
      { url: "http://127.0.0.1:8000/api/v1/projects/p1", method: "PATCH" },
      { url: "http://127.0.0.1:8000/api/v1/projects/p1/files", method: "GET" },
      { url: "http://127.0.0.1:8000/api/v1/projects/p1/files", method: "PUT" },
      { url: "http://127.0.0.1:8000/api/v1/projects/p1/files/f1", method: "DELETE" },
      { url: "http://127.0.0.1:8000/api/v1/projects/p1/memories/m1", method: "PATCH" },
      { url: "http://127.0.0.1:8000/api/v1/conversations?project_id=p1", method: "GET" },
      { url: "http://127.0.0.1:8000/api/v1/conversations", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/conversations/c1", method: "GET" },
      { url: "http://127.0.0.1:8000/api/v1/conversations/c1", method: "PATCH" },
      { url: "http://127.0.0.1:8000/api/v1/conversations/c1/messages", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/conversations/c1", method: "DELETE" },
      { url: "http://127.0.0.1:8000/api/v1/settings/default_model", method: "DELETE" },
    ]);
  });

  it("wires Phase 5 knowledge base endpoints cleanly", async () => {
    const calls: Array<{ url: string; method: string }> = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        calls.push({ url: String(input), method: init?.method ?? "GET" });
        return { ok: true, status: 200, json: async () => ({}) };
      })
    );

    await apiClient.getKnowledgeStats();
    await apiClient.listKnowledgeDocuments("datastore");
    await apiClient.getKnowledgeDocument("doc-1");
    await apiClient.searchKnowledge({ query: "UpdateAsync", domain: "datastore", limit: 3 });
    await apiClient.reindexKnowledge(true);
    await apiClient.listAiModes();
    await apiClient.listBuilderGenres();
    await apiClient.previewGameBuild({ title: "Demo", genre: "obby", core_concept: "Test obby" });
    await apiClient.generateGameBuild({ title: "Demo", genre: "obby", core_concept: "Test obby" });
    await apiClient.validateProjectWorkspace("p1");

    expect(calls).toEqual([
      { url: "http://127.0.0.1:8000/api/v1/knowledge/stats", method: "GET" },
      { url: "http://127.0.0.1:8000/api/v1/knowledge/documents?domain=datastore", method: "GET" },
      { url: "http://127.0.0.1:8000/api/v1/knowledge/documents/doc-1", method: "GET" },
      { url: "http://127.0.0.1:8000/api/v1/knowledge/search", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/knowledge/reindex", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/inference/modes", method: "GET" },
      { url: "http://127.0.0.1:8000/api/v1/builder/genres", method: "GET" },
      { url: "http://127.0.0.1:8000/api/v1/builder/preview", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/builder/generate", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/builder/projects/p1/validate", method: "POST" },
    ]);
  });

  it("supports Phase 8 file update, export preview, and ZIP download wrappers", async () => {
    const calls: Array<{ url: string; method: string }> = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        calls.push({ url, method: init?.method ?? "GET" });
        if (url.includes("/export/preview")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              project_id: "p1",
              archive_name: "demo-p1.zip",
              file_count: 1,
            }),
          };
        }
        if (url.includes("/export")) {
          return {
            ok: true,
            status: 200,
            headers: new Headers({
              "Content-Disposition": 'attachment; filename="demo-p1.zip"',
              "X-Export-Archive-Name": "demo-p1.zip",
              "X-Export-File-Count": "1",
            }),
            blob: async () => new Blob(["PK"], { type: "application/zip" }),
          };
        }
        return { ok: true, status: 200, json: async () => ({ id: "f1" }) };
      })
    );

    await apiClient.updateProjectFile("p1", "f1", { content: "--!strict\nreturn {}\n" });
    await apiClient.getProjectExportPreview("p1", { include_memories: false, include_docs: false });
    const zip = await apiClient.downloadProjectExportZip("p1", { save_copy: true });

    expect(zip.filename).toBe("demo-p1.zip");
    expect(zip.fileCount).toBe(1);
    expect(calls).toEqual([
      { url: "http://127.0.0.1:8000/api/v1/projects/p1/files/f1", method: "PATCH" },
      {
        url: "http://127.0.0.1:8000/api/v1/projects/p1/export/preview?include_memories=false&include_docs=false",
        method: "GET",
      },
      {
        url: "http://127.0.0.1:8000/api/v1/projects/p1/export?save_copy=true",
        method: "GET",
      },
    ]);
  });

  it("supports Phase 9 Model Management API wrappers", async () => {
    const calls: Array<{ url: string; method: string }> = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        calls.push({ url: String(input), method: init?.method ?? "GET" });
        return { ok: true, status: 200, json: async () => ({}) };
      })
    );

    await apiClient.getModelManagementOverview();
    await apiClient.scanGgufModels("data/models", true);
    await apiClient.setPreferredGgufModel("qwen.gguf");
    await apiClient.testOllamaConnection("http://127.0.0.1:11434");
    await apiClient.estimateModelCompatibility({ model_name: "qwen2.5-coder:3b" });
    await apiClient.updateModeModelConfigs([
      { mode_id: "coder", provider: "ollama", model: "qwen2.5-coder:1.5b" },
    ]);
    await apiClient.resetModeModelConfig("coder");
    await apiClient.resetAllModeModelConfigs();

    expect(calls).toEqual([
      { url: "http://127.0.0.1:8000/api/v1/models/overview", method: "GET" },
      { url: "http://127.0.0.1:8000/api/v1/models/gguf/scan", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/models/gguf/preferred", method: "PUT" },
      { url: "http://127.0.0.1:8000/api/v1/models/ollama/test", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/models/advisor/estimate", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/models/modes", method: "PUT" },
      { url: "http://127.0.0.1:8000/api/v1/models/modes/coder", method: "DELETE" },
      { url: "http://127.0.0.1:8000/api/v1/models/modes/reset", method: "POST" },
    ]);
  });

  it("supports Phase 10 Studio Bridge API wrappers", async () => {
    const calls: Array<{ url: string; method: string }> = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        calls.push({ url: String(input), method: init?.method ?? "GET" });
        return { ok: true, status: 200, json: async () => ({}) };
      })
    );

    await apiClient.getStudioStatus();
    await apiClient.enableStudioBridge();
    await apiClient.disconnectStudioBridge();
    await apiClient.previewStudioSync("p1", false);
    await apiClient.applyStudioSync("p1", { user_approved: true, approved_paths: [] });
    await apiClient.validateProjectLuauForStudio("p1");

    expect(calls).toEqual([
      { url: "http://127.0.0.1:8000/api/v1/studio/status", method: "GET" },
      { url: "http://127.0.0.1:8000/api/v1/studio/session/enable", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/studio/session/disconnect", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/studio/projects/p1/preview", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/studio/projects/p1/apply", method: "POST" },
      { url: "http://127.0.0.1:8000/api/v1/studio/projects/p1/validate", method: "POST" },
    ]);
  });

  it("translates network TypeError (Failed to fetch) into actionable ApiClientError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    await expect(apiClient.enableStudioBridge()).rejects.toMatchObject({
      name: "ApiClientError",
      status: 0,
      code: "network_error",
      message: expect.stringContaining("http://127.0.0.1:8000"),
    });
  });
});
