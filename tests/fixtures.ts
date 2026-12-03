import { test as base, expect } from "@playwright/test";

interface AdminSession {
  token: string;
  expires_at: string;
  role: "admin";
}
export const test = base.extend<{ adminSession: AdminSession }>({
  adminSession: async ({ playwright, baseURL }, use) => {
    const apiBase = process.env.CAMPUS_E2E_API_ORIGIN || baseURL;
    const raw = await playwright.request.newContext({ baseURL: apiBase });
    let session: AdminSession;
    const provided = process.env.CAMPUS_E2E_ADMIN_TOKEN;
    if (provided) {
      const response = await raw.get("/api/v1/auth/session", {
        headers: { Authorization: "Bearer " + provided },
      });
      expect(response.ok()).toBeTruthy();
      const status = (await response.json()).data;
      expect(status.role).toBe("admin");
      session = {
        token: provided,
        expires_at: status.expires_at,
        role: "admin",
      };
    } else {
      const response = await raw.post("/api/v1/auth/login", {
        data: {
          username: process.env.CAMPUS_E2E_ADMIN_USERNAME || "demo-admin",
          password:
            process.env.CAMPUS_E2E_ADMIN_PASSWORD ||
            "TEST_ONLY_CAMPUS_ADMIN_PASSWORD_12345",
        },
      });
      expect(response.ok()).toBeTruthy();
      session = (await response.json()).data;
      expect(
        typeof session.token === "string" && session.token.length === 43,
      ).toBeTruthy();
    }
    try {
      await use(session);
    } finally {
      if (!provided)
        await raw.post("/api/v1/auth/logout", {
          data: {},
          headers: { Authorization: "Bearer " + session.token },
        });
      await raw.dispose();
    }
  },
  request: async ({ playwright, baseURL, adminSession }, use) => {
    const request = await playwright.request.newContext({
      baseURL: process.env.CAMPUS_E2E_API_ORIGIN || baseURL,
      extraHTTPHeaders: {
        Authorization: "Bearer " + adminSession.token,
        "X-Campus-Confirm": "reset",
      },
    });
    try {
      await use(request);
    } finally {
      await request.dispose();
    }
  },
  page: async ({ page, adminSession }, use) => {
    await page.addInitScript((session) => {
      sessionStorage.setItem(
        "campustwin-admin-session",
        JSON.stringify(session),
      );
    }, adminSession);
    await use(page);
  },
});
export { expect };
