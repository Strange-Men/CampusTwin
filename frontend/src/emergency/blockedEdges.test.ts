import { describe, expect, it } from "vitest";
import type { NavigationEdge, NavigationNode } from "../api/client";
import {
  adjacentNodeIds,
  entranceNodeIds,
  selectBlockedEdges,
} from "./blockedEdges";

const node = (
  id: string,
  building_id: string | null = null,
  name = id,
): NavigationNode => ({
  id,
  campus_id: "campus-demo",
  building_id,
  name,
  x: 0,
  z: 0,
  is_exit: id === "nav-assembly",
});

const edge = (
  id: string,
  from_node_id: string,
  to_node_id: string,
  accessible = true,
): NavigationEdge => ({
  id,
  from_node_id,
  to_node_id,
  distance: 10,
  accessible,
});

const nodes = [
  node("nav-library", "bld-library", "图书馆入口"),
  node("ent-static", null, "静态入口"),
  node("nav-grid-1-0", null, "中轴北路口"),
  node("nav-grid-1-1", null, "中轴中路口"),
  node("nav-assembly", null, "南门集合点"),
  node("nav-south-plaza", null, "南门广场路口"),
  node("nav-west-assembly", null, "西门集合点"),
  node("nav-grid-0-0", null, "西环北路口"),
];

const edges = [
  edge("edge-nav-library-nav-grid-0-2", "nav-library", "nav-grid-1-0"),
  edge("edge-nav-grid-1-0-nav-grid-1-1", "nav-grid-1-0", "nav-grid-1-1"),
  edge("edge-nav-south-plaza-nav-assembly", "nav-south-plaza", "nav-assembly"),
  edge(
    "edge-nav-west-assembly-nav-grid-0-0",
    "nav-west-assembly",
    "nav-grid-0-0",
  ),
  edge("edge-nav-library-hidden", "nav-library", "nav-grid-1-1", false),
];

describe("M8 blocked-edge selection", () => {
  it("uses the building entrance, start and exit as anchors", () => {
    expect(entranceNodeIds(nodes, "bld-library")).toEqual(["nav-library"]);
    expect(entranceNodeIds(nodes, "static")).toEqual(["ent-static"]);
    expect(
      [
        ...adjacentNodeIds(
          nodes,
          "bld-library",
          "nav-grid-1-0",
          "nav-assembly",
        ),
      ].sort(),
    ).toEqual(["nav-assembly", "nav-grid-1-0", "nav-library"]);
  });

  it("defaults to directly adjacent accessible edges only", () => {
    const result = selectBlockedEdges({
      edges,
      nodes,
      buildingId: "bld-library",
      startNodeId: "nav-grid-1-0",
      exitNodeId: "nav-assembly",
      selectedIds: [],
      showAll: false,
    });
    expect(result.peripheralCount).toBe(3);
    expect(result.allCount).toBe(4);
    expect(result.options.map((option) => option.id)).toEqual([
      "edge-nav-grid-1-0-nav-grid-1-1",
      "edge-nav-library-nav-grid-0-2",
      "edge-nav-south-plaza-nav-assembly",
    ]);
    expect(
      result.options.some((option) => option.id.includes("west-assembly")),
    ).toBe(false);
    expect(result.options.some((option) => option.id.includes("hidden"))).toBe(
      false,
    );
  });

  it("shows every accessible edge when showAll is enabled", () => {
    const result = selectBlockedEdges({
      edges,
      nodes,
      buildingId: "bld-library",
      startNodeId: "nav-grid-1-0",
      exitNodeId: "nav-assembly",
      selectedIds: [],
      showAll: true,
    });
    expect(result.allCount).toBe(4);
    expect(result.options).toHaveLength(4);
    expect(
      result.options.some((option) => option.id.includes("west-assembly")),
    ).toBe(true);
    expect(result.options.some((option) => option.id.includes("hidden"))).toBe(
      false,
    );
  });

  it("keeps selected IDs visible when the filter narrows again", () => {
    const selected = "edge-nav-west-assembly-nav-grid-0-0";
    const narrowed = selectBlockedEdges({
      edges,
      nodes,
      buildingId: "bld-library",
      startNodeId: "nav-grid-1-0",
      exitNodeId: "nav-assembly",
      selectedIds: [selected],
      showAll: false,
    });
    expect(narrowed.peripheralCount).toBe(3);
    expect(narrowed.selectedCount).toBe(1);
    expect(narrowed.options.some((option) => option.id === selected)).toBe(
      true,
    );
    expect(narrowed.options).toHaveLength(4);
  });

  it("keeps a selected legacy inaccessible edge in the option list", () => {
    const selected = "edge-nav-library-hidden";
    const result = selectBlockedEdges({
      edges,
      nodes,
      buildingId: "bld-library",
      startNodeId: "nav-grid-1-0",
      exitNodeId: "nav-assembly",
      selectedIds: [selected],
      showAll: false,
    });
    const option = result.options.find((item) => item.id === selected);
    expect(option?.accessible).toBe(false);
    expect(option?.label).toContain("不可通行");
  });
});
