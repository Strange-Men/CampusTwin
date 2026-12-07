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

const distantEdge = "edge-nav-west-assembly-nav-grid-0-0";
const distantLabel = /西门集合点 → 西环北路口/;

function blockedSelect(page: import("@playwright/test").Page) {
  return page.getByRole("combobox", { name: "临时阻断通道" });
}

function visibleDropdown(page: import("@playwright/test").Page) {
  return page.locator(".ant-select-dropdown:visible");
}

function blockedWrapper(page: import("@playwright/test").Page) {
  return page
    .locator(".ant-select")
    .filter({ has: page.getByRole("combobox", { name: "临时阻断通道" }) });
}

test("M8 blocked-edge filter defaults to local edges and expands on demand", async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.goto("/emergency");
  const count = page.getByTestId("blocked-edge-count");
  await expect(count).toContainText(/周边通道 \d+ 条 \/ 全部通道 \d+ 条/);
  const text = ((await count.textContent()) ?? "").replace(/\s+/g, " ");
  const match = text.match(/周边通道 (\d+) 条 \/ 全部通道 (\d+) 条/);
  expect(match).toBeTruthy();
  const peripheral = Number(match![1]);
  const all = Number(match![2]);
  const snapshot = (await (await request.get("/api/v1/snapshot")).json()).data;
  const accessible = snapshot.navigation.edges.filter(
    (edge: { accessible: boolean }) => edge.accessible,
  ).length;
  expect(peripheral).toBeGreaterThan(0);
  expect(peripheral).toBeLessThan(all);
  expect(all).toBe(accessible);

  const select = blockedSelect(page);
  const wrapper = blockedWrapper(page);
  await select.click();
  await select.fill("西门集合点 → 西环");
  await expect(visibleDropdown(page)).not.toContainText(
    "西门集合点 → 西环北路口",
  );
  await page.keyboard.press("Escape");

  await page.getByRole("checkbox", { name: "显示全部通道" }).check();
  await select.click();
  await select.fill("西门集合点 → 西环");
  await expect(visibleDropdown(page)).toContainText("西门集合点 → 西环北路口");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await expect(wrapper).toContainText("西门集合点 → 西环北路口");
  await page.screenshot({
    path: "test-results/m8-emergency-blocked-filter.png",
    fullPage: true,
  });

  // Narrowing the filter again must keep the selected distant edge in the Select.
  await page.getByRole("checkbox", { name: "显示全部通道" }).uncheck();
  await expect(wrapper).toContainText("西门集合点 → 西环北路口");
  await page.getByRole("button", { name: "触发模拟火灾 D05" }).click();
  await expect(page.getByTestId("emergency-result")).toHaveAttribute(
    "data-outcome",
    "reachable",
  );
  const afterTrigger = (await (await request.get("/api/v1/snapshot")).json())
    .data;
  expect(
    afterTrigger.simulation_runs[0].result.requested_blocked_edge_ids,
  ).toContain(distantEdge);
  const result = page.getByTestId("emergency-result");
  const beforeRerun = await result.getAttribute("data-run-id");
  await page.getByRole("button", { name: "按当前参数重新推演" }).click();
  await expect(result).not.toHaveAttribute("data-run-id", beforeRerun ?? "");
  const afterRerun = (await (await request.get("/api/v1/snapshot")).json())
    .data;
  expect(
    afterRerun.simulation_runs[0].result.requested_blocked_edge_ids,
  ).toContain(distantEdge);
});

test("M8 switching the event building clears blocked edges with a notice", async ({
  page,
}) => {
  await page.goto("/emergency");
  const select = blockedSelect(page);
  const wrapper = blockedWrapper(page);
  await select.click();
  await select.fill("中轴北路口 → 中轴中路口");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await expect(wrapper).toContainText("中轴北路口 → 中轴中路口");
  const building = page
    .locator(".ant-select")
    .filter({ has: page.getByRole("combobox", { name: "事件建筑" }) });
  await building.click();
  await page.getByRole("option", { name: "第一教学楼", exact: true }).click();
  await expect(
    page.getByText("已切换事件建筑，临时阻断通道已清空。"),
  ).toBeVisible();
  await expect(wrapper).not.toContainText("中轴北路口 → 中轴中路口");
});
