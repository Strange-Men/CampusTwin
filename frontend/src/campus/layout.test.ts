import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

interface Feature {
  id: string;
  name: string;
  kind: string;
  tier: string;
  lod: number;
  business_id: string;
  polygon: [number, number][];
  entrance?: { node_id: string; x: number; z: number } | null;
}
interface LayoutData {
  meta: {
    version: string;
    layers: {
      business: string[];
      landmark: string[];
      background: string[];
      scene: string[];
    };
  };
  features: Feature[];
  labels: { id: string; name: string; tier: string }[];
  navigation?: unknown;
}
interface NavNode {
  id: string;
  x: number;
  z: number;
  is_exit: boolean;
  building_id: string | null;
}
interface NavData {
  meta: {
    business_entrance_ids: string[];
    d05_default_start_id: string;
    legacy_assembly_edge_ids: string[];
  };
  nodes: NavNode[];
  edges: { id: string; accessible: boolean }[];
  retired_edge_ids: string[];
}

const layout = JSON.parse(
  readFileSync(
    new URL("../../public/campus/campus-layout.json", import.meta.url),
    "utf8",
  ),
) as LayoutData;
const navigation = JSON.parse(
  readFileSync(
    new URL(
      "../../../backend/app/data/campus-navigation.json",
      import.meta.url,
    ),
    "utf8",
  ),
) as NavData;
const buildings = layout.features.filter(
  (feature) => feature.kind === "building",
);
const businessIds = layout.meta.layers.business;

describe("M8 campus layout and navigation contract", () => {
  it("contains 30 buildings in the 6/8/16 tiers and four scene landmarks", () => {
    expect(buildings).toHaveLength(30);
    expect(
      buildings.filter((feature) => feature.tier === "business"),
    ).toHaveLength(6);
    expect(
      buildings.filter((feature) => feature.tier === "landmark"),
    ).toHaveLength(8);
    expect(
      buildings.filter((feature) => feature.tier === "background"),
    ).toHaveLength(16);
    expect(buildings.filter((feature) => feature.lod >= 2)).toHaveLength(14);
    expect(new Set(buildings.map((feature) => feature.id)).size).toBe(30);
    expect(layout.meta.version).toBe("0.9.0");
    expect(Object.prototype.hasOwnProperty.call(layout, "navigation")).toBe(
      false,
    );
  });

  it("keeps twelve non-business labels and no duplicate names", () => {
    expect(layout.labels).toHaveLength(12);
    expect(new Set(layout.labels.map((label) => label.id)).size).toBe(12);
    expect(layout.labels.some((label) => businessIds.includes(label.id))).toBe(
      false,
    );
    expect(layout.meta.layers.landmark).toHaveLength(8);
    expect(layout.meta.layers.scene).toEqual([
      "south-gate",
      "east-lake",
      "west-lake",
      "track",
    ]);
  });

  it("connects every building entrance to the API navigation graph within 2 m", () => {
    const nodes = new Map(navigation.nodes.map((node) => [node.id, node]));
    for (const building of buildings) {
      expect(building.entrance, building.id).toBeTruthy();
      const entrance = building.entrance!;
      const node = nodes.get(entrance.node_id);
      expect(node, `${building.id} -> ${entrance.node_id}`).toBeTruthy();
      const distance = Math.hypot(node!.x - entrance.x, node!.z - entrance.z);
      expect(distance, building.id).toBeLessThanOrEqual(2);
    }
  });

  it("keeps six business entrance IDs and 24 static entrances with null building_id", () => {
    const nodes = new Map(navigation.nodes.map((node) => [node.id, node]));
    expect(navigation.meta.business_entrance_ids).toHaveLength(6);
    for (const id of navigation.meta.business_entrance_ids) {
      expect(nodes.has(id), id).toBe(true);
      expect(nodes.get(id)!.building_id, id).not.toBeNull();
    }
    const staticEntrances = navigation.nodes.filter((node) =>
      node.id.startsWith("ent-"),
    );
    expect(staticEntrances).toHaveLength(24);
    expect(staticEntrances.every((node) => node.building_id === null)).toBe(
      true,
    );
    expect(nodes.has(navigation.meta.d05_default_start_id)).toBe(true);
    expect(nodes.get("nav-grid-1-0")!.is_exit).toBe(false);
  });

  it("keeps the six historical assembly edge IDs and detailed-entrance retirement list", () => {
    const edgeIds = new Set(navigation.edges.map((edge) => edge.id));
    expect(navigation.meta.legacy_assembly_edge_ids).toHaveLength(6);
    for (const id of navigation.meta.legacy_assembly_edge_ids) {
      expect(edgeIds.has(id), id).toBe(true);
    }
    expect(navigation.retired_edge_ids.length).toBeGreaterThan(0);
    expect(navigation.edges.some((edge) => edge.accessible)).toBe(true);
  });
});
