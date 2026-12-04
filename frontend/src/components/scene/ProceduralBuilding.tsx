import { useEffect, useMemo, useRef } from "react";
import {
  DoubleSide,
  Matrix4,
  Quaternion,
  Vector3,
  type InstancedMesh,
} from "three";
import type { LayoutFeature } from "../../campus/layout";
import {
  applyPlacements,
  extrudePolygon,
  facadePlacements,
  polygonBbox,
} from "./buildingGeometry";

const tierWall: Record<string, string> = {
  landmark: "#b6c4c6",
  background: "#aab9b9",
  business: "#bdcacc",
};

function Roof({ feature }: { feature: LayoutFeature }) {
  const bbox = polygonBbox(feature.polygon);
  const roof = feature.roof ?? "flat";
  const baseColor = feature.facade?.base_color ?? "#9bb0b6";
  if (roof === "dome") {
    const radius = Math.min(bbox.width, bbox.depth) * 0.52;
    return (
      <mesh position={[bbox.x, feature.height_m, bbox.z]} castShadow>
        <sphereGeometry
          args={[radius, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2]}
        />
        <meshStandardMaterial
          color="#8ea9b8"
          roughness={0.48}
          metalness={0.36}
        />
      </mesh>
    );
  }
  if (roof === "gable" || roof === "sawtooth" || roof === "tower") {
    const radius = Math.max(bbox.width, bbox.depth) * 0.56;
    const roofHeight =
      roof === "tower" ? Math.min(feature.height_m * 0.34, 8) : 3.2;
    return (
      <group position={[bbox.x, feature.height_m + roofHeight / 2, bbox.z]}>
        <mesh
          rotation={[0, Math.PI / 4, 0]}
          scale={[1, 1, bbox.depth / bbox.width || 1]}
          castShadow
        >
          <coneGeometry args={[radius, roofHeight, 4]} />
          <meshStandardMaterial
            color={baseColor}
            roughness={0.7}
            metalness={0.16}
          />
        </mesh>
        {roof === "tower" && (
          <mesh position={[0, roofHeight * 0.72, 0]} castShadow>
            <boxGeometry args={[1.4, roofHeight * 0.7, 1.4]} />
            <meshStandardMaterial
              color="#7f9aa4"
              metalness={0.5}
              roughness={0.35}
            />
          </mesh>
        )}
      </group>
    );
  }
  return (
    <>
      <mesh position={[bbox.x, feature.height_m + 0.16, bbox.z]} castShadow>
        <boxGeometry args={[bbox.width + 0.6, 0.32, bbox.depth + 0.6]} />
        <meshStandardMaterial
          color="#78919a"
          roughness={0.6}
          metalness={0.24}
        />
      </mesh>
      {feature.tier === "landmark" && (
        <mesh
          position={[
            bbox.x - bbox.width * 0.18,
            feature.height_m + 0.8,
            bbox.z,
          ]}
          castShadow
        >
          <boxGeometry args={[bbox.width * 0.22, 1.1, bbox.depth * 0.24]} />
          <meshStandardMaterial
            color="#9cb0b4"
            roughness={0.55}
            metalness={0.3}
          />
        </mesh>
      )}
    </>
  );
}

/**
 * LOD1.5 / LOD2 lightweight shell for the 24 static buildings. Geometry follows the
 * footprint polygon; floor bands and windows are two instanced meshes, never per-window
 * meshes and never photo textures. Static buildings are not selectable and carry no
 * business data.
 */
export function ProceduralBuilding({ feature }: { feature: LayoutFeature }) {
  const geometry = useMemo(
    () => extrudePolygon(feature.polygon, feature.height_m),
    [feature],
  );
  useEffect(() => () => geometry.dispose(), [geometry]);
  const placements = useMemo(() => facadePlacements(feature), [feature]);
  const bands = useRef<InstancedMesh>(null);
  const windows = useRef<InstancedMesh>(null);
  useEffect(() => {
    applyPlacements(
      bands.current,
      placements.bands,
      new Matrix4(),
      new Quaternion(),
      new Vector3(),
      new Vector3(),
      new Vector3(0, 1, 0),
    );
    applyPlacements(
      windows.current,
      placements.windows,
      new Matrix4(),
      new Quaternion(),
      new Vector3(),
      new Vector3(),
      new Vector3(0, 1, 0),
    );
  }, [placements]);
  const wall =
    feature.facade?.base_color ?? tierWall[feature.tier] ?? "#aab9b9";
  const windowColor = feature.facade?.window_color ?? "#345e73";
  return (
    <group name={feature.id}>
      <mesh
        geometry={geometry}
        rotation={[-Math.PI / 2, 0, 0]}
        castShadow
        receiveShadow
      >
        <meshStandardMaterial color={wall} roughness={0.7} metalness={0.15} />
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
          color={windowColor}
          metalness={0.45}
          roughness={0.26}
          emissive="#2f6075"
          emissiveIntensity={0.14}
        />
      </instancedMesh>
      <Roof feature={feature} />
      {feature.tier === "landmark" && (
        <mesh
          rotation={[-Math.PI / 2, 0, 0]}
          position={[
            feature.entrance?.x ?? feature.center[0],
            0.42,
            feature.entrance?.z ?? feature.center[1],
          ]}
        >
          <ringGeometry args={[3.2, 3.7, 28]} />
          <meshBasicMaterial
            color="#e4bd72"
            transparent
            opacity={0.9}
            side={DoubleSide}
          />
        </mesh>
      )}
    </group>
  );
}
