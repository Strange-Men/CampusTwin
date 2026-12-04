import { afterEach, describe, expect, it, vi } from "vitest";
import { SESSION_KEY, useAuth, validSession } from "./auth";
afterEach(() => {
  useAuth.getState().setSession(null);
  vi.unstubAllGlobals();
  vi.useRealTimers();
});
const session = () => ({
  token: "a".repeat(43),
  expires_at: new Date(Date.now() + 60_000).toISOString(),
  role: "admin" as const,
});
describe("short administrator session", () => {
  it("stores only the short token contract and clears it on logout", () => {
    const storage = { setItem: vi.fn(), removeItem: vi.fn() };
    vi.stubGlobal("sessionStorage", storage);
    const value = { ...session(), password: "must never be stored" };
    useAuth.getState().setSession(value, true);
    expect(useAuth.getState().verified).toBe(true);
    expect(storage.setItem).toHaveBeenCalledWith(
      SESSION_KEY,
      JSON.stringify({
        token: value.token,
        expires_at: value.expires_at,
        role: value.role,
      }),
    );
    expect(storage.setItem.mock.calls[0][1]).not.toContain("password");
    useAuth.getState().setSession(null);
    expect(storage.removeItem).toHaveBeenCalledWith(SESSION_KEY);
    expect(useAuth.getState().verified).toBe(false);
  });
  it("rejects expired, malformed and non-admin sessions", () => {
    vi.useFakeTimers();
    const value = session();
    expect(validSession(value)).toBe(true);
    expect(validSession({ ...value, role: "visitor" })).toBe(false);
    expect(validSession({ ...value, expires_at: "2026-12-03T10:00:00" })).toBe(
      false,
    );
    expect(validSession({ ...value, token: "bad\nheader" })).toBe(false);
    vi.advanceTimersByTime(60_001);
    expect(validSession(value)).toBe(false);
  });
  it("keeps an unverified restored session read-only until the server confirms it", () => {
    useAuth.getState().setSession(session());
    expect(useAuth.getState().verified).toBe(false);
    useAuth.getState().verify(session().expires_at);
    expect(useAuth.getState().verified).toBe(true);
  });
  it("expires a live session at the server TTL and blocks further writes", () => {
    vi.useFakeTimers();
    useAuth.getState().setSession(session(), true);
    expect(useAuth.getState().expired).toBe(false);
    vi.advanceTimersByTime(60_001);
    expect(useAuth.getState().session).toBeNull();
    expect(useAuth.getState().verified).toBe(false);
    expect(useAuth.getState().expired).toBe(true);
  });
  it("works in memory when browser storage is disabled", () => {
    vi.stubGlobal("sessionStorage", {
      setItem: () => {
        throw new Error("disabled");
      },
    });
    const value = session();
    useAuth.getState().setSession(value, true);
    expect(useAuth.getState().session).toEqual(value);
  });
});
