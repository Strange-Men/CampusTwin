import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { access, mkdir, writeFile } from "node:fs/promises";
import { createConnection } from "node:net";
import { delimiter, dirname, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { randomUUID } from "node:crypto";
import { chromium, expect } from "@playwright/test";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const execute = promisify(execFile);
const python = resolve(
  root,
  "backend/.venv",
  process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
);
const database = resolve(root, ".runtime/runtime-" + randomUUID() + ".db");
const environment = {
  ...process.env,
  PATH: dirname(process.execPath) + delimiter + process.env.PATH,
  PYTHONUTF8: "1",
  CAMPUS_DATABASE_URL: "sqlite:///" + database.split(sep).join("/"),
  CAMPUS_DEMO_SEED: "25",
  CAMPUS_MIGRATION_DATABASE_URL: "sqlite:///" + database.split(sep).join("/"),
  CAMPUS_DEPLOYMENT: "local",
  CAMPUS_CORS_ORIGINS: '["http://localhost:5173","http://127.0.0.1:5173"]',
  CAMPUS_ADMIN_USERNAME: "demo-admin",
  CAMPUS_ADMIN_PASSWORD: "TEST_ONLY_CAMPUS_ADMIN_PASSWORD_12345",
  CAMPUS_SESSION_SECRET: "TEST_ONLY_CAMPUS_SESSION_SECRET_1234567890",
  CAMPUS_LOGIN_LIMIT: "10000",
  CAMPUS_WRITE_LIMIT: "10000",
  CAMPUS_RESET_LIMIT: "10000",
  CAMPUS_READ_LIMIT: "10000",
  VITE_API_BASE_URL: "",
  API_PROXY_TARGET: "http://127.0.0.1:8000",
};
delete environment.RENDER;
let adminToken = "";
async function manage(command) {
  console.log("+ manage", command);
  const result = await execute(
    python,
    ["-X", "utf8", "scripts/manage.py", command],
    {
      cwd: root,
      env: environment,
      windowsHide: true,
      timeout: 120000,
      maxBuffer: 4000000,
    },
  );
  process.stdout.write(result.stdout);
  process.stderr.write(result.stderr);
}
async function listening(port) {
  return new Promise((resolveCheck) => {
    const socket = createConnection({ host: "127.0.0.1", port });
    socket.setTimeout(500);
    socket.once("connect", () => {
      socket.destroy();
      resolveCheck(true);
    });
    socket.once("error", () => resolveCheck(false));
    socket.once("timeout", () => {
      socket.destroy();
      resolveCheck(false);
    });
  });
}
async function api(path, data) {
  const response = await fetch(
    "http://127.0.0.1:5173/api/v1" + path,
    data
      ? {
          signal: AbortSignal.timeout(15000),
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            ...(adminToken ? { Authorization: "Bearer " + adminToken } : {}),
            ...(path === "/simulator/actions" && data.action === "reset"
              ? { "X-Campus-Confirm": "reset" }
              : {}),
          },
          body: JSON.stringify(data),
        }
      : { signal: AbortSignal.timeout(15000) },
  );
  const body = await response.json();
  assert(response.ok, JSON.stringify(body));
  return body.data;
}
await mkdir(resolve(root, ".runtime"), { recursive: true });
assert.equal(
  process.versions.node,
  "22.22.0",
  "Use the frozen Node 22.22.0 runtime",
);
assert(
  !(await listening(8000)) && !(await listening(5173)),
  "Verification requires unused ports 8000/5173",
);
assert(
  !(await access(resolve(root, ".runtime/processes.json")).then(
    () => true,
    () => false,
  )),
  "Existing managed services must be stopped first",
);
let owned = false,
  browser,
  page;
const report = {
  version: "0.7.0",
  source: "simulator",
  database: relative(root, database),
  nativeStart: false,
  apiRestart: false,
  sseRecovery: false,
  pagePreserved: false,
  persistence: false,
  reset: false,
  nativeStop: false,
};
try {
  owned = true;
  await manage("start");
  const denied = await fetch("http://127.0.0.1:5173/api/v1/simulator/actions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ operation_id: randomUUID(), action: "step" }),
  });
  assert.equal(denied.status, 401);
  const session = await api("/auth/login", {
    username: environment.CAMPUS_ADMIN_USERNAME,
    password: environment.CAMPUS_ADMIN_PASSWORD,
  });
  adminToken = session.token;
  report.accessControl = true;
  const baseline = await api("/snapshot");
  assert.equal(baseline.buildings.length, 6);
  assert.equal(baseline.devices.length, 12);
  assert.equal(baseline.simulator.paused, true);
  report.nativeStart = true;
  const durations = [];
  for (let i = 0; i < 40; i++) {
    const started = performance.now();
    await api("/snapshot");
    durations.push(performance.now() - started);
  }
  durations.sort((a, b) => a - b);
  report.snapshotTiming = {
    requests: 40,
    mode: "serial loopback; demo seed25; not a production load test",
    p50Ms: Number(durations[19].toFixed(2)),
    p95Ms: Number(durations[37].toFixed(2)),
  };
  browser = await chromium.launch({
    headless: true,
    args: [
      "--use-gl=angle",
      "--use-angle=swiftshader",
      "--enable-unsafe-swiftshader",
    ],
  });
  page = await browser.newPage({
    viewport: { width: 1920, height: 1080 },
  });
  await page.addInitScript(
    (session) =>
      sessionStorage.setItem(
        "campustwin-admin-session",
        JSON.stringify(session),
      ),
    session,
  );
  await page.goto("http://127.0.0.1:5173/safety");
  await expect(page.getByText("SSE 已连接", { exact: true })).toBeVisible({
    timeout: 15000,
  });
  await page.getByTestId("building-bld-library").click();
  await page.getByRole("button", { name: "模拟人流超限 D02" }).click();
  await expect(page.getByTestId("detail-occupancy")).toHaveText("960 人");
  const before = await api("/snapshot"),
    origin = await page.evaluate(() => performance.timeOrigin);
  await manage("stop-api");
  await expect(page.getByText("轮询降级 · 5s", { exact: true })).toBeVisible({
    timeout: 15000,
  });
  await expect(page.getByText("数据服务暂不可用", { exact: true })).toBeVisible(
    { timeout: 15000 },
  );
  await expect(page.getByTestId("detail-occupancy")).toHaveText("960 人");
  await page.screenshot({
    path: resolve(root, ".runtime/runtime-api-down.png"),
    fullPage: true,
  });
  await manage("restart-api");
  report.apiRestart = true;
  await expect(page.getByText("SSE 已连接", { exact: true })).toBeVisible({
    timeout: 20000,
  });
  assert.equal(await page.evaluate(() => performance.timeOrigin), origin);
  report.pagePreserved = true;
  const after = await api("/snapshot");
  assert.equal(after.simulator.clock, before.simulator.clock);
  assert.deepEqual(
    after.alerts.map((a) => a.id),
    before.alerts.map((a) => a.id),
  );
  assert.equal(
    after.buildings.find((b) => b.id === "bld-library").occupancy,
    960,
  );
  report.persistence = true;
  await api("/demo/scenarios/D02", {
    operation_id: randomUUID(),
    mode: "recover",
  });
  await expect(page.getByTestId("detail-occupancy")).toHaveText(
    baseline.buildings.find((b) => b.id === "bld-library").occupancy + " 人",
    { timeout: 10000 },
  );
  report.sseRecovery = true;
  await api("/simulator/actions", {
    operation_id: randomUUID(),
    action: "reset",
  });
  const reset = await api("/snapshot");
  assert.equal(reset.alerts.length, 0);
  assert.equal(reset.emergencies.length, 0);
  assert.equal(reset.simulator.step_index, 0);
  report.reset = true;
  await expect(
    page.getByText("当前筛选范围内无告警", { exact: true }),
  ).toBeVisible({ timeout: 10000 });
  await page.screenshot({
    path: resolve(root, ".runtime/runtime-recovered.png"),
    fullPage: true,
  });
} catch (error) {
  report.failure = String(error);
  if (page)
    await page.screenshot({
      path: resolve(root, ".runtime/runtime-failed.png"),
      fullPage: true,
    });
  throw error;
} finally {
  if (browser) await browser.close();
  if (owned) {
    await manage("stop");
    report.nativeStop = !(await listening(8000)) && !(await listening(5173));
  }
  await writeFile(
    resolve(root, ".runtime/verify-runtime.json"),
    JSON.stringify(report, null, 2) + String.fromCharCode(10),
  );
}
assert(
  report.nativeStart &&
    report.apiRestart &&
    report.sseRecovery &&
    report.pagePreserved &&
    report.persistence &&
    report.reset &&
    report.nativeStop,
);
console.log(
  "RUNTIME VERIFIED: owned start/stop, API restart, same-page SSE recovery, persistence and reset",
  JSON.stringify(report.snapshotTiming),
);
