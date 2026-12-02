import { lazy, Suspense } from "react";
import { Button, Select, Spin } from "antd";
import type { GuidePlan } from "../api/client";
import { useCampus } from "../state/campus";
import { statusColors, statusLabels } from "../design";
const Scene = lazy(() =>
  import("./CampusScene").then((m) => ({ default: m.CampusScene })),
);

export function ScenePanel({
  emergency,
  guide,
}: {
  emergency: boolean;
  guide?: GuidePlan;
}) {
  const {
    snapshot,
    selectedId,
    focusVersion,
    view,
    runId,
    select,
    focus,
    setView,
    tour,
  } = useCampus();
  if (!snapshot) return null;
  const run = emergency
    ? snapshot.simulation_runs.find((r) => r.id === runId) ||
      snapshot.simulation_runs[0]
    : undefined;
  return (
    <section className="scene-panel" aria-label="校园三维场景">
      <div className="scene-topline">
        <span>
          <i className="live-dot" />
          CAMPUS DIGITAL TWIN
        </span>
        <small>可交互示意校园</small>
      </div>
      <Suspense
        fallback={
          <div className="loading">
            <Spin />
            <p>正在加载三维校园…</p>
          </div>
        }
      >
        <Scene
          buildings={snapshot.buildings}
          navigation={snapshot.navigation}
          devices={snapshot.devices}
          selectedId={selectedId}
          focusVersion={focusVersion}
          onSelect={select}
          run={run}
          guide={guide}
        />
      </Suspense>
      <div className="scene-toolbar">
        <Select
          aria-label="校园预设视角"
          virtual={false}
          value={view === "focus" || view === "tour" ? "focus" : view}
          onChange={(v) => {
            if (v === "focus") focus();
            else if (v === "overview" || v === "top" || v === "east")
              setView(v);
          }}
          options={[
            { value: "overview", label: "校园全景" },
            { value: "top", label: "俯瞰视角" },
            { value: "east", label: "东侧视角" },
            { value: "focus", label: "选中建筑" },
          ]}
        />
        <Button disabled={!selectedId} onClick={focus}>
          ⌖ 定位选中建筑
        </Button>
        <Button onClick={() => setView("overview")}>回到全景</Button>
      </div>
      {tour.status === "running" && (
        <div className="scene-tour-badge">
          <i className="live-dot" />
          漫游第 {tour.index + 1} / {tour.ids.length} 站
        </div>
      )}
      <div className="scene-legend">
        {Object.entries(statusLabels).map(([key, label]) => (
          <span key={key}>
            <i
              style={{
                background: statusColors[key as keyof typeof statusColors],
              }}
            />
            {label}
          </span>
        ))}
      </div>
      <div className="scene-coordinate">
        N ↑<small>示意坐标 · 非测绘模型</small>
      </div>
      <div className="scene-help">
        拖动旋转 · 滚轮缩放 · 右键平移 · 方向键操作
      </div>
    </section>
  );
}
