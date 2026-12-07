import { create } from "zustand";
import type { Snapshot } from "../api/client";

export type CameraPresetView =
  | "south-axis"
  | "library-westlake"
  | "track-east-dorm";
export type CameraView =
  | "overview"
  | "top"
  | "east"
  | "entrance"
  | "focus"
  | "tour"
  | CameraPresetView;
interface TourState {
  ids: string[];
  index: number;
  status: "idle" | "running" | "paused" | "completed";
}
interface CampusState {
  snapshot: Snapshot | null;
  selectedId: string | null;
  focusVersion: number;
  view: CameraView;
  tour: TourState;
  runId: string | null;
  selectRun: (id: string | null) => void;
  update: (snapshot: Snapshot) => void;
  select: (id: string | null) => void;
  focus: () => void;
  setView: (
    view: "overview" | "top" | "east" | "entrance" | CameraPresetView,
  ) => void;
  startTour: (ids: string[]) => void;
  pauseTour: () => void;
  resumeTour: () => void;
  nextTour: () => void;
  stopTour: () => void;
}
const idleTour: TourState = { ids: [], index: 0, status: "idle" };
export const useCampus = create<CampusState>((set) => ({
  snapshot: null,
  selectedId: null,
  focusVersion: 0,
  view: "overview",
  tour: idleTour,
  runId: null,
  selectRun: (id) => set({ runId: id }),
  update: (snapshot) =>
    set((state) => ({
      snapshot,
      selectedId:
        state.snapshot && state.selectedId === null
          ? null
          : snapshot.buildings.some((b) => b.id === state.selectedId)
            ? state.selectedId
            : snapshot.buildings[0]?.id || null,
    })),
  select: (id) =>
    set((state) => ({
      selectedId: id,
      tour:
        state.tour.status === "running"
          ? { ...state.tour, status: "paused" }
          : state.tour,
    })),
  focus: () =>
    set((state) => ({
      focusVersion: state.focusVersion + 1,
      view: "focus",
      tour:
        state.tour.status === "running"
          ? { ...state.tour, status: "paused" }
          : state.tour,
    })),
  setView: (view) =>
    set((state) => ({
      view,
      focusVersion: state.focusVersion + 1,
      tour: idleTour,
    })),
  startTour: (ids) =>
    set((state) =>
      ids.length
        ? {
            tour: { ids, index: 0, status: "running" },
            selectedId: ids[0],
            view: "tour",
            focusVersion: state.focusVersion + 1,
          }
        : {},
    ),
  pauseTour: () =>
    set((state) =>
      state.tour.status === "running"
        ? { tour: { ...state.tour, status: "paused" } }
        : {},
    ),
  resumeTour: () =>
    set((state) =>
      state.tour.status === "paused"
        ? {
            tour: { ...state.tour, status: "running" },
            selectedId: state.tour.ids[state.tour.index],
            view: "tour",
            focusVersion: state.focusVersion + 1,
          }
        : {},
    ),
  nextTour: () =>
    set((state) => {
      if (!state.tour.ids.length) return {};
      const index = state.tour.index + 1;
      return index >= state.tour.ids.length
        ? { tour: { ...state.tour, status: "completed" } }
        : {
            tour: { ...state.tour, index },
            selectedId: state.tour.ids[index],
            view: state.tour.status === "running" ? "tour" : "focus",
            focusVersion: state.focusVersion + 1,
          };
    }),
  stopTour: () => set({ tour: idleTour }),
}));
