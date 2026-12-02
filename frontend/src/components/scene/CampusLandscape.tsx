import { useEffect, useMemo, useRef } from "react";
import { Color, Matrix4, Quaternion, Vector3, type InstancedMesh } from "three";
import type { Building, NavigationGraph } from "../../api/client";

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
export function CampusLandscape({
  buildings,
  graph,
}: {
  buildings: Building[];
  graph: NavigationGraph;
}) {
  const nodes = new Map(graph.nodes.map((n) => [n.id, n]));
  const roadPairs = new Set<string>();
  const roads = graph.edges
    .filter((e) => {
      const key = [e.from_node_id, e.to_node_id].sort().join("|");
      if (!e.accessible || roadPairs.has(key)) return false;
      roadPairs.add(key);
      return true;
    })
    .map((e) => ({
      a: nodes.get(e.from_node_id)!,
      b: nodes.get(e.to_node_id)!,
    }));
  const trees = useMemo(() => {
    const result: [number, number][] = [];
    for (let x = -71; x <= 74; x += 9)
      for (let z = -50; z <= 66; z += 9) {
        if (Math.hypot(x + 45, z + 20) < 8) continue;
        if (
          buildings.some(
            (b) =>
              Math.abs(x - b.x) < b.width / 2 + 4 &&
              Math.abs(z - b.z) < b.depth / 2 + 4,
          )
        )
          continue;
        const lookup = new Map(graph.nodes.map((n) => [n.id, n]));
        if (
          graph.edges.some((e) => {
            if (!e.accessible) return false;
            const a = lookup.get(e.from_node_id)!,
              b = lookup.get(e.to_node_id)!;
            return distanceToSegment(x, z, a.x, a.z, b.x, b.z) < 5.2;
          })
        )
          continue;
        result.push([x, z]);
      }
    return result;
  }, [buildings, graph]);
  return (
    <group name="campus-landscape">
      <mesh position={[0, -1.8, 8]} receiveShadow>
        <boxGeometry args={[166, 3, 150]} />
        <meshStandardMaterial color="#243e4b" roughness={0.8} />
      </mesh>
      <mesh position={[0, -0.22, 8]} receiveShadow>
        <boxGeometry args={[164, 0.15, 148]} />
        <meshStandardMaterial color="#19353b" roughness={1} />
      </mesh>
      {roads.map(({ a, b }) => {
        const dx = b.x - a.x,
          dz = b.z - a.z,
          length = Math.hypot(dx, dz),
          major = a.id.startsWith("nav-grid-") && b.id.startsWith("nav-grid-"),
          rotation: [number, number, number] = [0, -Math.atan2(dz, dx), 0],
          position: [number, number, number] = [
            (a.x + b.x) / 2,
            0,
            (a.z + b.z) / 2,
          ];
        return (
          <group key={a.id + b.id} position={position} rotation={rotation}>
            <mesh position={[0, 0.02, 0]} receiveShadow>
              <boxGeometry args={[length + 0.3, 0.12, major ? 5.8 : 1.65]} />
              <meshStandardMaterial color={major ? "#607a80" : "#36565e"} />
            </mesh>
            <mesh position={[0, 0.11, 0]} receiveShadow>
              <boxGeometry args={[length, 0.1, major ? 4.4 : 1.25]} />
              <meshStandardMaterial color="#304a55" />
            </mesh>
            {major && (
              <mesh position={[0, 0.18, 0]}>
                <boxGeometry args={[length, 0.025, 0.1]} />
                <meshBasicMaterial color="#a3bbbd" transparent opacity={0.5} />
              </mesh>
            )}
          </group>
        );
      })}
      <Trees points={trees} />
      {[-1, 1].map((side) => (
        <mesh key={side} position={[side * 82, 0.15, 8]}>
          <boxGeometry args={[0.35, 0.6, 148]} />
          <meshStandardMaterial
            color="#3f7380"
            emissive="#174d5f"
            emissiveIntensity={0.3}
          />
        </mesh>
      ))}
      {[-66, 82].map((z) => (
        <mesh key={z} position={[0, 0.15, z]}>
          <boxGeometry args={[164, 0.6, 0.35]} />
          <meshStandardMaterial color="#3f7380" />
        </mesh>
      ))}
      <group position={[-45, 0, -20]}>
        <mesh position={[0, 0.1, 0]} receiveShadow>
          <cylinderGeometry args={[6, 6, 0.25, 48]} />
          <meshStandardMaterial color="#6c8287" />
        </mesh>
        <mesh position={[0, 0.3, 0]}>
          <cylinderGeometry args={[4.4, 4.4, 0.4, 48]} />
          <meshStandardMaterial
            color="#317a91"
            metalness={0.5}
            roughness={0.2}
          />
        </mesh>
        <mesh position={[0, 1.1, 0]}>
          <cylinderGeometry args={[0.3, 0.7, 1.6, 12]} />
          <meshStandardMaterial color="#c6d9d7" />
        </mesh>
      </group>
      <group position={[0, 0, 61]}>
        {[-5, 5].map((x) => (
          <mesh key={x} position={[x, 2.7, 0]} castShadow>
            <boxGeometry args={[0.8, 5.4, 0.9]} />
            <meshStandardMaterial color="#a4bbc5" />
          </mesh>
        ))}
        <mesh position={[0, 5.2, 0]} castShadow>
          <boxGeometry args={[11.5, 0.9, 1.2]} />
          <meshStandardMaterial
            color="#517887"
            emissive="#205369"
            emissiveIntensity={0.2}
          />
        </mesh>
      </group>
      <gridHelper
        args={[200, 40, "#234656", "#142e3b"]}
        position={[0, -3.5, 8]}
      />
    </group>
  );
}
