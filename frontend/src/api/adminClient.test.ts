import { afterEach, expect, it, vi } from "vitest";
import { get, post } from "./client";
import { useAuth } from "../state/auth";
import { useActivity } from "../state/activity";
afterEach(() => {
  useAuth.getState().setSession(null);
  useActivity.setState({ suspended: null });
  vi.unstubAllGlobals();
  vi.useRealTimers();
});
const reply = () =>
  new Response(JSON.stringify({ data: { ok: true }, request_id: "r-admin" }));
it("adds Bearer to mutations and session validation, and confirms reset without changing its payload", async () => {
  const session = {
    token: "b".repeat(43),
    expires_at: new Date(Date.now() + 60_000).toISOString(),
    role: "admin" as const,
  };
  useAuth.getState().setSession(session, true);
  const fetcher = vi.fn().mockImplementation(async () => reply());
  vi.stubGlobal("fetch", fetcher);
  const reset = { action: "reset", operation_id: "unchanged" };
  await post("/simulator/actions", reset);
  expect(fetcher.mock.calls[0][1].headers).toMatchObject({
    Authorization: "Bearer " + session.token,
    "X-Campus-Confirm": "reset",
    "Content-Type": "application/json",
  });
  expect(JSON.parse(fetcher.mock.calls[0][1].body)).toEqual(reset);
  await get("/auth/session");
  expect(fetcher.mock.calls[1][1].headers.Authorization).toBe(
    "Bearer " + session.token,
  );
  await post("/simulator/actions", { action: "step" });
  expect(fetcher.mock.calls[2][1].headers).not.toHaveProperty(
    "X-Campus-Confirm",
  );
});
it("clears a revoked session on a server 401", async () => {
  useAuth.getState().setSession(
    {
      token: "b".repeat(43),
      expires_at: new Date(Date.now() + 60_000).toISOString(),
      role: "admin",
    },
    true,
  );
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: { code: "AUTH_REQUIRED", message: "会话失效" },
          request_id: "r401",
        }),
        { status: 401 },
      ),
    ),
  );
  await expect(
    post("/simulator/actions", { action: "step" }),
  ).rejects.toMatchObject({ code: "AUTH_REQUIRED" });
  expect(useAuth.getState().session).toBeNull();
});
it("bounds default requests at 75 seconds and reports timeout", async () => {
  vi.useFakeTimers();
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockImplementation(
        (_url, options: RequestInit) =>
          new Promise((_resolve, reject) =>
            options.signal!.addEventListener("abort", () =>
              reject(options.signal!.reason),
            ),
          ),
      ),
  );
  const request = get("/snapshot");
  const assertion = expect(request).rejects.toMatchObject({
    code: "REQUEST_TIMEOUT",
    message: "数据服务等待超过75秒，请手动重试",
  });
  await vi.advanceTimersByTimeAsync(75_000);
  await assertion;
});
it("does not contact the backend while the page is suspended", async () => {
  useActivity.getState().pause("idle");
  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);
  await expect(get("/guide")).rejects.toMatchObject({
    code: "CONNECTION_SUSPENDED",
  });
  expect(fetcher).not.toHaveBeenCalled();
});
