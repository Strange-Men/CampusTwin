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
    const source = new EventSource("/api/v1/events");
    source.addEventListener("snapshot", (event: MessageEvent<string>) => {
      try {
        const body = JSON.parse(event.data) as Envelope<Snapshot>;
        update(body.data);
        setError("");
        setConnection("SSE 已连接");
      } catch {
        setError("状态数据格式错误");
      }
    });
    source.addEventListener("unavailable", () => {
      setConnection("数据未就绪");
      void refresh();
    });
    source.onerror = () => setConnection("轮询降级 · 5s");
    const timer = setInterval(() => {
      if (source.readyState !== EventSource.OPEN) void refresh();
    }, 5000);
    return () => {
      controller.abort();
      source.close();
      clearInterval(timer);
    };
  }, [update]);
  return { error, connection };
}
