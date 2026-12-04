import { expect, test } from "@playwright/test";

const username = process.env.CAMPUS_E2E_ADMIN_USERNAME || "demo-admin";
const password =
  process.env.CAMPUS_E2E_ADMIN_PASSWORD ||
  "TEST_ONLY_CAMPUS_ADMIN_PASSWORD_12345";

test("production build on a separate origin reads, logs in and writes over HTTPS-compatible CORS", async ({
  page,
}) => {
  const apiRequests: string[] = [];
  page.on("request", (request) => {
    if (request.url().startsWith("http://127.0.0.1:8000/api/v1/"))
      apiRequests.push(
        request.method() + " " + new URL(request.url()).pathname,
      );
  });
  await page.goto("/overview");
  await expect(page.getByText("模拟数据", { exact: true })).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByText("SSE 已连接", { exact: true })).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByText("访客只读", { exact: true })).toBeVisible();
  await page.goto("/safety");
  await expect(
    page.getByRole("button", { name: "模拟人流超限 D02" }),
  ).toBeDisabled();

  await page.getByRole("button", { name: "管理员登录" }).click();
  await page.getByLabel("管理员账号").fill(username);
  await page.getByLabel("管理员密码").fill(password);
  await page.locator('.admin-login-form button[type="submit"]').click();
  await expect(page.getByText("演示管理员", { exact: true })).toBeVisible({
    timeout: 15_000,
  });
  const trigger = page.getByRole("button", { name: "模拟人流超限 D02" });
  await expect(trigger).toBeEnabled();
  await trigger.click();
  await expect(page.getByText("查看 / 处置").first()).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByText("严重", { exact: true }).first()).toBeVisible();
  expect(
    apiRequests.some((entry) => entry.startsWith("POST /api/v1/auth/login")),
  ).toBe(true);
  expect(
    apiRequests.some((entry) =>
      entry.startsWith("POST /api/v1/demo/scenarios/D02"),
    ),
  ).toBe(true);

  await page.getByRole("button", { name: "退出管理员" }).click();
  await expect(page.getByText("访客只读", { exact: true })).toBeVisible();
  await expect(trigger).toBeDisabled();
});
