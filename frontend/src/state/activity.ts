import { create } from "zustand";

export type Suspension = "hidden" | "idle" | null;
interface ActivityState {
  suspended: Suspension;
  revision: number;
  pause: (reason: Exclude<Suspension, null>) => void;
  resume: () => void;
}
export const useActivity = create<ActivityState>((set) => ({
  suspended:
    typeof document !== "undefined" && document.hidden ? "hidden" : null,
  revision: 0,
  pause: (suspended) => set({ suspended }),
  resume: () => {
    if (typeof document !== "undefined" && document.hidden) return;
    set((state) => ({ suspended: null, revision: state.revision + 1 }));
  },
}));
