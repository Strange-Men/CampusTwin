import { expect, test } from "./fixtures";

test.beforeEach(async ({ request }) => {
  expect(
    (
      await request.post("/api/v1/simulator/actions", {
        data: { action: "reset", operation_id: crypto.randomUUID() },
      })
    ).ok(),
  ).toBeTruthy();
});

test("M8 renders 30 buildings, 30 entrances and the entrance camera preset", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.goto("/overview");
  const canvas = page.getByTestId("campus-canvas").locator("canvas");
  await expect(canvas).toHaveAttribute("data-camera-state", "idle");
  await expect(canvas).toHaveAttribute("data-building-count", "30");
  await expect(canvas).toHaveAttribute("data-lod2-count", "14");
  await expect(canvas).toHaveAttribute("data-lod15-count", "16");
  await expect(canvas).toHaveAttribute("data-entrance-count", "30");
  await expect(canvas).toHaveAttribute("data-scene-label-count", "12");
  const search = page.getByRole("searchbox", { name: "搜索建筑" });
  await search.fill("图书馆");
  await search.press("Enter");
  await expect(page.getByTestId("building-detail")).toHaveAttribute(
    "data-object-id",
    "bld-library",
  );
  await page
    .locator(".ant-select")
    .filter({ has: page.getByRole("combobox", { name: "校园预设视角" }) })
    .click();
  await page.getByRole("option", { name: "入口视角", exact: true }).click();
  await expect(canvas).toHaveAttribute("data-camera-view", "entrance");
  await expect(canvas).toHaveAttribute("data-camera-state", "moving");
  await expect(canvas).toHaveAttribute("data-camera-state", "idle");
  await page.screenshot({
    path: "test-results/m8-overview-1920.png",
    fullPage: true,
  });
  expect(errors).toEqual([]);
});

test("M8 emergency start excludes static ent- entrances but keeps D05 default", async ({
  page,
}) => {
  await page.goto("/emergency");
  const start = page
    .locator(".ant-select")
    .filter({ has: page.getByRole("combobox", { name: "导航起点" }) });
  await expect(start).toContainText("中轴北路口");
  await start.click();
  await expect(
    page.getByRole("option", { name: "第二教学楼入口", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("option", { name: "科技楼入口", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("option", { name: "中轴北路口", exact: true }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "触发模拟火灾 D05" }).click();
  await expect(page.getByTestId("emergency-result")).toHaveAttribute(
    "data-outcome",
    "reachable",
  );
  const snapshot = (await (await page.request.get("/api/v1/snapshot")).json())
    .data;
  expect(snapshot.simulation_runs[0].result.start_node_id).toBe("nav-grid-1-0");
  expect(snapshot.simulation_runs[0].result.exit_node_id).toBe("nav-assembly");
});
