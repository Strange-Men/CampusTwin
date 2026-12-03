import { useCallback, useEffect, useState } from "react";
import { ApiError, get } from "../api/client";
import { timedController } from "../api/timeout";
import { useActivity } from "../state/activity";

export function useResource<T>(path: string | null, refresh = "") {
  const { suspended, revision } = useActivity();
  const [attempt, setAttempt] = useState(0);
  const reload = useCallback(() => setAttempt((n) => n + 1), []);
  const key = (path || "") + "|" + refresh + "|" + attempt;
  const [result, setResult] = useState<{
    key: string;
    data?: T;
    error?: string;
  }>({ key: "" });
  useEffect(() => {
    if (!path || suspended) return;
    const { controller, finish } = timedController();
    get<T>(path, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setResult({ key, data });
      })
      .catch((e: Error) => {
        if (e.name !== "AbortError")
          setResult({
            key,
            error:
              e instanceof ApiError
                ? e.message + "（" + e.requestId + "）"
                : e.message,
          });
      })
      .finally(finish);
    return () => {
      controller.abort();
      finish();
    };
  }, [path, key, suspended, revision]);
  return {
    reload,
    data: result.key === key ? result.data : undefined,
    error: result.key === key ? result.error : undefined,
    loading:
      !suspended &&
      Boolean(path) &&
      (result.key !== key || (!result.data && !result.error)),
  };
}
