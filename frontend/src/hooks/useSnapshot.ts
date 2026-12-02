import { useEffect, useState } from "react";
import { loadSnapshot, type Envelope, type Snapshot } from "../api/client";
import { useCampus } from "../state/campus";

export function useSnapshot() {
  const update = useCampus((s) => s.update);
  const [error, setError] = useState("");
  const [connection, setConnection] = useState("连接中");
  useEffect(() => {
    const controller = new AbortController();
    const refresh = () =>
      loadSnapshot(controller.signal)
        .then((data) => {
          update(data);
          setError("");
        })
        .catch((e: Error) => {
          if (e.name !== "AbortError") setError(e.message);
        });
    void refresh();
    let lastSnapshotAt = performance.now();
    const connect = () => {
      const stream = new EventSource("/api/v1/events");
      stream.addEventListener("snapshot", (event: MessageEvent<string>) => {
        try {
          const body = JSON.parse(event.data) as Envelope<Snapshot>;
          update(body.data);
          lastSnapshotAt = performance.now();
          setError("");
          setConnection("SSE 已连接");
        } catch {
          setError("状态数据格式错误");
        }
      });
      stream.addEventListener("unavailable", () => {
        setConnection("数据未就绪");
        void refresh();
      });
      stream.onerror = () => setConnection("轮询降级 · 5s");
      return stream;
    };
    let source = connect();
    const timer = setInterval(() => {
      // Some proxies keep a broken stream OPEN. Three missed 3s snapshots
      // require a new stream rather than trusting readyState indefinitely.
      const stale = performance.now() - lastSnapshotAt > 9000;
      if (
        source.readyState === EventSource.CLOSED ||
        (source.readyState === EventSource.OPEN && stale)
      ) {
        source.close();
        setConnection("轮询降级 · 5s");
        source = connect();
      }
      if (source.readyState !== EventSource.OPEN || stale) void refresh();
    }, 5000);
    return () => {
      controller.abort();
      source.close();
      clearInterval(timer);
    };
  }, [update]);
  return { error, connection };
}
