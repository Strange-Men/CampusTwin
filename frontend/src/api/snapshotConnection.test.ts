import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { loadSnapshot, type Snapshot } from "./client";
import { SnapshotConnection } from "./snapshotConnection";
vi.mock("./client", () => ({ loadSnapshot: vi.fn() }));
class MockEventSource extends EventTarget {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSED = 2;
  static instances: MockEventSource[] = [];
  readyState = MockEventSource.OPEN;
  onerror: (() => void) | null = null;
  constructor(public url: string) {
    super();
    MockEventSource.instances.push(this);
  }
  close() {
    this.readyState = MockEventSource.CLOSED;
  }
  emit(type: string, data = "{}") {
    this.dispatchEvent(new MessageEvent(type, { data }));
  }
}
const snapshot = {
  buildings: [],
  overview: { simulated_at: "2026-12-02T00:00:00Z" },
} as unknown as Snapshot;
let connection: SnapshotConnection;
let callbacks: {
  update: ReturnType<typeof vi.fn>;
  error: ReturnType<typeof vi.fn>;
  status: ReturnType<typeof vi.fn>;
};
beforeEach(() => {
  vi.useFakeTimers({
    toFake: [
      "setTimeout",
      "clearTimeout",
      "setInterval",
      "clearInterval",
      "performance",
    ],
  });
  vi.stubGlobal("EventSource", MockEventSource);
  MockEventSource.instances = [];
  vi.mocked(loadSnapshot).mockReset().mockResolvedValue(snapshot);
  callbacks = { update: vi.fn(), error: vi.fn(), status: vi.fn() };
  connection = new SnapshotConnection(callbacks);
});
afterEach(() => {
  connection.stop();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});
describe("snapshot connection recovery", () => {
  it("retains 9 second silent OPEN recovery and 5 second REST fallback", async () => {
    connection.start();
    await vi.advanceTimersByTimeAsync(10_000);
    expect(MockEventSource.instances).toHaveLength(2);
    expect(MockEventSource.instances[0].readyState).toBe(
      MockEventSource.CLOSED,
    );
    expect(loadSnapshot).toHaveBeenCalledTimes(2);
    expect(callbacks.status).toHaveBeenCalledWith("轮询降级 · 5s");
  });
  it("rebuilds CLOSED streams instead of relying on browser retry", async () => {
    connection.start();
    MockEventSource.instances[0].readyState = MockEventSource.CLOSED;
    await vi.advanceTimersByTimeAsync(5000);
    expect(MockEventSource.instances).toHaveLength(2);
    expect(loadSnapshot).toHaveBeenCalledTimes(2);
  });
  it("uses heartbeat for liveness without fabricating or replacing business snapshots", async () => {
    connection.start();
    await vi.advanceTimersByTimeAsync(0);
    for (let i = 0; i < 4; i++) {
      await vi.advanceTimersByTimeAsync(5000);
      MockEventSource.instances[0].emit("heartbeat");
    }
    expect(MockEventSource.instances).toHaveLength(1);
    expect(loadSnapshot).toHaveBeenCalledTimes(1);
    expect(callbacks.update).toHaveBeenCalledExactlyOnceWith(snapshot);
  });
  it("cancels a slow REST response when a newer SSE snapshot arrives", async () => {
    let resolveSlow: (value: Snapshot) => void = () => {};
    vi.mocked(loadSnapshot).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveSlow = resolve;
        }),
    );
    connection.start();
    const newer = { ...snapshot, buildings: [{ id: "newer" }] } as Snapshot;
    MockEventSource.instances[0].emit(
      "snapshot",
      JSON.stringify({ data: newer, request_id: "sse" }),
    );
    resolveSlow(snapshot);
    await vi.advanceTimersByTimeAsync(0);
    expect(callbacks.update).toHaveBeenCalledExactlyOnceWith(newer);
    expect(loadSnapshot).toHaveBeenCalledTimes(1);
  });
  it("keeps a single REST request in flight during slow cold start", async () => {
    vi.mocked(loadSnapshot).mockImplementation(
      (signal) =>
        new Promise((_resolve, reject) =>
          signal!.addEventListener("abort", () => reject(signal!.reason)),
        ),
    );
    connection.start();
    MockEventSource.instances[0].readyState = MockEventSource.CONNECTING;
    await vi.advanceTimersByTimeAsync(30_000);
    expect(loadSnapshot).toHaveBeenCalledTimes(1);
    connection.stop();
    await vi.advanceTimersByTimeAsync(30_000);
    expect(loadSnapshot).toHaveBeenCalledTimes(1);
    expect(MockEventSource.instances[0].readyState).toBe(
      MockEventSource.CLOSED,
    );
  });
  it("shows the 75 second cold start timeout and permits an explicit retry", async () => {
    vi.mocked(loadSnapshot).mockImplementation(
      (signal) =>
        new Promise((_resolve, reject) =>
          signal!.addEventListener("abort", () => reject(signal!.reason)),
        ),
    );
    connection.start();
    MockEventSource.instances[0].readyState = MockEventSource.CONNECTING;
    await vi.advanceTimersByTimeAsync(75_000);
    expect(callbacks.error).toHaveBeenCalledWith(
      "数据服务等待超过75秒，请手动重试",
    );
    connection.retry();
    expect(MockEventSource.instances).toHaveLength(2);
    expect(loadSnapshot).toHaveBeenCalledTimes(3);
  });
});
