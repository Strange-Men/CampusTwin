import { lazy, Suspense } from "react";
import { Button, Select, Spin } from "antd";
import type { GuidePlan } from "../api/client";
import { useCampus, type CameraPresetView } from "../state/campus";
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
        <small>示意复刻 · 非测绘成果</small>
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
            else
              setView(
                v as
                  | "overview"
                  | "top"
                  | "east"
                  | "entrance"
                  | CameraPresetView,
              );
          }}
          options={[
            { value: "overview", label: "校园全景" },
            { value: "top", label: "俯瞰视角" },
            { value: "east", label: "东侧视角" },
            { value: "south-axis", label: "南门轴线" },
            { value: "library-westlake", label: "图书馆—西湖" },
            { value: "track-east-dorm", label: "田径场—东区宿舍" },
            { value: "entrance", label: "入口视角" },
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
        N ↑<small>展示级示意复刻 · 非测绘成果</small>
      </div>
      <div className="scene-help">
        拖动旋转 · 滚轮缩放 · 右键平移 · 方向键操作
      </div>
    </section>
  );
}
