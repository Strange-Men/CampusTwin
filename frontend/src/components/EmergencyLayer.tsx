import { useEffect, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { Quaternion, Vector3, type Mesh } from "three";
import type { NavigationGraph, SimulationRun } from "../api/client";
import { routePosition } from "../routePlayback";

function RouteMarker({
  run,
  playing,
  replay,
  onProgress,
}: {
  run: SimulationRun;
  playing: boolean;
  replay: number;
  onProgress: (p: number) => void;
}) {
  const { invalidate } = useThree();
  const marker = useRef<Mesh>(null),
    progress = useRef(0),
    reported = useRef(-1),
    lastFrame = useRef(0);
  useEffect(() => {
    lastFrame.current = performance.now();
    if (playing) invalidate();
  }, [playing, replay, invalidate]);
  useEffect(() => {
    progress.current = 0;
    reported.current = -1;
  }, [replay]);
  useFrame(() => {
    const now = performance.now();
    if (playing) {
      progress.current = Math.min(
        1,
        progress.current + Math.max(0, now - lastFrame.current) / 12000,
      );
      invalidate();
    }
    lastFrame.current = now;
    const position = routePosition(run.result.points, progress.current);
    if (marker.current && position) marker.current.position.set(...position);
    if (
      Math.abs(progress.current - reported.current) >= 0.02 ||
      (progress.current === 1 && reported.current !== 1)
    ) {
      reported.current = progress.current;
      onProgress(progress.current);
    }
  });
  if (!run.result.points.length) return null;
  return (
    <mesh ref={marker} position={routePosition(run.result.points, 0)!}>
      <sphereGeometry args={[1.1, 16, 16]} />
      <meshBasicMaterial color="#ffffff" />
    </mesh>
  );
}

export function EmergencyLayer({
  run,
  graph,
  playing,
  replay,
  onProgress,
}: {
  run: SimulationRun;
  graph: NavigationGraph;
  playing: boolean;
  replay: number;
  onProgress: (p: number) => void;
}) {
  const result = run.result;
  return (
    <group name={run.id}>
      {result.hazards.map((h) => (
        <group key={h.event_id} position={[h.x, 0, h.z]}>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.3, 0]}>
            <circleGeometry args={[h.radius, 80]} />
            <meshBasicMaterial
              color="#ff3f62"
              transparent
              opacity={0.15}
              depthWrite={false}
            />
          </mesh>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.4, 0]}>
            <ringGeometry args={[h.radius - 0.25, h.radius + 0.25, 80]} />
            <meshBasicMaterial color="#ff617b" transparent opacity={0.95} />
          </mesh>
          <mesh position={[0, 15, 0]}>
            <cylinderGeometry args={[0.5, 0.5, 30, 12]} />
            <meshBasicMaterial color="#ff617b" transparent opacity={0.6} />
          </mesh>
          <mesh position={[0, 31, 0]}>
            <octahedronGeometry args={[2]} />
            <meshBasicMaterial color="#ff806c" />
          </mesh>
        </group>
      ))}
      {graph.nodes
        .filter((n) => n.is_exit)
        .map((n) => (
          <mesh key={n.id} position={[n.x, 0.7, n.z]}>
            <cylinderGeometry args={[2, 2, 1, 24]} />
            <meshBasicMaterial color="#61e8b4" />
          </mesh>
        ))}
      {result.points.slice(1).map((b, i) => {
        const a = result.points[i],
          dx = b.x - a.x,
          dz = b.z - a.z,
          length = Math.hypot(dx, dz);
        const rotation = new Quaternion().setFromUnitVectors(
          new Vector3(0, 1, 0),
          new Vector3(dx, 0, dz).normalize(),
        );
        return (
          <mesh
            key={a.node_id + "-" + b.node_id}
            position={[(a.x + b.x) / 2, 0.8, (a.z + b.z) / 2]}
            quaternion={rotation}
          >
            <cylinderGeometry args={[0.38, 0.38, length, 8]} />
            <meshBasicMaterial color="#50f2ca" />
          </mesh>
        );
      })}
      <RouteMarker
        key={run.id}
        run={run}
        playing={playing}
        replay={replay}
        onProgress={onProgress}
      />
    </group>
  );
}
