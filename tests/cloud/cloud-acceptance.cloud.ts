import { mkdir } from "node:fs/promises";
import { expect, test } from "@playwright/test";

const pageUrl = process.env.CAMPUS_CLOUD_PAGE_URL;
const apiUrl = process.env.CAMPUS_CLOUD_API_URL;
const username = process.env.CAMPUS_CLOUD_ADMIN_USERNAME;
const password = process.env.CAMPUS_CLOUD_ADMIN_PASSWORD;
const capture = process.env.CAMPUS_CLOUD_CAPTURE === "1";
const ready = Boolean(pageUrl && apiUrl && username && password);

// This suite never runs without real Free-plan URLs and an administrator configured in the
// service environment. It must not be pointed at localhost; local gates use the standard suite.
test.describe("real cloud acceptance", () => {
  test.skip(!ready, "Set CampusTwin cloud URLs and administrator ENV to run.");

  test("visitor read-only, administrator writes, six modules and reset", async ({
    playwright,
    browser,
  }) => {
    const api = await playwright.request.newContext({ baseURL: apiUrl });
    const call = async (
      path: string,
      init: Parameters<typeof api.fetch>[1] = {},
    ) => {
      for (let attempt = 0; attempt < 3; attempt++) {
        const response = await api.fetch(path, {
          timeout: 120_000,
          ...init,
        });
        if (response.status() !== 503 || attempt === 2) return response;
        await new Promise((resolve) => setTimeout(resolve, 5_000));
      }
      throw new Error("unreachable");
    };
    const json = { "Content-Type": "application/json" };

    const health = await call("/api/v1/health");
    expect(health.status()).toBe(200);
    expect((await health.json()).data.revision).toBe("0005");
    expect((await call("/api/v1/live")).status()).toBe(200);
    expect(
      (await (await call("/api/v1/snapshot")).json()).data.buildings,
    ).toHaveLength(6);
    expect(
      (
        await call("/api/v1/buildings", {
          headers: { Origin: "https://evil.example" },
        })
      ).status(),
    ).toBe(403);
    expect(
      (
        await call("/api/v1/telemetry", {
          method: "POST",
          data: {},
          headers: json,
        })
      ).status(),
    ).toBe(401);

    const login = await call("/api/v1/auth/login", {
      method: "POST",
      data: { username, password },
      headers: json,
    });
    expect(login.status()).toBe(200);
    const token = (await login.json()).data.token as string;
    const admin = {
      Authorization: "Bearer " + token,
      "X-Campus-Confirm": "reset",
    };
    expect(
      (
        await call("/api/v1/auth/session", {
          headers: { Authorization: admin.Authorization },
        })
      ).status(),
    ).toBe(200);

    const reset = (key: string) =>
      call("/api/v1/simulator/actions", {
        method: "POST",
        data: { operation_id: key, action: "reset" },
        headers: admin,
      });
    const scenario = (code: string, key: string) =>
      call("/api/v1/demo/scenarios/" + code, {
        method: "POST",
        data: { operation_id: key, mode: "trigger" },
        headers: admin,
      });
    expect((await reset("cloud-start")).status()).toBe(200);
    for (const code of ["D02", "D03", "D04"]) {
      expect((await scenario(code, "cloud-" + code)).status()).toBe(200);
    }
    const fire = await call("/api/v1/demo/scenarios/D05", {
      method: "POST",
      data: { operation_id: "cloud-D05" },
      headers: admin,
    });
    expect(fire.status()).toBe(200);
    const bundle = (await fire.json()).data;
    expect(["completed", "failed"]).toContain(bundle.run.status);
    expect(bundle.alert_ids.length).toBeGreaterThan(0);

    const page = await browser.newPage({
      viewport: { width: 1920, height: 1080 },
    });
    await page.goto("/overview", { waitUntil: "domcontentloaded" });
    await expect(page.getByText("模拟数据", { exact: true })).toBeVisible({
      timeout: 90_000,
    });
    await expect(page.getByText("访客只读", { exact: true })).toBeVisible();
    for (const path of ["safety", "energy", "devices", "emergency", "guide"]) {
      await page.goto("/" + path);
      await expect(page.getByRole("navigation")).toBeVisible();
      await page.reload();
      await expect(page.getByRole("navigation")).toBeVisible();
    }
    if (capture) {
      await mkdir(".runtime/cloud-shots", { recursive: true });
      for (const path of [
        "overview",
        "safety",
        "energy",
        "devices",
        "emergency",
        "guide",
      ]) {
        await page.goto("/" + path);
        await page.waitForTimeout(1_500);
        await page.screenshot({ path: `.runtime/cloud-shots/${path}.png` });
      }
    }
    await page.close();

    expect((await reset("cloud-end")).status()).toBe(200);
    await api.dispose();
  });
});
