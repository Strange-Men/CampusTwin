import { useEffect, useMemo } from "react";
import { ExtrudeGeometry, Shape, type BufferGeometry } from "three";
import type { LayoutFeature } from "../../campus/layout";

const categoryColors: Record<string, string> = {
  教学科研: "#a9bcc1",
  生活服务: "#c2b49b",
  文体活动: "#93b0b4",
  行政办公: "#aeb4c4",
  后勤保障: "#9d9a90",
  校门: "#b9c8cf",
};

/**
 * One low-poly static block: a footprint polygon extruded to its schematic height.
 * Static buildings carry no business data and cannot be selected or alarmed.
 */
export function StaticBuilding({ feature }: { feature: LayoutFeature }) {
  const geometry = useMemo(() => {
    const shape = new Shape();
    feature.polygon.forEach(([x, z], index) => {
      if (index === 0) shape.moveTo(x, -z);
      else shape.lineTo(x, -z);
    });
    shape.closePath();
    return new ExtrudeGeometry(shape, {
      depth: Math.max(feature.height_m, 0.4),
      bevelEnabled: false,
    }) as BufferGeometry;
  }, [feature]);
  useEffect(() => () => geometry.dispose(), [geometry]);
  const color = categoryColors[feature.category] ?? "#a5b2b6";
  return (
    <group name={feature.id}>
      <mesh
        geometry={geometry}
        rotation={[-Math.PI / 2, 0, 0]}
        castShadow
        receiveShadow
      >
        <meshStandardMaterial color={color} roughness={0.72} metalness={0.12} />
      </mesh>
      {feature.kind === "gate" && (
        <mesh position={[0, feature.height_m + 0.4, 0]}>
          <boxGeometry
            args={[
              Math.max(feature.polygon[1][0] - feature.polygon[0][0], 2),
              0.5,
              1.2,
            ]}
          />
          <meshStandardMaterial
            color="#7fd6e6"
            emissive="#2f8ea3"
            emissiveIntensity={0.5}
          />
        </mesh>
      )}
    </group>
  );
}
