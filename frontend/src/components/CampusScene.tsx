import { Canvas } from "@react-three/fiber";
import { Component, useState, type ReactNode } from "react";
import type {
  Building,
  DeviceInfo,
  GuidePlan,
  NavigationGraph,
  SimulationRun,
} from "../api/client";
import { useCampusLayout } from "../campus/useCampusLayout";
import { EmergencyLayer } from "./EmergencyLayer";
import { BuildingModel } from "./scene/BuildingModel";
import { CampusBase } from "./scene/CampusBase";
import { CampusLabels } from "./scene/CampusLabels";
import { CampusLandscape } from "./scene/CampusLandscape";
import { CameraRig } from "./scene/CameraRig";
import { EntranceLayer } from "./scene/EntranceLayer";
import { GuideLayer } from "./scene/GuideLayer";
import { ProceduralBatch } from "./scene/ProceduralBatch";
import { ProceduralBuilding } from "./scene/ProceduralBuilding";
import { SceneProbe } from "./scene/SceneProbe";
import { StaticBuilding } from "./scene/StaticBuilding";

class SceneBoundary extends Component<
  { children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? (
      <div className="scene-error">
        三维渲染不可用，请启用浏览器 WebGL。建筑列表仍可查询。
      </div>
    ) : (
      this.props.children
    );
  }
}

export function CampusScene({
  buildings,
  selectedId,
  focusVersion,
  onSelect,
  navigation,
  devices,
  run,
  guide,
}: {
  buildings: Building[];
  selectedId: string | null;
  focusVersion: number;
  onSelect: (id: string | null) => void;
  navigation: NavigationGraph;
  devices: DeviceInfo[];
  run?: SimulationRun;
  guide?: GuidePlan;
}) {
  const [playback, setPlayback] = useState({
    runId: "",
    playing: false,
    replay: 0,
    progress: 0,
  });
  const layout = useCampusLayout();
  const progress = playback.runId === run?.id ? playback.progress : 0;
  const playing = playback.runId === run?.id && playback.playing;
  return (
    <SceneBoundary>
      {run && (
        <div
          className="route-playback"
          data-testid="scene-route"
          data-node-ids={run.result.node_ids.join(",")}
          data-outcome={run.result.outcome}
        >
          <strong>
            {run.result.outcome === "reachable"
              ? "已保存路径"
              : "本次不可达 · 无路径"}
          </strong>
          <span>风险快照 · {run.result.hazards.length} 个区域</span>
          <button
            disabled={run.result.points.length < 2}
            onClick={() =>
              setPlayback((p) => ({
                runId: run.id,
                playing: !playing,
                replay: progress === 1 ? p.replay + 1 : p.replay,
                progress: progress === 1 ? 0 : progress,
              }))
            }
          >
            {playing ? "暂停路线播放" : "播放路线"}
          </button>
          <button
            disabled={run.result.points.length < 2}
            onClick={() =>
              setPlayback((p) => ({
                runId: run.id,
                playing: true,
                replay: p.replay + 1,
                progress: 0,
              }))
            }
          >
            重播路线
          </button>
          <span data-testid="route-play-progress">
            {Math.round(progress * 100)}% · 路线播放进度
          </span>
        </div>
      )}
      <Canvas
        camera={{ position: [130, 145, 165], fov: 42 }}
        dpr={[1, 1.6]}
        shadows
        frameloop="demand"
        onPointerMissed={() => onSelect(null)}
        data-testid="campus-canvas"
      >
        <color attach="background" args={["#0c1927"]} />
        <fog attach="fog" args={["#0c1927", 350, 680]} />
        <ambientLight intensity={1.5} />
        <hemisphereLight args={["#c6dfff", "#3a6263", 1.4]} />
        <directionalLight
          position={[-45, 90, 35]}
          intensity={3.2}
          color="#edf4ed"
          castShadow
          shadow-mapSize={[2048, 2048]}
          shadow-camera-left={-100}
          shadow-camera-right={100}
          shadow-camera-top={100}
          shadow-camera-bottom={-100}
          shadow-camera-far={240}
          shadow-bias={-0.0008}
        />
        <CampusLandscape buildings={buildings} layout={layout} />
        {layout && <CampusBase layout={layout} />}
        {layout &&
          layout.features
            .filter((feature) => feature.kind === "gate")
            .map((feature) => (
              <StaticBuilding key={feature.id} feature={feature} />
            ))}
        {layout && (
          <ProceduralBatch
            features={layout.features.filter(
              (feature) =>
                feature.kind === "building" && feature.tier === "background",
            )}
          />
        )}
        {layout &&
          layout.features
            .filter(
              (feature) =>
                feature.kind === "building" && feature.tier !== "background",
            )
            .map((feature) => {
              const building = feature.business_id
                ? buildings.find((item) => item.id === feature.business_id)
                : undefined;
              return building ? (
                <BuildingModel
                  key={feature.id}
                  feature={feature}
                  building={building}
                  selected={building.id === selectedId}
                  devices={devices.filter((d) => d.building_id === building.id)}
                  onSelect={() => onSelect(building.id)}
                />
              ) : (
                <ProceduralBuilding key={feature.id} feature={feature} />
              );
            })}
        {layout && <EntranceLayer layout={layout} graph={navigation} />}
        <SceneProbe layout={layout} graph={navigation} />
        {layout && (
          <CampusLabels
            layout={layout}
            buildings={buildings}
            selectedId={selectedId}
            onSelect={onSelect}
          />
        )}
        {guide && <GuideLayer plan={guide} selectedId={selectedId} />}
        {run && (
          <EmergencyLayer
            run={run}
            graph={navigation}
            playing={playing}
            replay={playback.replay}
            onProgress={(p) =>
              setPlayback((old) => ({
                ...old,
                runId: run.id,
                progress: p,
                playing:
                  p === 1 ? false : old.runId === run.id ? old.playing : false,
              }))
            }
          />
        )}
        <CameraRig
          buildings={buildings}
          graph={navigation}
          layout={layout}
          presets={layout?.camera_presets ?? []}
          selected={buildings.find((b) => b.id === selectedId)}
          focusVersion={focusVersion}
        />
      </Canvas>
    </SceneBoundary>
  );
}
