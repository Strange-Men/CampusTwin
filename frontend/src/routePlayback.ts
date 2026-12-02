import type { RoutePoint } from "./api/client";

export function routePosition(
  points: RoutePoint[],
  progress: number,
): [number, number, number] | null {
  if (!points.length) return null;
  const lengths = points
    .slice(1)
    .map((p, i) => Math.hypot(p.x - points[i].x, p.z - points[i].z));
  const total = lengths.reduce((a, b) => a + b, 0);
  let remaining = Math.max(0, Math.min(1, progress)) * total;
  for (let i = 0; i < lengths.length; i++) {
    if (remaining <= lengths[i] && lengths[i] > 0) {
      const t = remaining / lengths[i];
      return [
        points[i].x + (points[i + 1].x - points[i].x) * t,
        1.6,
        points[i].z + (points[i + 1].z - points[i].z) * t,
      ];
    }
    remaining -= lengths[i];
  }
  const last = points[points.length - 1];
  return [last.x, 1.6, last.z];
}
