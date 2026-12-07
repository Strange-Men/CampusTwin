import { expect, test } from "./fixtures";
import type { Page } from "@playwright/test";

test.use({ viewport: { width: 1920, height: 1080 } });
test.beforeEach(async ({ request }) => {
  expect(
    (
      await request.post("/api/v1/simulator/actions", {
        data: { action: "reset", operation_id: crypto.randomUUID() },
      })
    ).ok(),
  ).toBeTruthy();
});

async function capture(page: Page, name: string) {
  const canvas = page.getByTestId("campus-canvas").locator("canvas");
  await expect(canvas).toHaveAttribute("data-camera-state", "idle");
  await expect(page.getByText("SSE 已连接", { exact: true })).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  // Allow chart entrance animation to settle before saving the original PNG.
  await page.waitForTimeout(1000);
  expect(
    await page.evaluate(
      () =>
        document.documentElement.scrollWidth <= innerWidth &&
        document.documentElement.scrollHeight <= innerHeight + 1,
    ),
  ).toBe(true);
  await page.screenshot({
    path: "test-results/delivery/" + name + ".png",
    fullPage: false,
  });
}

test("delivery D01 overview and backend object", async ({ page, request }) => {
  await page.goto("/overview");
  await page.getByTestId("building-bld-library").click();
  const library = (
    await (await request.get("/api/v1/buildings/bld-library")).json()
  ).data;
  await expect(page.getByTestId("detail-occupancy")).toHaveText(
    library.occupancy + " 人",
  );
  await expect(page.getByTestId("building-detail")).toHaveAttribute(
    "data-object-id",
    library.id,
  );
  await page.getByRole("button", { name: "回到全景", exact: true }).click();
  await capture(page, "D01-overview");
});

test("delivery D02 active confirmed crowd alert", async ({ page, request }) => {
  await page.goto("/safety");
  await page.getByRole("button", { name: "模拟人流超限 D02" }).click();
  await page.getByRole("button", { name: "查看 / 处置" }).click();
  await page
    .getByTestId("alert-detail")
    .getByRole("button", { name: "确认告警", exact: true })
    .click();
  await expect(
    page.getByTestId("alert-detail").getByText("已确认", { exact: true }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  const snapshot = (await (await request.get("/api/v1/snapshot")).json()).data;
  expect(snapshot.alerts[0].status).toBe("acknowledged");
  expect(
    snapshot.buildings.find((b: { id: string }) => b.id === "bld-library")
      .occupancy,
  ).toBe(960);
  await capture(page, "D02-safety");
});

test("delivery D03 real hourly energy anomaly", async ({ page, request }) => {
  await page.goto("/energy");
  await page.getByRole("button", { name: "模拟能耗异常 D03" }).click();
  await expect(page.getByTestId("energy-anomaly-count")).toHaveText("1");
  expect(
    (await (await request.get("/api/v1/energy?building_id=bld-library")).json())
      .data.anomalies[0].ratio,
  ).toBe(2);
  await capture(page, "D03-energy");
});

test("delivery D04 shared device faults", async ({ page, request }) => {
  await page.goto("/devices");
  await page.getByRole("button", { name: "模拟设备故障 D04" }).click();
  await expect(
    page.getByRole("cell", { name: "故障", exact: true }),
  ).toHaveCount(2);
  expect(
    (await (await request.get("/api/v1/devices?status=fault")).json()).data,
  ).toHaveLength(2);
  await capture(page, "D04-devices");
});

test("delivery D05 saved A star route and risk", async ({ page, request }) => {
  await page.goto("/emergency");
  await page.getByRole("button", { name: "触发模拟火灾 D05" }).click();
  await expect(page.getByTestId("emergency-result")).toHaveAttribute(
    "data-outcome",
    "reachable",
  );
  const snapshot = (await (await request.get("/api/v1/snapshot")).json()).data;
  const run = snapshot.simulation_runs[0];
  await expect(page.getByTestId("scene-route")).toHaveAttribute(
    "data-node-ids",
    run.result.node_ids.join(","),
  );
  // M8 keeps the D05 default start, assembly point and rules, but the route now detours
  // around the newly validated teaching-2 / secondary-school / office footprints.
  expect(run.result.node_ids[0]).toBe("nav-grid-1-0");
  expect(run.result.node_ids[1]).toBe("nav-grid-1-1");
  expect(run.result.node_ids.at(-1)).toBe("nav-assembly");
  expect(new Set(run.result.node_ids).size).toBe(run.result.node_ids.length);
  const pathCost = run.result.node_ids
    .slice(1)
    .reduce((sum: number, id: string, index: number) => {
      const edge = snapshot.navigation.edges.find(
        (e: {
          from_node_id: string;
          to_node_id: string;
          accessible: boolean;
        }) =>
          e.from_node_id === run.result.node_ids[index] &&
          e.to_node_id === id &&
          e.accessible,
      );
      expect(edge).toBeDefined();
      return sum + edge.distance;
    }, 0);
  expect(run.result.distance_m).toBe(pathCost);
  await expect(page.getByTestId("route-distance")).toHaveText(
    run.result.distance_m.toFixed(1) + " m",
  );
  expect(run.result.distance_m).toBeGreaterThan(0);
  await capture(page, "D05-emergency");
});

test("delivery D06 search and paused campus tour", async ({
  page,
  request,
}) => {
  await page.goto("/guide");
  expect(
    (await (await request.get("/api/v1/guide")).json()).data.stops,
  ).toHaveLength(6);
  const search = page.getByRole("searchbox", { name: "搜索建筑" });
  await search.fill("图书馆");
  await search.press("Enter");
  await expect(page.getByTestId("building-detail")).toHaveAttribute(
    "data-object-id",
    "bld-library",
  );
  await search.fill("");
  await page.getByRole("button", { name: "开始校园漫游 D06" }).click();
  await expect(page.getByTestId("tour-status")).toHaveAttribute(
    "data-stop",
    "bld-library",
  );
  // Pause while the first transition is still in flight: the camera must freeze here
  // and report idle instead of keeping a motion that can never advance.
  await expect(
    page.getByTestId("campus-canvas").locator("canvas"),
  ).toHaveAttribute("data-camera-state", "moving");
  await page.getByRole("button", { name: "暂停漫游", exact: true }).click();
  await expect(page.getByTestId("tour-status")).toHaveAttribute(
    "data-state",
    "paused",
  );
  await capture(page, "D06-guide");
});
