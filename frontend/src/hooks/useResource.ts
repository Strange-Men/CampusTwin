import { useCallback, useEffect, useState } from "react";
import { ApiError, get } from "../api/client";

export function useResource<T>(path: string | null, refresh = "") {
  const [attempt, setAttempt] = useState(0);
  const reload = useCallback(() => setAttempt((n) => n + 1), []);
  const key = (path || "") + "|" + refresh + "|" + attempt;
  const [result, setResult] = useState<{
    key: string;
    data?: T;
    error?: string;
  }>({ key: "" });
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    get<T>(path, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setResult({ key, data });
      })
      .catch((e: Error) => {
        if (!controller.signal.aborted && e.name !== "AbortError")
          setResult({
            key,
            error:
              e instanceof ApiError
                ? e.message + "（" + e.requestId + "）"
                : e.message,
          });
      });
    return () => controller.abort();
  }, [path, key]);
  return {
    reload,
    data: result.key === key ? result.data : undefined,
    error: result.key === key ? result.error : undefined,
    loading:
      Boolean(path) && (result.key !== key || (!result.data && !result.error)),
  };
}
