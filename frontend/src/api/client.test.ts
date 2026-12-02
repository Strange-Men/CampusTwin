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
    await expect(loadSnapshot()).rejects.toThrow("offline");
  });
});
