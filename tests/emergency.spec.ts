import { expect, test } from "@playwright/test";

test.beforeEach(async ({ request }) => {
  expect(
    (
      await request.post("/api/v1/simulator/actions", {
        data: { operation_id: crypto.randomUUID(), action: "reset" },
      })
    ).ok(),
  ).toBeTruthy();
});

test("D05 persists fire, reroutes, plays and replaces unreachable results", async ({
  page,
  request,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  await page.goto("/emergency");
  await expect(
    page.getByText("尚无推演记录，请选择事件参数后触发模拟"),
  ).toBeVisible();
  await page.getByRole("button", { name: "触发模拟火灾 D05" }).click();
  const result = page.getByTestId("emergency-result");
  await expect(result).toHaveAttribute("data-outcome", "reachable");
  const snapshot = (await (await request.get("/api/v1/snapshot")).json()).data;
  const run = snapshot.simulation_runs[0];
  expect(snapshot.emergencies[0].risk_radius).toBe(20);
  expect(snapshot.emergencies[0].building_id).toBe("bld-library");
  expect(snapshot.alerts[0].trigger_event_id).toBe(snapshot.emergencies[0].id);
  await expect(result).toHaveAttribute("data-run-id", run.id);
  await expect(page.getByTestId("scene-route")).toHaveAttribute(
    "data-node-ids",
    run.result.node_ids.join(","),
  );
  await expect(page.getByTestId("building-detail")).toContainText("严重");
  await expect(page.getByTestId("route-distance")).toHaveText(
    run.result.distance_m.toFixed(1) + " m",
  );
  await page.getByRole("button", { name: "播放路线", exact: true }).click();
  await expect(page.getByTestId("route-play-progress")).not.toContainText(
    /^0%/,
  );
  await page.getByRole("button", { name: "暂停路线播放" }).click();
  const paused = await page.getByTestId("route-play-progress").textContent();
  await page.getByRole("button", { name: "重播路线" }).click();
  await expect(
    page.getByRole("button", { name: "暂停路线播放" }),
  ).toBeVisible();
  expect(paused).toContain("路线播放进度");
  await page.getByRole("button", { name: "暂停路线播放" }).click();
  await page.screenshot({
    path: "test-results/m3-emergency-route.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "阻断目标全部入口" }).click();
  await page.getByRole("button", { name: "按当前参数重新推演" }).click();
  await expect(result).toHaveAttribute("data-outcome", "unreachable");
  await expect(page.getByTestId("scene-route")).toHaveAttribute(
    "data-node-ids",
    "",
  );
  await expect(page.getByTestId("route-distance")).toHaveText("不可达");
  await expect(
    page.getByRole("button", { name: "播放路线", exact: true }),
  ).toBeDisabled();
  const failed = (await (await request.get("/api/v1/snapshot")).json()).data
    .simulation_runs[0];
  expect(failed.status).toBe("failed");
  expect(failed.result.reason).toBe("no_path");
  expect(failed.result.points).toEqual([]);
  await page.screenshot({
    path: "test-results/m3-unreachable.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "结束所选建筑事件" }).click();
  await expect(
    page.getByText(
      "模拟事件已结束。请到安全预警中心确认并关闭火灾告警，推演记录继续保留。",
    ),
  ).toBeVisible();
  await expect(page.getByTestId("building-detail")).toContainText("正常");
  const aid = snapshot.emergencies[0].alert_id;
  for (const action of ["acknowledge", "resolve"])
    expect(
      (
        await request.post("/api/v1/alerts/" + aid + "/actions", {
          data: { action, note: "模拟演示处置" },
        })
      ).ok(),
    ).toBeTruthy();
  await page.reload();
  await expect(result).toHaveAttribute("data-run-id", failed.id);
  expect(
    (await (await request.get("/api/v1/alerts?status=active")).json()).data,
  ).toEqual([]);
  expect(errors).toEqual([]);
});

test("emergency write failure is visible without inventing a result", async ({
  page,
}) => {
  await page.route("**/api/v1/demo/scenarios/D05", (r) =>
    r.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "DATABASE_UNAVAILABLE", message: "应急服务暂不可用" },
        request_id: "emergency-failure",
      }),
    }),
  );
  await page.goto("/emergency");
  await page.getByRole("button", { name: "触发模拟火灾 D05" }).click();
  await expect(
    page.getByRole("alert").filter({ hasText: "应急服务暂不可用" }),
  ).toBeVisible();
  await expect(page.getByTestId("emergency-result")).toHaveCount(0);
  await expect(page.getByTestId("scene-route")).toHaveCount(0);
  await page.screenshot({
    path: "test-results/m3-emergency-error.png",
    fullPage: true,
  });
  await page.unroute("**/api/v1/demo/scenarios/D05");
  await page.getByRole("button", { name: "触发模拟火灾 D05" }).click();
  await expect(page.getByTestId("emergency-result")).toHaveAttribute(
    "data-outcome",
    "reachable",
  );
});
