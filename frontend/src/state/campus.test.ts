import { expect, it } from "vitest";
import type { Snapshot } from "../api/client";
import { useCampus } from "./campus";

it("preserves a user-cleared selection when the next server snapshot arrives", () => {
  const snapshot: Snapshot = {
    alerts: [],
    devices: [],
    navigation: {
      nodes: [],
      edges: [],
      version: "outdoor-v1",
      unit: "m",
      source: "simulator",
    },
    emergencies: [],
    simulation_runs: [],
    simulator: {
      seed: 25,
      clock: "2026-12-02T00:00:00Z",
      paused: true,
      step_index: 0,
      source: "simulator",
    },
    buildings: [
      {
        id: "bld-library",
        campus_id: "demo",
        name: "图书馆",
        category: "学习",
        description: "测试对象",
        floors: 5,
        capacity: 800,
        x: 0,
        z: 0,
        width: 20,
        depth: 10,
        height: 20,
        occupancy: 320,
        status: "normal",
        updated_at: "2026-12-02T00:00:00Z",
      },
    ],
    overview: {
      campus_name: "测试校园",
      building_count: 1,
      device_count: 0,
      occupancy: 320,
      open_alerts: 0,
      electricity_kwh: 0,
      water_m3: 0,
      source: "simulator",
      simulated_at: "2026-12-02T00:00:00Z",
      energy_start: "2026-12-01T00:00:00Z",
      energy_end: "2026-12-02T00:00:00Z",
      sample_revision: 0,
    },
  };
  useCampus.setState({ snapshot: null, selectedId: null });
  useCampus.getState().update(snapshot);
  expect(useCampus.getState().selectedId).toBe("bld-library");
  useCampus.getState().select(null);
  useCampus.getState().update({
    ...snapshot,
    buildings: snapshot.buildings.map((b) => ({ ...b, occupancy: 377 })),
  });
  expect(useCampus.getState().selectedId).toBeNull();
  expect(useCampus.getState().snapshot?.buildings[0].occupancy).toBe(377);
});
