import { describe, expect, it } from "vitest";
import { env } from "../src/config/env";

describe("frontend env", () => {
  it("normalizes default apiBaseUrl without trailing slash", () => {
    expect(env.apiBaseUrl).toBe("http://127.0.0.1:8000");
  });
});
