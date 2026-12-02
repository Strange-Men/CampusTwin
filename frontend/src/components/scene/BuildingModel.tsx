import { useEffect, useMemo, useRef } from "react";
import {
  CanvasTexture,
  Color,
  Matrix4,
  Quaternion,
  Vector3,
  type InstancedMesh,
} from "three";
import type { Building, DeviceInfo } from "../../api/client";
import { statusColors } from "../../design";

function Box({
  position,
  size,
  color,
  emissive = "#000000",
}: {
  position: [number, number, number];
  size: [number, number, number];
  color: string;
  emissive?: string;
}) {
  return (
    <mesh position={position} castShadow receiveShadow>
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
function Windows({ building: b }: { building: Building }) {
  const mesh = useRef<InstancedMesh>(null);
  const placements = useMemo(() => {
    const result: {
      position: [number, number, number];
      rotation: number;
      scale: [number, number, number];
    }[] = [];
    for (let f = 0; f < b.floors; f++) {
      const y = ((f + 0.55) * b.height) / b.floors;
      const count = Math.max(2, Math.floor(b.width / 3));
      for (let i = 0; i < count; i++)
        for (const side of [-1, 1])
          result.push({
            position: [
              ((i + 0.5) * b.width) / count - b.width / 2,
              y,
              side * (b.depth / 2 + 0.08),
            ],
            rotation: 0,
            scale: [
              (b.width / count) * 0.62,
              (b.height / b.floors) * 0.48,
              0.1,
            ],
          });
      const sideCount = Math.max(2, Math.floor(b.depth / 3));
      for (let i = 0; i < sideCount; i++)
        for (const side of [-1, 1])
          result.push({
            position: [
              side * (b.width / 2 + 0.08),
              y,
              ((i + 0.5) * b.depth) / sideCount - b.depth / 2,
            ],
            rotation: Math.PI / 2,
            scale: [
              (b.depth / sideCount) * 0.56,
              (b.height / b.floors) * 0.48,
              0.1,
            ],
          });
    }
    return result;
  }, [b.width, b.depth, b.height, b.floors]);
  useEffect(() => {
    if (!mesh.current) return;
    const matrix = new Matrix4(),
      q = new Quaternion();
    placements.forEach((p, i) => {
      q.setFromAxisAngle(new Vector3(0, 1, 0), p.rotation);
      matrix.compose(new Vector3(...p.position), q, new Vector3(...p.scale));
      mesh.current!.setMatrixAt(i, matrix);
      mesh.current!.setColorAt(
        i,
        new Color(
          i % 7 === 0 ? "#d6c69b" : i % 3 === 0 ? "#6195a4" : "#325e75",
        ),
      );
    });
    mesh.current.instanceMatrix.needsUpdate = true;
    if (mesh.current.instanceColor)
      mesh.current.instanceColor.needsUpdate = true;
  }, [placements]);
  return (
    <instancedMesh ref={mesh} args={[undefined, undefined, placements.length]}>
      <boxGeometry args={[1, 1, 1]} />
      <meshStandardMaterial
        metalness={0.42}
        roughness={0.28}
        emissive="#386d8d"
        emissiveIntensity={0.18}
      />
    </instancedMesh>
  );
}
function BuildingLabel({
  building: b,
  color,
  selected,
  onSelect,
}: {
  building: Building;
  color: string;
  selected: boolean;
  onSelect: () => void;
}) {
  const texture = useMemo(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 512;
    canvas.height = 128;
    const ctx = canvas.getContext("2d")!;
    ctx.fillStyle = "#0b1b2deb";
    ctx.beginPath();
    ctx.roundRect(3, 3, 506, 122, 18);
    ctx.fill();
    ctx.strokeStyle = color;
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.fillStyle = "#e4f5fc";
    ctx.font = '500 60px "Microsoft YaHei", sans-serif';
    ctx.textAlign = "center";
    ctx.fillText(b.name, 256, 84);
    return new CanvasTexture(canvas);
  }, [b.name, color]);
  useEffect(() => () => texture.dispose(), [texture]);
  return (
    <sprite
      position={[0, b.height + 6, 0]}
      scale={selected ? [0.145, 0.03625, 1] : [0.11, 0.0275, 1]}
      onClick={(e) => {
        e.stopPropagation();
        onSelect();
      }}
    >
      <spriteMaterial
        map={texture}
        transparent
        depthTest={false}
        sizeAttenuation={false}
      />
    </sprite>
  );
}
export function BuildingModel({
  building: b,
  selected,
  devices,
  onSelect,
}: {
  building: Building;
  selected: boolean;
  devices: DeviceInfo[];
  onSelect: () => void;
}) {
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
        : "#bdcacc";
  const sports = b.id === "bld-sports";
  return (
    <group
      position={[b.x, 0, b.z]}
      name={b.id}
      userData={{ object_id: b.id }}
      onClick={(e) => {
        e.stopPropagation();
        onSelect();
      }}
      onPointerOver={() => {
        document.body.style.cursor = "pointer";
      }}
      onPointerOut={() => {
        document.body.style.cursor = "auto";
      }}
    >
      <Box
        position={[0, 0.14, 0]}
        size={[b.width + 3, 0.28, b.depth + 3]}
        color="#435c65"
      />
      <Box
        position={[0, (sports ? b.height * 0.76 : b.height) / 2 + 0.3, 0]}
        size={[b.width, sports ? b.height * 0.76 : b.height, b.depth]}
        color={wall}
      />
      {!sports && <Windows building={b} />}
      {Array.from({ length: sports ? 2 : b.floors }, (_, i) => (
        <Box
          key={i}
          position={[
            0,
            (i + 1) * (sports ? (b.height * 0.76) / 2 : b.height / b.floors) +
              0.3,
            0,
          ]}
          size={[b.width + 0.35, 0.28, b.depth + 0.35]}
          color="#dae3df"
        />
      ))}
      {sports ? (
        <>
          <mesh
            position={[0, b.height * 0.77, 0]}
            scale={[b.width * 0.54, b.height * 0.23, b.depth * 0.54]}
            castShadow
          >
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
            position={[0, b.height * 0.35, b.depth / 2 + 0.12]}
            size={[b.width * 0.82, b.height * 0.5, 0.2]}
            color="#3e718b"
          />
          {Array.from({ length: 7 }, (_, i) => (
            <Box
              key={i}
              position={[
                ((i - 3) * b.width) / 8,
                b.height * 0.35,
                b.depth / 2 + 0.3,
              ]}
              size={[0.25, b.height * 0.6, 0.4]}
              color="#c1d4dd"
            />
          ))}
        </>
      ) : (
        <>
          <Box
            position={[0, b.height + 0.6, 0]}
            size={[b.width + 1, 0.6, b.depth + 1]}
            color="#718c9a"
          />
          <Box
            position={[0, b.height + 1, 0]}
            size={[b.width * 0.72, 0.35, b.depth * 0.72]}
            color="#3c5a66"
          />
          {[0, 1, 2].map((i) => (
            <Box
              key={i}
              position={[
                (i - 1) * b.width * 0.23,
                b.height + 1.7,
                -b.depth * 0.1,
              ]}
              size={[b.width * 0.15, 1.2, b.depth * 0.26]}
              color="#9bb2bc"
            />
          ))}
        </>
      )}
      {b.id === "bld-library" && (
        <>
          <Box
            position={[0, b.height * 0.48, b.depth / 2 + 0.25]}
            size={[b.width * 0.25, b.height * 0.88, 0.45]}
            color="#2e6078"
          />
          {[-1, 1].map((side) => (
            <Box
              key={side}
              position={[
                side * b.width * 0.37,
                b.height * 0.5,
                b.depth / 2 + 0.55,
              ]}
              size={[0.6, b.height, 0.7]}
              color="#e3d6ba"
            />
          ))}
          <Box
            position={[0, b.height + 2.2, 0]}
            size={[b.width * 0.42, 2.2, b.depth * 0.54]}
            color="#77a4b4"
          />
        </>
      )}
      {b.id === "bld-teaching" && (
        <Box
          position={[0, b.height * 0.47, b.depth / 2 + 0.3]}
          size={[b.width * 0.16, b.height * 0.92, 0.45]}
          color="#365f73"
        />
      )}
      {b.id === "bld-lab" &&
        [-1, 1].map((side) => (
          <Box
            key={side}
            position={[
              side * b.width * 0.4,
              b.height * 0.5,
              b.depth / 2 + 0.35,
            ]}
            size={[0.5, b.height, 0.5]}
            color="#dce8e5"
          />
        ))}
      {b.id === "bld-dorm" &&
        Array.from({ length: b.floors }, (_, i) => (
          <Box
            key={i}
            position={[
              0,
              ((i + 0.12) * b.height) / b.floors + 0.4,
              b.depth / 2 + 0.55,
            ]}
            size={[b.width + 0.5, 0.3, 1.2]}
            color="#c5d5d5"
          />
        ))}
      {b.id === "bld-canteen" && (
        <Box
          position={[0, b.height * 0.52, b.depth / 2 + 0.5]}
          size={[b.width + 1, 0.5, 2.2]}
          color="#c4b995"
        />
      )}
      <Box
        position={[0, 1.5, b.depth / 2 + 0.3]}
        size={[Math.min(b.width * 0.22, 5), 2.8, 0.4]}
        color="#173d53"
      />
      <Box
        position={[0, 3.1, b.depth / 2 + 0.9]}
        size={[Math.min(b.width * 0.32, 7), 0.3, 2]}
        color="#9ebec8"
      />
      <Box
        position={[0, b.height + 0.95, b.depth / 2 + 0.65]}
        size={[b.width + 1, 0.28, 0.24]}
        color={accent}
        emissive={accent}
      />
      {selected && (
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.38, 0]}>
          <ringGeometry
            args={[
              Math.max(b.width, b.depth) * 0.72,
              Math.max(b.width, b.depth) * 0.72 + 0.35,
              80,
            ]}
          />
          <meshBasicMaterial color={accent} transparent opacity={0.8} />
        </mesh>
      )}
      {devices.map((d, i) => (
        <group
          key={d.id}
          name={d.id}
          userData={{ object_id: d.id }}
          position={[(i === 0 ? -1 : 1) * b.width * 0.43, 0, b.depth / 2 + 1.1]}
        >
          <Box position={[0, 0.8, 0]} size={[0.6, 1.6, 0.6]} color="#73939d" />
          <mesh position={[0, 1.8, 0]}>
            <sphereGeometry args={[0.55, 10, 10]} />
            <meshBasicMaterial
              color={
                d.status === "fault"
                  ? "#ff617b"
                  : d.status === "normal"
                    ? "#4fd6b4"
                    : "#74849c"
              }
            />
          </mesh>
        </group>
      ))}
      <BuildingLabel
        building={b}
        color={accent}
        selected={selected}
        onSelect={onSelect}
      />
    </group>
  );
}
