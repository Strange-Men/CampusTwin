import assert from "node:assert/strict";
import { execFile, spawn } from "node:child_process";
import { mkdir, rm, writeFile } from "node:fs/promises";
import { createConnection } from "node:net";
import { delimiter, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const execute = promisify(execFile);
const python = resolve(
  root,
  "backend/.venv",
  process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
);
const pnpm = process.env.PNPM_BIN || "pnpm";
const base = {
  ...process.env,
  PATH: dirname(process.execPath) + delimiter + process.env.PATH,
  PYTHONUTF8: "1",
};
delete base.RENDER;
const apiOrigin = "http://127.0.0.1:8000";
const pageOrigin = "http://localhost:5173";
const report = resolve(root, ".runtime/cross-origin.json");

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
async function reachable(url, timeout = 180_000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(5_000) });
      if (response.ok) return;
    } catch {
      /* keep waiting for the owned service to become ready */
    }
    await new Promise((resolveWait) => setTimeout(resolveWait, 1_000));
  }
  throw new Error("Service did not become ready: " + url);
}
function launch(command, args, env) {
  const child = spawn(command, args, {
    cwd: root,
    env,
    stdio: ["ignore", "pipe", "pipe"],
    windowsHide: true,
    shell: process.platform === "win32",
  });
  child.stdout.on("data", (chunk) => process.stdout.write(chunk));
  child.stderr.on("data", (chunk) => process.stderr.write(chunk));
  return child;
}
async function terminate(child) {
  if (!child || child.exitCode !== null) return;
  if (process.platform === "win32") {
    await execute("taskkill", ["/pid", String(child.pid), "/T", "/F"], {
      windowsHide: true,
    }).catch(() => {});
    return;
  }
  child.kill("SIGTERM");
}

assert.equal(
  process.versions.node,
  "22.22.0",
  "Use the frozen Node 22.22.0 runtime",
);
assert(
  !(await listening(8000)) && !(await listening(5173)),
  "Cross-origin verification requires unused ports 8000/5173",
);
await mkdir(resolve(root, ".runtime"), { recursive: true });
await rm(resolve(root, ".runtime/e2e.db"), { force: true });
let api;
let preview;
let exitCode = 0;
try {
  console.log("+ building production frontend with the explicit API origin");
  await execute(pnpm, ["--filter", "frontend", "build"], {
    cwd: root,
    env: { ...base, VITE_API_BASE_URL: apiOrigin },
    windowsHide: true,
    shell: process.platform === "win32",
    maxBuffer: 20_000_000,
  });
  api = launch(
    python,
    ["-X", "utf8", "scripts/manage.py", "serve-api", "--test"],
    base,
  );
  await reachable(apiOrigin + "/api/v1/health");
  preview = launch(pnpm, ["--filter", "frontend", "preview"], base);
  await reachable(pageOrigin + "/overview");
  const test = await execute(
    process.execPath,
    [
      "node_modules/@playwright/test/cli.js",
      "test",
      "--config",
      "playwright.cross.config.ts",
    ],
    { cwd: root, env: base, windowsHide: true, maxBuffer: 20_000_000 },
  )
    .then((result) => {
      process.stdout.write(result.stdout);
      process.stderr.write(result.stderr);
      return 0;
    })
    .catch((error) => {
      process.stdout.write(error.stdout || "");
      process.stderr.write(error.stderr || "");
      return error.code || 1;
    });
  exitCode = test;
} finally {
  await terminate(preview);
  await terminate(api);
  await rm(resolve(root, ".runtime/e2e.db"), { force: true });
}
const result = {
  crossOrigin: exitCode === 0,
  pageOrigin,
  apiOrigin,
  directBrowserToApi: true,
  exitCode,
};
await writeFile(report, JSON.stringify(result, null, 2) + "\n");
console.log(JSON.stringify(result));
process.exit(exitCode);
