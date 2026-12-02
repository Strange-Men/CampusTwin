import { expect, it } from "vitest";
import { routePosition } from "./routePlayback";
it("plays by path distance and clears unreachable paths", () => {
  const points = [
    { node_id: "a", x: 0, z: 0 },
    { node_id: "b", x: 3, z: 0 },
    { node_id: "c", x: 3, z: 4 },
  ];
  expect(routePosition(points, 3 / 7)).toEqual([3, 1.6, 0]);
  expect(routePosition(points, 0.5)).toEqual([3, 1.6, 0.5]);
  expect(routePosition(points, 2)).toEqual([3, 1.6, 4]);
  expect(routePosition(points, -1)).toEqual([0, 1.6, 0]);
  expect(routePosition([], 0)).toBeNull();
  expect(routePosition([points[0]], 0.5)).toEqual([0, 1.6, 0]);
});
