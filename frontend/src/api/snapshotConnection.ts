import { apiUrl } from "./base";
import { loadSnapshot, type Envelope, type Snapshot } from "./client";
import { timedController } from "./timeout";

interface ConnectionCallbacks {
  update: (snapshot: Snapshot) => void;
  error: (message: string) => void;
  status: (message: string) => void;
}
export class SnapshotConnection {
  private source: EventSource | null = null;
  private pending: ReturnType<typeof timedController> | null = null;
  private timer: ReturnType<typeof setInterval> | null = null;
  private lastActivity = 0;
  private started = false;
  constructor(private callbacks: ConnectionCallbacks) {}

  start() {
    if (this.started) return;
    this.started = true;
    this.callbacks.status("连接中 · 免费服务可能需要约1分钟唤醒");
    void this.refresh();
    this.connect();
    this.timer = setInterval(() => this.tick(), 5000);
  }
  stop() {
    this.started = false;
    this.source?.close();
    this.source = null;
    this.pending?.controller.abort();
    this.pending?.finish();
    this.pending = null;
    if (this.timer) clearInterval(this.timer);
    this.timer = null;
  }
  retry() {
    this.stop();
    this.start();
  }
  private async refresh() {
    // A cold Render response can take a minute. Never overlap snapshot REST requests.
    if (!this.started || this.pending) return;
    const pending = timedController();
    this.pending = pending;
    try {
      const data = await loadSnapshot(pending.controller.signal);
      if (!this.started || pending.controller.signal.aborted) return;
      this.callbacks.update(data);
      this.callbacks.error("");
    } catch (error) {
      if (this.started && !pending.controller.signal.aborted)
        this.callbacks.error(
          error instanceof Error ? error.message : String(error),
        );
      else if (
        this.started &&
        pending.controller.signal.reason?.name === "TimeoutError"
      )
        this.callbacks.error("数据服务等待超过75秒，请手动重试");
    } finally {
      pending.finish();
      if (this.pending === pending) this.pending = null;
    }
  }
  private connect() {
    this.lastActivity = performance.now();
    try {
      const stream = new EventSource(apiUrl("/events"));
      this.source = stream;
      stream.addEventListener("snapshot", (event: MessageEvent<string>) => {
        if (!this.started || this.source !== stream) return;
        try {
          const body = JSON.parse(event.data) as Envelope<Snapshot>;
          if (!body.data?.overview || !Array.isArray(body.data.buildings))
            throw new Error("Invalid snapshot");
          this.pending?.controller.abort();
          this.pending?.finish();
          this.pending = null;
          this.callbacks.update(body.data);
          this.lastActivity = performance.now();
          this.callbacks.error("");
          this.callbacks.status("SSE 已连接");
        } catch {
          this.callbacks.error("状态数据格式错误");
        }
      });
      stream.addEventListener("heartbeat", () => {
        if (!this.started || this.source !== stream) return;
        this.lastActivity = performance.now();
        this.callbacks.status("SSE 已连接");
      });
      stream.addEventListener("unavailable", () => {
        if (!this.started || this.source !== stream) return;
        this.callbacks.status("数据未就绪");
        this.callbacks.error("数据服务暂未就绪，正在重试");
        void this.refresh();
      });
      stream.onerror = () => {
        if (this.started && this.source === stream)
          this.callbacks.status("轮询降级 · 5s");
      };
    } catch (error) {
      this.callbacks.error(
        error instanceof Error ? error.message : String(error),
      );
    }
  }
  private tick() {
    if (!this.started) return;
    const source = this.source;
    const stale = performance.now() - this.lastActivity > 9000;
    if (
      !source ||
      source.readyState === EventSource.CLOSED ||
      (source.readyState === EventSource.OPEN && stale) ||
      (source.readyState === EventSource.CONNECTING &&
        performance.now() - this.lastActivity > 75_000)
    ) {
      source?.close();
      this.callbacks.status("轮询降级 · 5s");
      this.connect();
    }
    if (!source || source.readyState !== EventSource.OPEN || stale)
      void this.refresh();
  }
}
