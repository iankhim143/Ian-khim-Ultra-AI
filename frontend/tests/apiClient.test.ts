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
});
