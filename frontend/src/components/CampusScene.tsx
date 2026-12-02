import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Component, useEffect, useRef, useState, type ReactNode } from "react";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { EmergencyLayer } from "./EmergencyLayer";
import type { NavigationGraph, SimulationRun, Building } from "../api/client";
import { statusColors } from "../design";

function Controls({
  selected,
  focusVersion,
}: {
  selected?: Building;
  focusVersion: number;
}) {
  const { camera, gl } = useThree();
  const controls = useRef<OrbitControls | null>(null);
  const targetX = selected?.x;
  const targetZ = selected?.z;
  const targetHeight = selected?.height;
  useEffect(() => {
    const orbit = new OrbitControls(camera, gl.domElement);
    orbit.enableDamping = true;
    orbit.minDistance = 25;
    orbit.maxDistance = 240;
    orbit.maxPolarAngle = Math.PI / 2.1;
    orbit.target.set(0, 0, 8);
    controls.current = orbit;
    return () => {
      orbit.dispose();
      controls.current = null;
    };
  }, [camera, gl]);
  useEffect(() => {
    if (
      targetX === undefined ||
      targetZ === undefined ||
      targetHeight === undefined ||
      !focusVersion ||
      !controls.current
    )
      return;
    controls.current.target.set(targetX, targetHeight / 3, targetZ);
    camera.position.set(targetX + 42, targetHeight + 40, targetZ + 48);
    controls.current.update();
  }, [targetX, targetZ, targetHeight, focusVersion, camera]);
  useFrame(() => controls.current?.update());
  return null;
}

function BuildingMesh({
  building: b,
  selected,
  onSelect,
}: {
  building: Building;
  selected: boolean;
  onSelect: () => void;
}) {
  const color =
    selected && b.status === "normal" ? "#71ccff" : statusColors[b.status];
  return (
    <group position={[b.x, 0, b.z]} name={b.id} userData={{ object_id: b.id }}>
      <mesh
        position={[0, b.height / 2, 0]}
        onClick={(event) => {
          event.stopPropagation();
          onSelect();
        }}
        onPointerOver={() => {
          document.body.style.cursor = "pointer";
        }}
        onPointerOut={() => {
          document.body.style.cursor = "auto";
        }}
      >
        <boxGeometry args={[b.width, b.height, b.depth]} />
        <meshStandardMaterial
          color={selected ? "#326b91" : "#203b50"}
          metalness={0.45}
          roughness={0.35}
          emissive={color}
          emissiveIntensity={selected ? 0.28 : 0.08}
        />
      </mesh>
      <mesh position={[0, b.height + 0.2, 0]}>
        <boxGeometry args={[b.width + 0.5, 0.5, b.depth + 0.5]} />
        <meshStandardMaterial
          color={color}
          emissive={color}
          emissiveIntensity={0.35}
        />
      </mesh>
      {Array.from({ length: b.floors - 1 }, (_, i) => (
        <mesh key={i} position={[0, ((i + 1) * b.height) / b.floors, 0]}>
          <boxGeometry args={[b.width + 0.12, 0.15, b.depth + 0.12]} />
          <meshBasicMaterial color={color} transparent opacity={0.6} />
        </mesh>
      ))}
      <mesh position={[0, 0.18, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry
          args={[
            Math.max(b.width, b.depth) * 0.65,
            Math.max(b.width, b.depth) * 0.65 + 0.3,
            64,
          ]}
        />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={selected ? 0.8 : 0.15}
        />
      </mesh>
    </group>
  );
}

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
  run,
  navigation,
}: {
  buildings: Building[];
  selectedId: string | null;
  focusVersion: number;
  onSelect: (id: string | null) => void;
  run?: SimulationRun;
  navigation?: NavigationGraph;
}) {
  const [playback, setPlayback] = useState({
    runId: "",
    playing: false,
    replay: 0,
    progress: 0,
  });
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
        dpr={[1, 1.75]}
        onPointerMissed={() => onSelect(null)}
        aria-label="可交互三维校园"
        data-testid="campus-canvas"
      >
        <color attach="background" args={["#0b1723"]} />
        <fog attach="fog" args={["#0b1723", 150, 350]} />
        <ambientLight intensity={1.3} />
        <directionalLight
          position={[30, 70, 40]}
          intensity={2.5}
          color="#d5ecff"
        />
        <gridHelper
          args={[180, 36, "#224b5d", "#142d3b"]}
          position={[0, -0.2, 0]}
        />
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.3, 0]}>
          <planeGeometry args={[180, 180]} />
          <meshStandardMaterial color="#0c202b" />
        </mesh>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.1, 4]}>
          <planeGeometry args={[140, 7]} />
          <meshStandardMaterial color="#243e4a" />
        </mesh>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-7, -0.08, 8]}>
          <planeGeometry args={[6, 110]} />
          <meshStandardMaterial color="#243e4a" />
        </mesh>
        {buildings.map((b) => (
          <BuildingMesh
            key={b.id}
            building={b}
            selected={b.id === selectedId}
            onSelect={() => onSelect(b.id)}
          />
        ))}
        {run && navigation && (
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
        <Controls
          selected={buildings.find((b) => b.id === selectedId)}
          focusVersion={focusVersion}
        />
      </Canvas>
    </SceneBoundary>
  );
}
