import { afterEach, describe, expect, it, vi } from "vitest";
import { apiUrl, normalizeApiBase } from "./base";
afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});
describe("public API origin", () => {
  it("keeps empty local configuration on the proxy and shares the REST/SSE base", () => {
    vi.stubEnv("VITE_API_BASE_URL", "");
    expect(apiUrl("/snapshot")).toBe("/api/v1/snapshot");
    vi.stubEnv("VITE_API_BASE_URL", "https://campus.onrender.com/");
    expect(apiUrl("/snapshot")).toBe(
      "https://campus.onrender.com/api/v1/snapshot",
    );
    expect(apiUrl("/events")).toBe("https://campus.onrender.com/api/v1/events");
  });
  it.each([
    "http://campus.onrender.com",
    "https://user:secret@campus.onrender.com",
    "https://campus.onrender.com/api",
    "https://campus.onrender.com?key=secret",
    "https://campus.onrender.com/#secret",
    "/api",
    "invalid",
  ])("rejects an unsafe origin %s", (raw) => {
    expect(() => normalizeApiBase(raw)).toThrow("API地址必须是HTTPS服务来源");
  });
  it("allows loopback HTTP only when the document itself is local HTTP", () => {
    vi.stubEnv("VITE_API_BASE_URL", "http://127.0.0.1:8000");
    vi.stubGlobal("location", {
      hostname: "demo.pages.dev",
      protocol: "https:",
    });
    expect(() => apiUrl("/events")).toThrow();
    vi.stubGlobal("location", { hostname: "localhost", protocol: "http:" });
    expect(apiUrl("/events")).toBe("http://127.0.0.1:8000/api/v1/events");
    expect(() => normalizeApiBase("http://example.com", true)).toThrow();
  });
  it.each(["//host/events", "events", "https://host/events"])(
    "rejects non-relative request paths %s",
    (path) => {
      expect(() => apiUrl(path)).toThrow("API路径必须以单个斜杠开头");
    },
  );
});
