import {
  Color,
  ExtrudeGeometry,
  Shape,
  type BufferGeometry,
  type InstancedMesh,
  type Matrix4,
  type Quaternion,
  type Vector3,
} from "three";
import type { LayoutFeature } from "../../campus/layout";

export interface Placement {
  position: [number, number, number];
  rotation: number;
  scale: [number, number, number];
}

export interface EdgeFrame {
  x0: number;
  z0: number;
  x1: number;
  z1: number;
  length: number;
  nx: number;
  nz: number;
  angle: number;
  midX: number;
  midZ: number;
}

export function shapeOf(polygon: [number, number][]) {
  const shape = new Shape();
  polygon.forEach(([x, z], index) => {
    if (index === 0) shape.moveTo(x, -z);
    else shape.lineTo(x, -z);
  });
  shape.closePath();
  return shape;
}

export function extrudePolygon(
  polygon: [number, number][],
  height: number,
): BufferGeometry {
  return new ExtrudeGeometry(shapeOf(polygon), {
    depth: Math.max(height, 0.4),
    bevelEnabled: false,
  }) as BufferGeometry;
}

export function polygonCentroid(polygon: [number, number][]): [number, number] {
  let area = 0;
  let cx = 0;
  let cz = 0;
  for (let i = 0; i < polygon.length; i++) {
    const [x0, z0] = polygon[i];
    const [x1, z1] = polygon[(i + 1) % polygon.length];
    const cross = x0 * z1 - x1 * z0;
    area += cross;
    cx += (x0 + x1) * cross;
    cz += (z0 + z1) * cross;
  }
  area *= 0.5;
  if (!area) {
    const xs = polygon.map((point) => point[0]);
    const zs = polygon.map((point) => point[1]);
    return [
      (Math.min(...xs) + Math.max(...xs)) / 2,
      (Math.min(...zs) + Math.max(...zs)) / 2,
    ];
  }
  return [cx / (6 * area), cz / (6 * area)];
}

export function polygonBbox(polygon: [number, number][]) {
  const xs = polygon.map((point) => point[0]);
  const zs = polygon.map((point) => point[1]);
  return {
    x: (Math.min(...xs) + Math.max(...xs)) / 2,
    z: (Math.min(...zs) + Math.max(...zs)) / 2,
    width: Math.max(...xs) - Math.min(...xs),
    depth: Math.max(...zs) - Math.min(...zs),
  };
}

export function polygonEdges(polygon: [number, number][]): EdgeFrame[] {
  const [cx, cz] = polygonCentroid(polygon);
  return polygon.map((point, index) => {
    const next = polygon[(index + 1) % polygon.length];
    const dx = next[0] - point[0];
    const dz = next[1] - point[1];
    const length = Math.hypot(dx, dz) || 1;
    let nx = dz / length;
    let nz = -dx / length;
    const midX = (point[0] + next[0]) / 2;
    const midZ = (point[1] + next[1]) / 2;
    if ((midX - cx) * nx + (midZ - cz) * nz < 0) {
      nx = -nx;
      nz = -nz;
    }
    return {
      x0: point[0],
      z0: point[1],
      x1: next[0],
      z1: next[1],
      length: Math.hypot(dx, dz),
      nx,
      nz,
      angle: Math.atan2(dz, dx),
      midX,
      midZ,
    };
  });
}

export interface FacadePlacements {
  bands: Placement[];
  windows: Placement[];
}

/**
 * Floor bands and window strips are batched into two instanced meshes per building.
 * Placement follows each footprint edge; no per-window mesh and no photo texture.
 */
export function facadePlacements(
  feature: LayoutFeature,
  options: { density?: number; baseY?: number } = {},
): FacadePlacements {
  const floors = Math.max(1, feature.floors || 1);
  const height = Math.max(feature.height_m, 3);
  const floorHeight = height / floors;
  const baseY = options.baseY ?? 0.3;
  const density =
    options.density ?? (feature.tier === "background" ? 6.2 : 4.2);
  const bands: Placement[] = [];
  const windows: Placement[] = [];
  for (const edge of polygonEdges(feature.polygon)) {
    if (edge.length < 2.5) continue;
    for (let floor = 0; floor < floors; floor++) {
      const y = baseY + (floor + 1) * floorHeight;
      bands.push({
        position: [
          edge.midX + edge.nx * 0.06,
          y - 0.1,
          edge.midZ + edge.nz * 0.06,
        ],
        rotation: -edge.angle,
        scale: [edge.length + 0.25, 0.18, 0.22],
      });
      if (feature.tier === "background") {
        // LOD1.5 reads as a continuous window strip per floor, not many tiny windows.
        windows.push({
          position: [
            edge.midX + edge.nx * 0.1,
            baseY + (floor + 0.5) * floorHeight,
            edge.midZ + edge.nz * 0.1,
          ],
          rotation: -edge.angle,
          scale: [edge.length * 0.82, floorHeight * 0.34, 0.12],
        });
        continue;
      }
      const windowSpacing =
        feature.tier === "landmark" ? density * 1.8 : density;
      const count = Math.max(1, Math.floor(edge.length / windowSpacing));
      for (let index = 0; index < count; index++) {
        const t = (index + 0.5) / count;
        const px = edge.x0 + (edge.x1 - edge.x0) * t;
        const pz = edge.z0 + (edge.z1 - edge.z0) * t;
        windows.push({
          position: [
            px + edge.nx * 0.1,
            baseY + (floor + 0.52) * floorHeight,
            pz + edge.nz * 0.1,
          ],
          rotation: -edge.angle,
          scale: [(edge.length / count) * 0.58, floorHeight * 0.44, 0.12],
        });
      }
    }
  }
  return { bands, windows };
}

export function applyPlacements(
  mesh: InstancedMesh | null,
  placements: Placement[],
  matrix: Matrix4,
  quaternion: Quaternion,
  position: Vector3,
  scale: Vector3,
  up: Vector3,
  colors?: string[],
) {
  if (!mesh) return;
  placements.forEach((placement, index) => {
    quaternion.setFromAxisAngle(up, placement.rotation);
    position.set(...placement.position);
    scale.set(...placement.scale);
    matrix.compose(position, quaternion, scale);
    mesh.setMatrixAt(index, matrix);
    if (colors && mesh.setColorAt) {
      mesh.setColorAt(index, new Color(colors[index % colors.length]));
    }
  });
  mesh.instanceMatrix.needsUpdate = true;
  if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
}
