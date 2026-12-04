import { useEffect, useMemo, useRef } from "react";
import {
  DoubleSide,
  Matrix4,
  Quaternion,
  Vector3,
  type InstancedMesh,
} from "three";
import type { Building, DeviceInfo } from "../../api/client";
import type { LayoutFeature } from "../../campus/layout";
import { statusColors } from "../../design";
import {
  applyPlacements,
  extrudePolygon,
  facadePlacements,
  polygonBbox,
  polygonCentroid,
} from "./buildingGeometry";

function Box({
  position,
  size,
  color,
  emissive = "#000000",
  rotation = 0,
}: {
  position: [number, number, number];
  size: [number, number, number];
  color: string;
  emissive?: string;
  rotation?: number;
}) {
  return (
    <mesh
      position={position}
      rotation={[0, rotation, 0]}
      castShadow
      receiveShadow
    >
      <boxGeometry args={size} />
      <meshStandardMaterial
        color={color}
        roughness={0.64}
        metalness={0.18}
        emissive={emissive}
        emissiveIntensity={0.2}
      />
    </mesh>
  );
}

/**
 * One of the six business buildings. The shell follows the layout footprint polygon; the
 * API still supplies name, capacity, status, alerts and device points. Selection ring,
 * status light strip and device markers are preserved from M7.
 */
export function BuildingModel({
  feature,
  building: b,
  selected,
  devices,
  onSelect,
}: {
  feature: LayoutFeature;
  building: Building;
  selected: boolean;
  devices: DeviceInfo[];
  onSelect: () => void;
}) {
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
  const accent =
    b.status === "normal"
      ? selected
        ? "#77def4"
        : "#719db7"
      : statusColors[b.status];
  const wall =
    b.id === "bld-dorm"
      ? "#c0b59e"
      : b.id === "bld-lab"
        ? "#9bb4bf"
        : (feature.facade?.base_color ?? "#bdcacc");
  const sports = b.id === "bld-sports";
  const bbox = polygonBbox(feature.polygon);
  const centroid = polygonCentroid(feature.polygon);
  const entrance = feature.entrance ?? {
    x: bbox.x,
    z: bbox.z + bbox.depth / 2,
  };
  const dx = entrance.x - centroid[0];
  const dz = entrance.z - centroid[1];
  const length = Math.hypot(dx, dz) || 1;
  const dirX = dx / length;
  const dirZ = dz / length;
  const tangentX = -dirZ;
  const tangentZ = dirX;
  const wallAngle = Math.atan2(-dirX, -dirZ);
  const wallX = entrance.x - dirX * 0.9;
  const wallZ = entrance.z - dirZ * 0.9;
  return (
    <group
      name={b.id}
      userData={{ object_id: b.id }}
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
      <mesh position={[bbox.x, 0.14, bbox.z]} receiveShadow>
        <boxGeometry args={[bbox.width + 3, 0.28, bbox.depth + 3]} />
        <meshStandardMaterial color="#435c65" roughness={0.9} />
      </mesh>
      <mesh
        geometry={geometry}
        rotation={[-Math.PI / 2, 0, 0]}
        castShadow
        receiveShadow
      >
        <meshStandardMaterial color={wall} roughness={0.62} metalness={0.18} />
      </mesh>
      {!sports && (
        <>
          <instancedMesh
            ref={bands}
            args={[undefined, undefined, placements.bands.length]}
          >
            <boxGeometry args={[1, 1, 1]} />
            <meshStandardMaterial
              color="#dae3df"
              roughness={0.7}
              metalness={0.08}
            />
          </instancedMesh>
          <instancedMesh
            ref={windows}
            args={[undefined, undefined, placements.windows.length]}
          >
            <boxGeometry args={[1, 1, 1]} />
            <meshStandardMaterial
              color={feature.facade?.window_color ?? "#325e75"}
              metalness={0.42}
              roughness={0.28}
              emissive="#386d8d"
              emissiveIntensity={0.18}
            />
          </instancedMesh>
        </>
      )}
      {sports ? (
        <>
          <mesh position={[bbox.x, feature.height_m * 0.77, bbox.z]} castShadow>
            <sphereGeometry
              args={[1, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2]}
            />
            <meshStandardMaterial
              color="#8ea9b8"
              roughness={0.45}
              metalness={0.4}
            />
          </mesh>
          <Box
            position={[entrance.x, feature.height_m * 0.36, entrance.z]}
            size={[5.5, feature.height_m * 0.6, 0.4]}
            color="#3e718b"
            rotation={wallAngle}
          />
        </>
      ) : (
        <>
          <Box
            position={[bbox.x, feature.height_m + 0.6, bbox.z]}
            size={[bbox.width + 1, 0.6, bbox.depth + 1]}
            color="#718c9a"
          />
          <Box
            position={[bbox.x, feature.height_m + 1, bbox.z]}
            size={[bbox.width * 0.72, 0.35, bbox.depth * 0.72]}
            color="#3c5a66"
          />
          {[0, 1, 2].map((index) => (
            <Box
              key={index}
              position={[
                bbox.x + (index - 1) * bbox.width * 0.23,
                feature.height_m + 1.7,
                bbox.z - bbox.depth * 0.1,
              ]}
              size={[bbox.width * 0.15, 1.2, bbox.depth * 0.26]}
              color="#9bb2bc"
            />
          ))}
        </>
      )}
      {b.id === "bld-library" && (
        <>
          <Box
            position={[
              wallX + dirX * 0.2,
              feature.height_m * 0.48,
              wallZ + dirZ * 0.2,
            ]}
            size={[bbox.width * 0.26, feature.height_m * 0.9, 0.45]}
            color="#2e6078"
            rotation={wallAngle}
          />
          <Box
            position={[bbox.x, feature.height_m + 2.2, bbox.z]}
            size={[bbox.width * 0.42, 2.2, bbox.depth * 0.54]}
            color="#77a4b4"
          />
        </>
      )}
      {b.id === "bld-teaching" && (
        <Box
          position={[
            wallX + dirX * 0.2,
            feature.height_m * 0.47,
            wallZ + dirZ * 0.2,
          ]}
          size={[4.2, feature.height_m * 0.92, 0.45]}
          color="#365f73"
          rotation={wallAngle}
        />
      )}
      {b.id === "bld-lab" &&
        [-1, 1].map((side) => (
          <Box
            key={side}
            position={[
              wallX + tangentX * side * 4.4 + dirX * 0.4,
              feature.height_m * 0.5,
              wallZ + tangentZ * side * 4.4 + dirZ * 0.4,
            ]}
            size={[0.5, feature.height_m, 0.5]}
            color="#dce8e5"
            rotation={wallAngle}
          />
        ))}
      {b.id === "bld-dorm" &&
        Array.from({ length: Math.min(feature.floors, 7) }, (_, index) => (
          <Box
            key={index}
            position={[
              wallX + dirX * 0.5,
              ((index + 0.12) * feature.height_m) / feature.floors + 0.4,
              wallZ + dirZ * 0.5,
            ]}
            size={[6.5, 0.3, 1.2]}
            color="#c5d5d5"
            rotation={wallAngle}
          />
        ))}
      <Box
        position={[entrance.x, 3.2, entrance.z]}
        size={[5.2, 0.3, 2.4]}
        color="#9ebec8"
        rotation={wallAngle}
      />
      <Box
        position={[entrance.x + dirX * 0.5, 1.5, entrance.z + dirZ * 0.5]}
        size={[3.4, 3.0, 0.35]}
        color="#173d53"
        rotation={wallAngle}
      />
      {[-1, 1].map((side) => (
        <Box
          key={side}
          position={[
            entrance.x + tangentX * side * 2.35 + dirX * 1.1,
            1.55,
            entrance.z + tangentZ * side * 2.35 + dirZ * 1.1,
          ]}
          size={[0.28, 3.1, 0.28]}
          color="#9ebec8"
          rotation={wallAngle}
        />
      ))}
      <Box
        position={[entrance.x + dirX * 1.2, 0.18, entrance.z + dirZ * 1.2]}
        size={[4.4, 0.36, 1.6]}
        color="#7e99a1"
        rotation={wallAngle}
      />
      <Box
        position={[
          entrance.x + dirX * 0.15,
          feature.height_m + 0.4,
          entrance.z + dirZ * 0.15,
        ]}
        size={[Math.max(6, bbox.width * 0.4), 0.24, 0.24]}
        color={accent}
        emissive={accent}
        rotation={wallAngle}
      />
      {selected && (
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[bbox.x, 0.38, bbox.z]}>
          <ringGeometry
            args={[
              Math.max(bbox.width, bbox.depth) * 0.55,
              Math.max(bbox.width, bbox.depth) * 0.55 + 0.35,
              80,
            ]}
          />
          <meshBasicMaterial
            color={accent}
            transparent
            opacity={0.8}
            side={DoubleSide}
          />
        </mesh>
      )}
      {devices.map((device, index) => {
        const side = index === 0 ? -1 : 1;
        const x = entrance.x + tangentX * side * 3.2 + dirX * 1.8;
        const z = entrance.z + tangentZ * side * 3.2 + dirZ * 1.8;
        return (
          <group
            key={device.id}
            name={device.id}
            userData={{ object_id: device.id }}
          >
            <Box
              position={[x, 0.8, z]}
              size={[0.6, 1.6, 0.6]}
              color="#73939d"
            />
            <mesh position={[x, 1.8, z]}>
              <sphereGeometry args={[0.55, 10, 10]} />
              <meshBasicMaterial
                color={
                  device.status === "fault"
                    ? "#ff617b"
                    : device.status === "normal"
                      ? "#4fd6b4"
                      : "#74849c"
                }
              />
            </mesh>
          </group>
        );
      })}
    </group>
  );
}
