import { useEffect, useMemo } from "react";
import { DoubleSide, Shape, ShapeGeometry, type BufferGeometry } from "three";
import type { CampusLayout, LayoutFeature } from "../../campus/layout";

function shapeOf(points: [number, number][]) {
  const shape = new Shape();
  points.forEach(([x, z], index) => {
    if (index === 0) shape.moveTo(x, -z);
    else shape.lineTo(x, -z);
  });
  shape.closePath();
  return shape;
}

function FlatPolygon({
  feature,
  color,
  y,
  opacity = 1,
}: {
  feature: LayoutFeature;
  color: string;
  y: number;
  opacity?: number;
}) {
  const geometry = useMemo(
    () => new ShapeGeometry(shapeOf(feature.polygon)) as BufferGeometry,
    [feature],
  );
  useEffect(() => () => geometry.dispose(), [geometry]);
  return (
    <mesh
      geometry={geometry}
      rotation={[-Math.PI / 2, 0, 0]}
      position={[0, y, 0]}
      receiveShadow
    >
      <meshStandardMaterial
        color={color}
        roughness={0.92}
        metalness={0.05}
        side={DoubleSide}
        transparent={opacity < 1}
        opacity={opacity}
      />
    </mesh>
  );
}

function Road({ points }: { points: [number, number][] }) {
  return (
    <>
      {points.slice(1).map(([bx, bz], index) => {
        const [ax, az] = points[index];
        const dx = bx - ax;
        const dz = bz - az;
        const length = Math.hypot(dx, dz);
        if (length < 0.5) return null;
        return (
          <group
            key={`${ax}-${az}-${bx}-${bz}`}
            position={[(ax + bx) / 2, 0, (az + bz) / 2]}
            rotation={[0, -Math.atan2(dz, dx), 0]}
          >
            <mesh position={[0, 0.03, 0]} receiveShadow>
              <boxGeometry args={[length, 0.1, 7.4]} />
              <meshStandardMaterial color="#4a626b" roughness={0.95} />
            </mesh>
            <mesh position={[0, 0.09, 0]}>
              <boxGeometry args={[length, 0.02, 0.16]} />
              <meshBasicMaterial color="#9fb8bb" transparent opacity={0.35} />
            </mesh>
          </group>
        );
      })}
    </>
  );
}

/**
 * Ground, roads, water, green areas and sports fields of the schematic campus replica.
 * Geometry comes from frontend/public/campus/campus-layout.json; no external 3D assets.
 */
export function CampusBase({ layout }: { layout: CampusLayout }) {
  const boundary = useMemo(
    () => new ShapeGeometry(shapeOf(layout.boundary)) as BufferGeometry,
    [layout],
  );
  useEffect(() => () => boundary.dispose(), [boundary]);
  const water = layout.features.filter((feature) => feature.kind === "water");
  const sports = layout.features.filter((feature) => feature.kind === "sports");
  return (
    <group name="campus-base">
      <mesh position={[0, -4, 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[1600, 1600]} />
        <meshStandardMaterial color="#0d1d27" roughness={1} />
      </mesh>
      <mesh
        geometry={boundary}
        rotation={[-Math.PI / 2, 0, 0]}
        position={[0, -0.35, 0]}
        receiveShadow
      >
        <meshStandardMaterial color="#24414a" roughness={0.95} />
      </mesh>
      {layout.roads.map((road) => (
        <Road key={road.id} points={road.points} />
      ))}
      {sports.map((feature) => (
        <FlatPolygon
          key={feature.id}
          feature={feature}
          color={feature.id === "track" ? "#2c6a4a" : "#2f6b4f"}
          y={0.05}
        />
      ))}
      {sports
        .filter((feature) => feature.id === "track")
        .map((feature) => (
          <mesh
            key="track-infield"
            rotation={[-Math.PI / 2, 0, 0]}
            position={[feature.center[0], 0.08, feature.center[1]]}
          >
            <circleGeometry args={[46, 40]} />
            <meshStandardMaterial color="#357a54" roughness={0.95} />
          </mesh>
        ))}
      {water.map((feature) => (
        <FlatPolygon
          key={feature.id}
          feature={feature}
          color="#2a6f8d"
          y={0.03}
          opacity={0.96}
        />
      ))}
      {water.map((feature) => (
        <mesh
          key={`surface-${feature.id}`}
          rotation={[-Math.PI / 2, 0, 0]}
          position={[feature.center[0], 0.09, feature.center[1]]}
        >
          <planeGeometry
            args={[
              Math.max(
                4,
                Math.max(...feature.polygon.map((point) => point[0])) -
                  Math.min(...feature.polygon.map((point) => point[0])),
              ),
              Math.max(
                4,
                Math.max(...feature.polygon.map((point) => point[1])) -
                  Math.min(...feature.polygon.map((point) => point[1])),
              ),
            ]}
          />
          <meshStandardMaterial
            color="#3f93ad"
            metalness={0.55}
            roughness={0.15}
            transparent
            opacity={0.5}
          />
        </mesh>
      ))}
    </group>
  );
}
