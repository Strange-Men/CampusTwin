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

test("Seed → database → API → interactive 3D object and SSE mapping", async ({
  page,
  request,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const response = await request.get("/api/v1/buildings/bld-library");
  expect(response.ok()).toBeTruthy();
  const library = (await response.json()).data;
  await page.goto("/overview");
  await expect(
    page.getByTestId("campus-canvas").locator("canvas"),
  ).toBeVisible();
  await expect(page.getByText("SSE 已连接")).toBeVisible();
  await page.screenshot({ path: "test-results/m0-campus.png", fullPage: true });
  await page.getByTestId("building-bld-library").click();
  await expect(page.getByTestId("building-detail")).toHaveAttribute(
    "data-object-id",
    library.id,
  );
  await expect(page.getByTestId("detail-occupancy")).toHaveText(
    `${library.occupancy} 人`,
  );
  // Verify a real WebGL context rather than accepting a fallback panel.
  await page.evaluate(() => {
    const canvas = document.querySelector<HTMLCanvasElement>(
      '[data-testid="campus-canvas"] canvas',
    );
    if (!canvas) throw new Error("WebGL canvas absent");
    if (!(canvas.getContext("webgl2") || canvas.getContext("webgl")))
      throw new Error("WebGL context absent");
  });
  // Clear by clicking empty space; then a center raycast must select the library mesh.
  const canvas = page.getByTestId("campus-canvas").locator("canvas");
  await expect(canvas).toHaveAttribute("data-camera-state", "idle");
  const box = (await canvas.boundingBox())!;
  await canvas.click({ position: { x: 15, y: 100 } });
  await expect(page.getByTestId("building-detail")).toHaveCount(0);
  await canvas.click({ position: { x: box.width / 2, y: box.height / 2 } });
  await expect(page.getByTestId("building-detail")).toHaveAttribute(
    "data-object-id",
    "bld-library",
  );
  const mutation = await request.post("/api/v1/telemetry", {
    data: {
      source: "simulator",
      object_id: library.id,
      metric: "occupancy",
      value: 377,
      unit: "person",
      timestamp: "2026-12-02T00:01:00Z",
      quality: "good",
    },
  });
  expect(mutation.ok()).toBeTruthy();
  await expect(page.getByTestId("detail-occupancy")).toHaveText("377 人", {
    timeout: 10000,
  });
  expect(
    (await (await request.get("/api/v1/buildings/bld-library")).json()).data
      .occupancy,
  ).toBe(377);
  await page.screenshot({
    path: "test-results/m0-overview.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: /安全预警/ }).click();
  await expect(
    page.getByRole("heading", { name: "统一告警与处置" }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});
