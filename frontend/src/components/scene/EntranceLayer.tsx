import { useEffect, useMemo, useRef } from "react";
import {
  Matrix4,
  Quaternion,
  RingGeometry,
  Vector3,
  type InstancedMesh,
} from "three";
import type { NavigationGraph } from "../../api/client";
import type { CampusLayout } from "../../campus/layout";
import { applyPlacements, type Placement } from "./buildingGeometry";
import { Label } from "./CampusLabels";

const tierColors: Record<string, string> = {
  business: "#77def4",
  landmark: "#e4bd72",
  background: "#6e8f96",
};

/**
 * Thirty entrance markers: a ground ring for every building, plus door canopy, posts,
 * steps and a readable entrance label for the fourteen key buildings. Background buildings
 * keep the lightweight ring only. Coordinates come from /api/v1/navigation, not the layout.
 */
export function EntranceLayer({
  layout,
  graph,
}: {
  layout: CampusLayout;
  graph: NavigationGraph;
}) {
  const entries = useMemo(() => {
    const nodes = new Map(graph.nodes.map((node) => [node.id, node]));
    return layout.features
      .filter((feature) => feature.kind === "building" && feature.entrance)
      .map((feature) => {
        const entrance = feature.entrance!;
        const node = nodes.get(entrance.node_id);
        const x = node?.x ?? entrance.x;
        const z = node?.z ?? entrance.z;
        const dx = x - feature.center[0];
        const dz = z - feature.center[1];
        const length = Math.hypot(dx, dz) || 1;
        const nx = dx / length;
        const nz = dz / length;
        return {
          feature,
          x,
          z,
          nx,
          nz,
          angle: Math.atan2(-nx, -nz),
          key: feature.tier !== "background",
          color: tierColors[feature.tier] ?? tierColors.background,
        };
      });
  }, [layout, graph]);
  const keyEntries = useMemo(
    () => entries.filter((entry) => entry.key),
    [entries],
  );
  const ringGeometry = useMemo(() => {
    const geometry = new RingGeometry(2.8, 3.4, 28);
    geometry.rotateX(-Math.PI / 2);
    return geometry;
  }, []);
  useEffect(() => () => ringGeometry.dispose(), [ringGeometry]);
  const rings = useRef<InstancedMesh>(null);
  const steps = useRef<InstancedMesh>(null);
  const canopies = useRef<InstancedMesh>(null);
  const posts = useRef<InstancedMesh>(null);
  const ringPlacements = useMemo<Placement[]>(
    () =>
      entries.map((entry) => ({
        position: [entry.x, 0.42, entry.z],
        rotation: 0,
        scale: [entry.key ? 1 : 0.68, 1, entry.key ? 1 : 0.68],
      })),
    [entries],
  );
  const stepPlacements = useMemo<Placement[]>(
    () =>
      entries.map((entry) => ({
        position: [entry.x + entry.nx * 1.2, 0.18, entry.z + entry.nz * 1.2],
        rotation: entry.angle,
        scale: [4.4, 0.36, 1.6],
      })),
    [entries],
  );
  const canopyPlacements = useMemo<Placement[]>(
    () =>
      keyEntries.map((entry) => ({
        position: [entry.x + entry.nx * 0.9, 3.2, entry.z + entry.nz * 0.9],
        rotation: entry.angle,
        scale: [5.2, 0.3, 2.4],
      })),
    [keyEntries],
  );
  const postPlacements = useMemo<Placement[]>(
    () =>
      keyEntries.flatMap((entry) => {
        const tx = -entry.nz;
        const tz = entry.nx;
        return [-1, 1].map((side) => ({
          position: [
            entry.x + tx * side * 2.35 + entry.nx * 1.15,
            1.55,
            entry.z + tz * side * 2.35 + entry.nz * 1.15,
          ],
          rotation: entry.angle,
          scale: [0.28, 3.1, 0.28],
        }));
      }),
    [keyEntries],
  );
  useEffect(() => {
    const matrix = new Matrix4();
    const quaternion = new Quaternion();
    const position = new Vector3();
    const scale = new Vector3();
    const up = new Vector3(0, 1, 0);
    applyPlacements(
      rings.current,
      ringPlacements,
      matrix,
      quaternion,
      position,
      scale,
      up,
      entries.map((entry) => entry.color),
    );
    applyPlacements(
      steps.current,
      stepPlacements,
      matrix,
      quaternion,
      position,
      scale,
      up,
    );
    applyPlacements(
      canopies.current,
      canopyPlacements,
      matrix,
      quaternion,
      position,
      scale,
      up,
    );
    applyPlacements(
      posts.current,
      postPlacements,
      matrix,
      quaternion,
      position,
      scale,
      up,
    );
  }, [
    ringPlacements,
    stepPlacements,
    canopyPlacements,
    postPlacements,
    entries,
  ]);
  return (
    <group name="campus-entrances">
      <instancedMesh
        ref={rings}
        args={[ringGeometry, undefined, ringPlacements.length]}
      >
        <meshBasicMaterial transparent opacity={0.8} />
      </instancedMesh>
      <instancedMesh
        ref={steps}
        args={[undefined, undefined, stepPlacements.length]}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial color="#7e99a1" roughness={0.8} metalness={0.1} />
      </instancedMesh>
      <instancedMesh
        ref={canopies}
        args={[undefined, undefined, canopyPlacements.length]}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial
          color="#9ebec8"
          roughness={0.55}
          metalness={0.25}
        />
      </instancedMesh>
      <instancedMesh
        ref={posts}
        args={[undefined, undefined, postPlacements.length]}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial color="#8aa8b1" roughness={0.5} metalness={0.3} />
      </instancedMesh>
      {keyEntries.map((entry) => (
        <Label
          key={entry.feature.id}
          name={`${entry.feature.name}入口`}
          position={[entry.x, 5.2, entry.z]}
          color={entry.color}
          scale={0.44}
        />
      ))}
    </group>
  );
}
