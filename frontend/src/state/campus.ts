import { create } from "zustand";
import type { Snapshot } from "../api/client";

interface CampusState {
  snapshot: Snapshot | null;
  selectedId: string | null;
  focusVersion: number;
  update: (snapshot: Snapshot) => void;
  select: (id: string) => void;
  focus: () => void;
}

export const useCampus = create<CampusState>((set) => ({
  snapshot: null,
  selectedId: null,
  focusVersion: 0,
  update: (snapshot) =>
    set((state) => ({
      snapshot,
      selectedId: snapshot.buildings.some((b) => b.id === state.selectedId)
        ? state.selectedId
        : snapshot.buildings[0]?.id || null,
    })),
  select: (id) => set({ selectedId: id }),
  focus: () => set((state) => ({ focusVersion: state.focusVersion + 1 })),
}));
