import { useEffect, useState } from "react";
import { SnapshotConnection } from "../api/snapshotConnection";
import { useActivity } from "../state/activity";
import { useCampus } from "../state/campus";

export function useSnapshot() {
  const update = useCampus((s) => s.update);
  const { suspended, revision, pause, resume } = useActivity();
  const [error, setError] = useState("");
  const [connection, setConnection] = useState("连接中");
  useEffect(() => {
    let lastInputAt = Date.now();
    const activity = () => {
      lastInputAt = Date.now();
    };
    const visibility = () => {
      if (document.hidden) pause("hidden");
    };
    const inputs = [
      "pointerdown",
      "pointermove",
      "keydown",
      "wheel",
      "touchstart",
    ];
    inputs.forEach((event) =>
      window.addEventListener(event, activity, { passive: true }),
    );
    document.addEventListener("visibilitychange", visibility);
    const idle = setInterval(() => {
      if (Date.now() - lastInputAt >= 120_000) pause("idle");
    }, 1000);
    return () => {
      inputs.forEach((event) => window.removeEventListener(event, activity));
      document.removeEventListener("visibilitychange", visibility);
      clearInterval(idle);
    };
  }, [pause, revision]);
  useEffect(() => {
    if (suspended) return;
    const connection = new SnapshotConnection({
      update,
      error: setError,
      status: setConnection,
    });
    connection.start();
    return () => connection.stop();
  }, [update, suspended, revision]);
  return {
    error,
    connection: suspended ? "连接已暂停" : connection,
    suspended,
    retry: resume,
  };
}
