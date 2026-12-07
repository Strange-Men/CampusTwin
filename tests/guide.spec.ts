import type { Page } from "@playwright/test";
import { expect, test } from "./fixtures";

interface CameraMotionStore {
  samples: string[];
  observer: MutationObserver;
}

/**
 * Records data-camera-position on every mutation that reports data-camera-state
 * "moving". The observer callback still runs in the same frame task that wrote the
 * position, so slow software rasterizers cannot advance the transition between the
 * state check and the position read.
 */
async function recordCameraMotion(page: Page) {
  await page.evaluate(() => {
    const canvas = document.querySelector<HTMLCanvasElement>(
      '[data-testid="campus-canvas"] canvas',
    );
    if (!canvas) throw new Error("campus canvas missing");
    const samples: string[] = [];
    const observer = new MutationObserver(() => {
      if (canvas.dataset.cameraState !== "moving") return;
      const position = canvas.dataset.cameraPosition;
      if (position) samples.push(position);
    });
    observer.observe(canvas, {
      attributes: true,
      attributeFilter: ["data-camera-state"],
    });
    (
      window as unknown as { __cameraMotion?: CameraMotionStore }
    ).__cameraMotion = { samples, observer };
  });
}

async function firstMotionPosition(page: Page) {
  await page.waitForFunction(
    () =>
      Boolean(
        (window as unknown as { __cameraMotion?: CameraMotionStore })
          .__cameraMotion?.samples.length,
      ),
    undefined,
    { polling: 50 },
  );
  const position = await page.evaluate(() => {
    const store = (window as unknown as { __cameraMotion?: CameraMotionStore })
      .__cameraMotion;
    store?.observer.disconnect();
    return store?.samples[0] ?? null;
  });
  expect(position).not.toBeNull();
  return position as string;
}

test.beforeEach(async ({ request }) => {
  expect(
    (
      await request.post("/api/v1/simulator/actions", {
        data: { operation_id: crypto.randomUUID(), action: "reset" },
      })
    ).ok(),
  ).toBeTruthy();
});

test("D06 shared search smooth views interruptible tour and current risk", async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  await page.goto("/guide");
  await expect(
    page.getByRole("heading", { name: "探索校园 · 六站漫游" }),
  ).toBeVisible();
  const canvas = page.getByTestId("campus-canvas").locator("canvas");
  await expect(canvas).toHaveAttribute("data-camera-state", "idle");
  const search = page.getByRole("searchbox", { name: "搜索建筑" });
  await search.fill("图书馆");
  await expect(page.locator(".building-list button")).toHaveCount(1);
  await search.press("Enter");
  await expect(page.getByTestId("building-detail")).toHaveAttribute(
    "data-object-id",
    "bld-library",
  );
  await expect(canvas).toHaveAttribute("data-camera-state", "idle");
  const focused = await canvas.getAttribute("data-camera-position");
  await page
    .locator(".ant-select")
    .filter({ has: page.getByRole("combobox", { name: "校园预设视角" }) })
    .click();
  await recordCameraMotion(page);
  await page.getByRole("option", { name: "俯瞰视角", exact: true }).click();
  const inMotion = await firstMotionPosition(page);
  await expect(canvas).toHaveAttribute("data-camera-state", "idle");
  const top = await canvas.getAttribute("data-camera-position");
  expect(top).not.toBe(focused);
  expect(top).not.toBe(inMotion);
  await search.fill("");
  await page.getByRole("button", { name: "开始校园漫游 D06" }).click();
  const status = page.getByTestId("tour-status");
  await expect(status).toHaveAttribute("data-state", "running");
  await expect(status).toHaveAttribute("data-stop", "bld-library");
  await page.getByRole("button", { name: "暂停漫游", exact: true }).click();
  await expect(status).toHaveAttribute("data-state", "paused");
  const pausePosition = await canvas.getAttribute("data-camera-position");
  await page.waitForTimeout(250);
  expect(await canvas.getAttribute("data-camera-position")).toBe(pausePosition);
  await page.getByRole("button", { name: "继续漫游", exact: true }).click();
  await expect(status).toHaveAttribute("data-state", "running");
  await canvas.hover();
  await page.mouse.wheel(0, 100);
  await expect(status).toHaveAttribute("data-state", "paused");
  await page.getByRole("button", { name: "下一站", exact: true }).click();
  await expect(status).toHaveAttribute("data-stop", "bld-teaching");
  await expect(page.getByTestId("building-detail")).toHaveAttribute(
    "data-object-id",
    "bld-teaching",
  );
  const fire = await request.post("/api/v1/demo/scenarios/D05", {
    data: { operation_id: crypto.randomUUID(), risk_radius: 30 },
  });
  expect(fire.ok()).toBeTruthy();
  await expect(page.getByText(/段路线受模拟风险阻断/)).toBeVisible({
    timeout: 10000,
  });
  const library = page.locator(".tour-stops article").filter({
    has: page.getByRole("button", { name: "导览定位图书馆", exact: true }),
  });
  await expect(library).toContainText("当前状态：严重");
  await page.getByRole("button", { name: "结束并回到总览" }).click();
  await expect(status).toHaveAttribute("data-state", "idle");
  await expect(canvas).toHaveAttribute("data-camera-view", "overview");
  await expect(canvas).toHaveAttribute("data-camera-state", "idle");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollHeight <= window.innerHeight + 1,
    ),
  ).toBe(true);
  await page.screenshot({
    path: "test-results/m4-guide-1920.png",
    fullPage: true,
  });
  expect(errors).toEqual([]);
});

test("guide API failure has explicit retry and no fabricated route", async ({
  page,
}) => {
  await page.route("**/api/v1/guide", (r) =>
    r.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "GUIDE_UNAVAILABLE", message: "导览服务暂不可用" },
        request_id: "guide-failure",
      }),
    }),
  );
  await page.goto("/guide");
  await expect(
    page.getByRole("alert").filter({ hasText: "导览服务暂不可用" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "开始校园漫游 D06" }),
  ).toHaveCount(0);
  await page.unroute("**/api/v1/guide");
  await page.getByRole("button", { name: "重试导览" }).click();
  await expect(
    page.getByRole("button", { name: "开始校园漫游 D06" }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/m4-guide-recovered.png",
    fullPage: true,
  });
});

test("six modules fit laptop desktop and render actual shared scene", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  for (const path of [
    "overview",
    "safety",
    "energy",
    "devices",
    "emergency",
    "guide",
  ]) {
    await page.goto("/" + path);
    await expect(
      page.getByTestId("campus-canvas").locator("canvas"),
    ).toBeVisible();
    await expect(page.locator(".business-dock")).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollHeight <= window.innerHeight + 1,
      ),
    ).toBe(true);
    await page.screenshot({
      path: "test-results/m4-" + path + "-1366.png",
      fullPage: true,
    });
  }
});

test("camera transition completes on wall time with a slow render loop", async ({
  page,
}) => {
  await page.addInitScript(() => {
    const originalFrame = window.requestAnimationFrame.bind(window),
      originalCancel = window.cancelAnimationFrame.bind(window);
    const pending = new Map<number, { timer: number; frame?: number }>();
    let nextId = 1;
    window.requestAnimationFrame = (callback) => {
      const id = nextId++,
        entry: { timer: number; frame?: number } = { timer: 0 };
      entry.timer = window.setTimeout(() => {
        entry.frame = originalFrame((time) => {
          pending.delete(id);
          callback(time);
        });
      }, 320);
      pending.set(id, entry);
      return id;
    };
    window.cancelAnimationFrame = (id) => {
      const entry = pending.get(id);
      if (entry) {
        clearTimeout(entry.timer);
        if (entry.frame !== undefined) originalCancel(entry.frame);
        pending.delete(id);
      }
    };
  });
  await page.goto("/overview");
  const canvas = page.getByTestId("campus-canvas").locator("canvas");
  await expect(canvas).toHaveAttribute("data-camera-state", "idle");
  const before = Number(await canvas.getAttribute("data-frame-count"));
  await page
    .locator(".ant-select")
    .filter({ has: page.getByRole("combobox", { name: "校园预设视角" }) })
    .click();
  await recordCameraMotion(page);
  await page.getByRole("option", { name: "俯瞰视角", exact: true }).click();
  const partial = await firstMotionPosition(page);
  await expect(canvas).toHaveAttribute("data-camera-state", "idle");
  expect(await canvas.getAttribute("data-camera-position")).not.toBe(partial);
  expect(
    Number(await canvas.getAttribute("data-frame-count")) - before,
  ).toBeGreaterThan(1);
});

test("resume restores the named tour station and browser back ends roaming", async ({
  page,
}) => {
  await page.goto("/overview");
  await page.getByRole("button", { name: /虚拟导览/ }).click();
  await page.getByRole("button", { name: "开始校园漫游 D06" }).click();
  const status = page.getByTestId("tour-status");
  await expect(status).toHaveAttribute("data-stop", "bld-library");
  await page
    .getByRole("button", { name: "导览定位第一食堂", exact: true })
    .click();
  await expect(status).toHaveAttribute("data-state", "paused");
  await expect(page.getByTestId("building-detail")).toHaveAttribute(
    "data-object-id",
    "bld-canteen",
  );
  await page.getByRole("button", { name: "继续漫游", exact: true }).click();
  await expect(status).toHaveAttribute("data-state", "running");
  await expect(page.getByTestId("building-detail")).toHaveAttribute(
    "data-object-id",
    "bld-library",
  );
  await page.goBack();
  await expect(page).toHaveURL("http://127.0.0.1:5173/overview");
  await expect(
    page.getByTestId("campus-canvas").locator("canvas"),
  ).toHaveAttribute("data-camera-view", "overview");
  await expect(page.locator(".scene-tour-badge")).toHaveCount(0);
});
