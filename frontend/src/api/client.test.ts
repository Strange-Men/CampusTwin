import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, get, loadSnapshot } from "./client";

afterEach(() => vi.unstubAllGlobals());
describe("API contract", () => {
  it("unwraps the envelope and forwards cancellation", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValue(
        new Response(
          JSON.stringify({ data: [{ id: "bld-library" }], request_id: "r1" }),
        ),
      );
    vi.stubGlobal("fetch", fetcher);
    const controller = new AbortController();
    expect(await get("/buildings", controller.signal)).toEqual([
      { id: "bld-library" },
    ]);
    expect(fetcher.mock.calls[0][1].signal).toBe(controller.signal);
  });
  it("retains the server error code and request ID", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: { code: "BUILDING_NOT_FOUND", message: "建筑不存在" },
            request_id: "r2",
          }),
          { status: 404 },
        ),
      ),
    );
    await expect(get("/buildings/missing")).rejects.toMatchObject({
      code: "BUILDING_NOT_FOUND",
      requestId: "r2",
      message: "建筑不存在",
    } satisfies Partial<ApiError>);
  });
  it("does not replace a failed backend response with local demo data", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    await expect(loadSnapshot()).rejects.toMatchObject({
      code: "NETWORK_UNAVAILABLE",
      message: "无法连接数据服务，请检查 API 是否运行",
    });
  });
});

it("sends an operation ID unchanged so callers can retry the same mutation", async () => {
  const { post } = await import("./client");
  const fetcher = vi
    .fn()
    .mockResolvedValue(
      new Response(
        JSON.stringify({ data: { created: false }, request_id: "retry" }),
      ),
    );
  vi.stubGlobal("fetch", fetcher);
  const payload = { operation_id: "retry-id", action: "step" };
  expect(await post("/simulator/actions", payload)).toEqual({ created: false });
  expect(fetcher.mock.calls[0][1].method).toBe("POST");
  expect(JSON.parse(fetcher.mock.calls[0][1].body)).toEqual(payload);
});

it("reports a proxy response without JSON as unavailable", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(new Response("Bad Gateway", { status: 502 })),
  );
  await expect(loadSnapshot()).rejects.toMatchObject({
    code: "INVALID_RESPONSE",
    message: "数据服务响应不可用，请稍后重试",
  });
});

it("preserves cancellation instead of showing a network failure", async () => {
  const cancelled = new DOMException("Cancelled", "AbortError");
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(cancelled));
  await expect(loadSnapshot()).rejects.toBe(cancelled);
});

it("preserves cancellation while reading the response body", async () => {
  const cancelled = new DOMException("Cancelled", "AbortError");
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({ json: () => Promise.reject(cancelled) }),
  );
  await expect(loadSnapshot()).rejects.toBe(cancelled);
});
