import { useEffect, useMemo, useRef } from "react";
import { Color, Matrix4, Quaternion, Vector3, type InstancedMesh } from "three";
import type { Building } from "../../api/client";
import type { CampusLayout } from "../../campus/layout";

function distanceToSegment(
  x: number,
  z: number,
  ax: number,
  az: number,
  bx: number,
  bz: number,
) {
  const dx = bx - ax,
    dz = bz - az,
    t = Math.max(
      0,
      Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)),
    );
  return Math.hypot(x - ax - t * dx, z - az - t * dz);
}

function insidePolygon(x: number, z: number, polygon: [number, number][]) {
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const [xi, zi] = polygon[i];
    const [xj, zj] = polygon[j];
    if (
      zi > z !== zj > z &&
      x < ((xj - xi) * (z - zi)) / (zj - zi || 1e-9) + xi
    )
      inside = !inside;
  }
  return inside;
}

function Trees({ points }: { points: [number, number][] }) {
  const trunks = useRef<InstancedMesh>(null),
    crowns = useRef<InstancedMesh>(null);
  useEffect(() => {
    if (!trunks.current || !crowns.current) return;
    const matrix = new Matrix4(),
      q = new Quaternion();
    points.forEach(([x, z], i) => {
      const scale = 0.8 + (i % 5) * 0.08;
      matrix.compose(
        new Vector3(x, 1.1 * scale, z),
        q,
        new Vector3(scale, scale, scale),
      );
      trunks.current!.setMatrixAt(i, matrix);
      matrix.compose(
        new Vector3(x, 3.7 * scale, z),
        q,
        new Vector3(scale, scale, scale),
      );
      crowns.current!.setMatrixAt(i, matrix);
      crowns.current!.setColorAt(
        i,
        new Color(
          i % 3 === 0 ? "#3c8275" : i % 3 === 1 ? "#396c65" : "#2c5d57",
        ),
      );
    });
    trunks.current.instanceMatrix.needsUpdate = true;
    crowns.current.instanceMatrix.needsUpdate = true;
    if (crowns.current.instanceColor)
      crowns.current.instanceColor.needsUpdate = true;
  }, [points]);
  return (
    <>
      <instancedMesh
        ref={trunks}
        args={[undefined, undefined, points.length]}
        castShadow
      >
        <cylinderGeometry args={[0.3, 0.45, 2.2, 6]} />
        <meshStandardMaterial color="#6d746b" />
      </instancedMesh>
      <instancedMesh
        ref={crowns}
        args={[undefined, undefined, points.length]}
        castShadow
      >
        <icosahedronGeometry args={[2.7, 1]} />
        <meshStandardMaterial roughness={0.9} />
      </instancedMesh>
    </>
  );
}

/**
 * Vegetation and boundary decoration of the schematic campus. Ground, roads, water and
 * sports fields live in CampusBase; here we only scatter low-poly trees that avoid the
 * traced footprints and road centre lines.
 */
export function CampusLandscape({
  buildings,
  layout,
}: {
  buildings: Building[];
  layout: CampusLayout | null;
}) {
  const trees = useMemo(() => {
    const result: [number, number][] = [];
    const blocked = layout
      ? layout.features.filter((feature) => feature.kind !== "gate")
      : [];
    for (let x = -260; x <= 260; x += 14)
      for (let z = -330; z <= 350; z += 14) {
        if (!layout || !insidePolygon(x, z, layout.boundary)) continue;
        if (
          blocked.some(
            (feature) =>
              insidePolygon(x, z, feature.polygon) ||
              feature.polygon.some(
                ([px, pz]) => Math.hypot(px - x, pz - z) < 7,
              ),
          )
        )
          continue;
        if (
          buildings.some(
            (b) =>
              Math.abs(x - b.x) < b.width / 2 + 5 &&
              Math.abs(z - b.z) < b.depth / 2 + 5,
          )
        )
          continue;
        if (
          layout?.roads.some((road) =>
            road.points
              .slice(1)
              .some(
                ([bx, bz], index) =>
                  distanceToSegment(
                    x,
                    z,
                    road.points[index][0],
                    road.points[index][1],
                    bx,
                    bz,
                  ) < 5.4,
              ),
          )
        )
          continue;
        if (
          layout?.features.some(
            (feature) =>
              feature.entrance &&
              Math.hypot(feature.entrance.x - x, feature.entrance.z - z) < 9,
          )
        )
          continue;
        result.push([x, z]);
      }
    return result;
  }, [buildings, layout]);
  if (!layout) return null;
  return (
    <group name="campus-landscape">
      <Trees points={trees} />
      {layout.roads
        .filter(
          (road) => road.id === "road-guandu" || road.id === "road-dayuan",
        )
        .map((road) =>
          road.points.slice(1).map(([bx, bz], index) => {
            const [ax, az] = road.points[index];
            const length = Math.hypot(bx - ax, bz - az);
            return (
              <mesh
                key={`${road.id}-${index}`}
                position={[(ax + bx) / 2, 0.15, (az + bz) / 2]}
                rotation={[0, -Math.atan2(bz - az, bx - ax), 0]}
              >
                <boxGeometry args={[length, 0.5, 0.35]} />
                <meshStandardMaterial
                  color="#3f7380"
                  emissive="#174d5f"
                  emissiveIntensity={0.2}
                />
              </mesh>
            );
          }),
        )}
    </group>
  );
}
