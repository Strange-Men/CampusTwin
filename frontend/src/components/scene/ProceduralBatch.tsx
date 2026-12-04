import { useEffect, useMemo, useRef } from "react";
import {
  Matrix4,
  Quaternion,
  Vector3,
  type BufferGeometry,
  type InstancedMesh,
} from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { LayoutFeature } from "../../campus/layout";
import {
  applyPlacements,
  extrudePolygon,
  facadePlacements,
  polygonBbox,
  type Placement,
} from "./buildingGeometry";

/**
 * LOD1.5 batch for the sixteen background buildings. Shells are merged into one geometry,
 * floor bands and window strips share two instanced meshes, and flat roofs share a third.
 * This keeps the background layer visible without 60+ draw calls. Static and unselectable.
 */
export function ProceduralBatch({ features }: { features: LayoutFeature[] }) {
  const shell = useMemo<BufferGeometry | null>(() => {
    if (!features.length) return null;
    const pieces = features.map((feature) => {
      const geometry = extrudePolygon(feature.polygon, feature.height_m);
      geometry.rotateX(-Math.PI / 2);
      return geometry;
    });
    const merged = mergeGeometries(pieces, false);
    pieces.forEach((geometry) => geometry.dispose());
    return merged;
  }, [features]);
  useEffect(() => () => shell?.dispose(), [shell]);
  const placements = useMemo(() => {
    const bands: Placement[] = [];
    const windows: Placement[] = [];
    const windowColors: string[] = [];
    for (const feature of features) {
      const next = facadePlacements(feature);
      bands.push(...next.bands);
      windows.push(...next.windows);
      windowColors.push(
        ...next.windows.map(() => feature.facade?.window_color ?? "#345e73"),
      );
    }
    const roofs: Placement[] = features.map((feature) => {
      const bbox = polygonBbox(feature.polygon);
      return {
        position: [bbox.x, feature.height_m + 0.16, bbox.z] as [
          number,
          number,
          number,
        ],
        rotation: 0,
        scale: [bbox.width + 0.6, 0.32, bbox.depth + 0.6] as [
          number,
          number,
          number,
        ],
      };
    });
    return { bands, windows, windowColors, roofs };
  }, [features]);
  const bands = useRef<InstancedMesh>(null);
  const windows = useRef<InstancedMesh>(null);
  const roofs = useRef<InstancedMesh>(null);
  useEffect(() => {
    const matrix = new Matrix4();
    const quaternion = new Quaternion();
    const position = new Vector3();
    const scale = new Vector3();
    const up = new Vector3(0, 1, 0);
    applyPlacements(
      bands.current,
      placements.bands,
      matrix,
      quaternion,
      position,
      scale,
      up,
    );
    applyPlacements(
      windows.current,
      placements.windows,
      matrix,
      quaternion,
      position,
      scale,
      up,
      placements.windowColors,
    );
    applyPlacements(
      roofs.current,
      placements.roofs,
      matrix,
      quaternion,
      position,
      scale,
      up,
    );
  }, [placements]);
  if (!shell) return null;
  return (
    <group name="campus-background-batch">
      <mesh geometry={shell} castShadow receiveShadow>
        <meshStandardMaterial
          color="#aab9b9"
          roughness={0.72}
          metalness={0.14}
        />
      </mesh>
      <instancedMesh
        ref={bands}
        args={[undefined, undefined, placements.bands.length]}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial
          color="#d9e2df"
          roughness={0.72}
          metalness={0.08}
        />
      </instancedMesh>
      <instancedMesh
        ref={windows}
        args={[undefined, undefined, placements.windows.length]}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial
          color="#ffffff"
          metalness={0.45}
          roughness={0.26}
          emissive="#2f6075"
          emissiveIntensity={0.14}
        />
      </instancedMesh>
      <instancedMesh
        ref={roofs}
        args={[undefined, undefined, placements.roofs.length]}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial
          color="#78919a"
          roughness={0.6}
          metalness={0.24}
        />
      </instancedMesh>
    </group>
  );
}
