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

test("D03 hourly energy is linked to selection, trends, anomaly and recovery", async ({
  page,
  request,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.goto("/energy");
  await page.getByTestId("building-bld-library").click();
  await expect(page.getByTestId("energy-results")).toHaveAttribute(
    "data-building-id",
    "bld-library",
  );
  const baseline = (
    await (await request.get("/api/v1/energy?building_id=bld-library")).json()
  ).data;
  await expect(page.getByTestId("energy-electricity")).toContainText(
    baseline.electricity_kwh.toLocaleString("zh-CN", {
      maximumFractionDigits: 2,
    }),
  );
  await page.getByRole("button", { name: "模拟能耗异常 D03" }).click();
  await expect(page.getByTestId("energy-anomaly-count")).toHaveText("1");
  await expect(
    page.getByRole("img", { name: "水电小时用量趋势：电量kWh，用水m³" }),
  ).toBeVisible();
  await expect(page.getByTestId("building-detail")).toContainText("预警");
  const anomalous = (
    await (await request.get("/api/v1/energy?building_id=bld-library")).json()
  ).data;
  expect(anomalous.anomalies[0].ratio).toBe(2);
  expect(anomalous.anomalies[0].unit).toBe("kWh");
  expect(
    (await (await request.get("/api/v1/alerts?status=active")).json()).data[0]
      .rule_code,
  ).toBe("energy_electricity");
  await page.screenshot({ path: "test-results/m2-energy.png", fullPage: true });
  const next = page.waitForResponse(
    (r) =>
      r.url().includes("/api/v1/energy?") && r.request().method() === "GET",
  );
  await page
    .locator(".ant-select")
    .filter({ has: page.getByRole("combobox", { name: "能耗时间范围" }) })
    .click();
  await page.getByRole("option", { name: "最近 6 小时", exact: true }).click();
  expect((await (await next).json()).data.points).toHaveLength(6);
  await page.getByRole("button", { name: "恢复图书馆能耗" }).click();
  await expect(page.getByTestId("building-detail")).toContainText("正常");
  await expect(page.getByTestId("energy-anomaly-count")).toHaveText("1");
  expect(
    (await (await request.get("/api/v1/alerts?status=active")).json()).data[0]
      .condition_active,
  ).toBe(false);
  expect(errors).toEqual([]);
});

test("D04 device faults and archive quality share building and alert state", async ({
  page,
  request,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.goto("/devices");
  await page.getByRole("button", { name: "模拟设备故障 D04" }).click();
  await expect(
    page.getByRole("cell", { name: "故障", exact: true }),
  ).toHaveCount(2);
  await expect(page.getByTestId("building-detail")).toContainText("严重");
  const row = page
    .getByRole("row")
    .filter({ hasText: "dev-library-temperature" });
  await row.getByRole("button", { name: "设备详情" }).click();
  const detail = page.getByTestId("device-detail");
  await expect(detail).toHaveAttribute(
    "data-object-id",
    "dev-library-temperature",
  );
  await expect(
    detail.getByText(
      "温度异常：检查散热、通风与传感器校准，复核现场温度后安排维护",
    ),
  ).toBeVisible();
  expect(
    (
      await request.post("/api/v1/telemetry", {
        data: {
          source: "simulator",
          object_id: "dev-library-temperature",
          metric: "temperature",
          value: 20,
          unit: "degC",
          timestamp: "2026-12-02T00:10:00Z",
          quality: "bad",
        },
      })
    ).ok(),
  ).toBeTruthy();
  await expect(detail.getByText("无效", { exact: true })).toBeVisible({
    timeout: 10000,
  });
  const device = (
    await (await request.get("/api/v1/devices/dev-library-temperature")).json()
  ).data;
  expect(device.device.value).toBe(85);
  expect(device.device.status).toBe("fault");
  expect(device.samples[0].quality).toBe("bad");
  await page.screenshot({
    path: "test-results/m2-device-detail.png",
    fullPage: true,
  });
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog", { name: "设备数字档案" })).toHaveCount(
    0,
  );
  await page.getByRole("button", { name: "恢复图书馆设备" }).click();
  await expect(
    page.getByRole("cell", { name: "故障", exact: true }),
  ).toHaveCount(0);
  await expect(page.getByTestId("building-detail")).toContainText("正常");
  expect(
    (await (await request.get("/api/v1/alerts?status=active")).json()).data,
  ).toHaveLength(2);
  await page.screenshot({
    path: "test-results/m2-devices.png",
    fullPage: true,
  });
  expect(
    (
      await request.post("/api/v1/telemetry", {
        data: {
          source: "simulator",
          object_id: "dev-library-temperature",
          metric: "temperature",
          value: 74.95,
          unit: "degC",
          timestamp: "2026-12-02T00:03:00Z",
          quality: "good",
        },
      })
    ).ok(),
  ).toBeTruthy();
  await expect(row.getByText("74.95", { exact: true })).toBeVisible({
    timeout: 10000,
  });
  await expect(
    row.getByRole("cell", { name: "正常", exact: true }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});

test("energy API failure is visible and never replaced with fabricated charts", async ({
  page,
}) => {
  await page.route("**/api/v1/energy?**", (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "DATABASE_UNAVAILABLE", message: "能耗服务暂不可用" },
        request_id: "energy-failure",
      }),
    }),
  );
  await page.goto("/energy");
  await expect(page.getByRole("alert")).toContainText("能耗服务暂不可用");
  await expect(page.getByTestId("energy-results")).toHaveCount(0);
  await page.screenshot({
    path: "test-results/m2-energy-error.png",
    fullPage: true,
  });
  await page.unroute("**/api/v1/energy?**");
  await page
    .locator(".ant-select")
    .filter({ has: page.getByRole("combobox", { name: "能耗时间范围" }) })
    .click();
  await page.getByRole("option", { name: "最近 6 小时", exact: true }).click();
  await expect(page.getByTestId("energy-results")).toBeVisible();
});
