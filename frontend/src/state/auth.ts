import { create } from "zustand";
import { useActivity } from "./activity";

export interface AdminSession {
  token: string;
  expires_at: string;
  role: "admin";
}
export const SESSION_KEY = "campustwin-admin-session";
export function validSession(value: unknown): value is AdminSession {
  if (!value || typeof value !== "object") return false;
  const session = value as Partial<AdminSession>;
  return (
    session.role === "admin" &&
    typeof session.token === "string" &&
    /^[A-Za-z0-9_-]{20,512}$/.test(session.token) &&
    typeof session.expires_at === "string" &&
    /(?:Z|\+00:00)$/.test(session.expires_at) &&
    Number.isFinite(Date.parse(session.expires_at)) &&
    Date.parse(session.expires_at) > Date.now()
  );
}
function read(): AdminSession | null {
  try {
    if (typeof sessionStorage === "undefined") return null;
    const value: unknown = JSON.parse(
      sessionStorage.getItem(SESSION_KEY) || "null",
    );
    if (validSession(value))
      return {
        token: value.token,
        expires_at: value.expires_at,
        role: "admin",
      };
    sessionStorage.removeItem(SESSION_KEY);
  } catch {
    /* Storage can be unavailable; the tab remains a visitor. */
  }
  return null;
}
interface AuthState {
  session: AdminSession | null;
  verified: boolean;
  expired: boolean;
  setSession: (value: AdminSession | null, verified?: boolean) => void;
  verify: (expiresAt: string) => void;
}
let expiryTimer: ReturnType<typeof setTimeout> | null = null;
export const useAuth = create<AuthState>((set, get) => {
  // Expiry is enforced by a timer outside render so the write gate stays pure.
  const arm = () => {
    if (expiryTimer) clearTimeout(expiryTimer);
    expiryTimer = null;
    const session = get().session;
    if (!session) return;
    const remaining = Date.parse(session.expires_at) - Date.now();
    if (remaining <= 0) {
      set({ session: null, verified: false, expired: true });
      return;
    }
    expiryTimer = setTimeout(() => {
      expiryTimer = null;
      const current = get().session;
      if (current && Date.parse(current.expires_at) <= Date.now())
        set({ session: null, verified: false, expired: true });
    }, remaining);
  };
  return {
    session: read(),
    verified: false,
    expired: false,
    setSession: (value, verified = false) => {
      const session = validSession(value)
        ? {
            token: value.token,
            expires_at: value.expires_at,
            role: "admin" as const,
          }
        : null;
      try {
        if (session)
          sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
        else sessionStorage.removeItem(SESSION_KEY);
      } catch {
        /* A short session may live only in memory until this tab closes. */
      }
      set({ session, verified: Boolean(session) && verified, expired: false });
      arm();
    },
    verify: (expiresAt) => {
      const valid =
        Boolean(get().session) && Date.parse(expiresAt) > Date.now();
      set((state) => ({
        session: state.session
          ? { ...state.session, expires_at: expiresAt }
          : null,
        verified: valid,
        expired: !valid,
      }));
      arm();
    },
  };
});

export function useCanWrite() {
  const { session, verified, expired } = useAuth();
  const suspended = useActivity((state) => state.suspended);
  return Boolean(!suspended && session && verified && !expired);
}
