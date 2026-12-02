import { expect, test } from "@playwright/test";

test.beforeEach(async ({ request }) => {
  expect(
    (
      await request.post("/api/v1/simulator/actions", {
        data: { action: "reset", operation_id: crypto.randomUUID() },
      })
    ).ok(),
  ).toBeTruthy();
});

test("D02 risk → alert → confirmation → recovery → closure", async ({
  page,
  request,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/safety");
  await expect(page.getByText("当前筛选范围内无告警")).toBeVisible();
  await page.getByRole("button", { name: "模拟人流超限 D02" }).click();
  await expect(
    page.getByRole("cell", { name: "持续触发", exact: true }),
  ).toBeVisible();
  const snapshot = (await (await request.get("/api/v1/snapshot")).json()).data;
  const library = snapshot.buildings.find(
    (b: { id: string }) => b.id === "bld-library",
  );
  expect(library.occupancy).toBe(960);
  expect(library.status).toBe("critical");
  await expect(
    page.getByRole("img", { name: /各建筑模拟人流容量占比/ }),
  ).toHaveAttribute("aria-label", /图书馆 120.0%/);
  expect(snapshot.alerts).toHaveLength(1);
  expect(snapshot.overview.open_alerts).toBe(1);
  await page.getByRole("button", { name: "模拟人流超限 D02" }).click();
  await expect(page.getByRole("button", { name: "查看 / 处置" })).toHaveCount(
    1,
  );
  await page.getByRole("button", { name: "查看 / 处置" }).click();
  const detail = page.getByTestId("alert-detail");
  await expect(
    detail.getByRole("button", { name: "关闭告警", exact: true }),
  ).toBeDisabled();
  await detail.getByRole("button", { name: "确认告警", exact: true }).click();
  await expect(
    detail.getByRole("button", { name: "确认告警", exact: true }),
  ).toBeDisabled();
  await expect(detail.getByText("已确认", { exact: true })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(
    page.getByRole("dialog", { name: "告警详情与处置" }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "恢复图书馆人数" }).click();
  await expect(
    page.getByRole("cell", { name: "已解除", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "查看 / 处置" }).click();
  await expect(
    detail.getByRole("button", { name: "关闭告警", exact: true }),
  ).toBeEnabled();
  await detail.getByRole("button", { name: "关闭告警", exact: true }).click();
  await expect(detail.getByText("已关闭", { exact: true })).toBeVisible();
  await page.screenshot({
    path: "test-results/m1-safety-detail.png",
    fullPage: true,
  });
  await page.keyboard.press("Escape");
  await expect(
    page.getByRole("dialog", { name: "告警详情与处置" }),
  ).toHaveCount(0);
  await expect(page.getByText("当前筛选范围内无告警")).toBeVisible();
  const closed = (
    await (await request.get("/api/v1/alerts?status=resolved")).json()
  ).data;
  expect(closed).toHaveLength(1);
  expect(closed[0].actions.map((a: { action: string }) => a.action)).toEqual([
    "acknowledge",
    "resolve",
  ]);
  await page.screenshot({ path: "test-results/m1-safety.png", fullPage: true });
  expect(errors).toEqual([]);
});

test("SSE fails to REST polling and reconnects with current shared state", async ({
  page,
  request,
}) => {
  let disconnected = true;
  await page.route("**/api/v1/events", (route) =>
    disconnected ? route.abort() : route.continue(),
  );
  await page.goto("/safety");
  await page.getByTestId("building-bld-library").click();
  await expect(page.getByText("轮询降级 · 5s")).toBeVisible();
  expect(
    (
      await request.post("/api/v1/demo/scenarios/D02", {
        data: { operation_id: crypto.randomUUID(), mode: "trigger" },
      })
    ).ok(),
  ).toBeTruthy();
  await expect(page.getByTestId("detail-occupancy")).toHaveText("960 人", {
    timeout: 12000,
  });
  disconnected = false;
  await expect(page.getByText("SSE 已连接")).toBeVisible({ timeout: 15000 });
  await expect(
    page.getByRole("cell", { name: "持续触发", exact: true }),
  ).toBeVisible();
});

test("simulation worker advances and pause persists", async ({
  page,
  request,
}) => {
  await page.goto("/overview");
  await page.getByRole("button", { name: "开始模拟", exact: true }).click();
  await expect
    .poll(
      async () =>
        (await (await request.get("/api/v1/simulator")).json()).data.step_index,
      { timeout: 12000 },
    )
    .toBeGreaterThan(0);
  await page.getByRole("button", { name: "暂停模拟", exact: true }).click();
  await expect(page.getByText("已暂停", { exact: true })).toBeVisible();
  expect(
    (await (await request.get("/api/v1/simulator")).json()).data.paused,
  ).toBe(true);
});
