import { spawnSync } from "node:child_process";
import { writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { createRequire } from "node:module";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const frontend = resolve(root, "frontend");
const frontendRequire = createRequire(resolve(frontend, "package.json"));
const { loadEnv, build } = await import(
  pathToFileURL(frontendRequire.resolve("vite")).href
);
const publicEnv = loadEnv("production", root, "VITE_");
for (const key of Object.keys(publicEnv)) {
  if (key !== "VITE_API_BASE_URL")
    throw new Error("Unsupported public build variable: " + key);
}
let url;
try {
  url = new URL(publicEnv.VITE_API_BASE_URL || "");
} catch {
  throw new Error(
    "VITE_API_BASE_URL must be the public HTTPS Render service origin",
  );
}
if (
  url.protocol !== "https:" ||
  !/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.onrender\.com$/.test(url.hostname) ||
  url.username ||
  url.password ||
  url.search ||
  url.hash ||
  url.port ||
  url.pathname !== "/"
) {
  throw new Error(
    "VITE_API_BASE_URL must be the public HTTPS Render service origin without credentials, path or port",
  );
}
const check = spawnSync(
  process.execPath,
  [
    frontendRequire.resolve("typescript/bin/tsc"),
    "--noEmit",
    "--project",
    resolve(frontend, "tsconfig.json"),
  ],
  { cwd: root, stdio: "inherit" },
);
if (check.status !== 0) process.exit(check.status || 1);
process.env.VITE_API_BASE_URL = url.origin;
await build({ root: frontend, mode: "production", envDir: root });
const policy = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "connect-src 'self' " + url.origin,
  "worker-src 'self' blob:",
  "object-src 'none'",
  "base-uri 'self'",
  "frame-ancestors 'none'",
].join("; ");
await writeFile(
  resolve(frontend, "dist/_headers"),
  "/*\n  Content-Security-Policy: " +
    policy +
    "\n  Referrer-Policy: no-referrer\n  X-Content-Type-Options: nosniff" +
    "\n  X-Frame-Options: DENY\n  Permissions-Policy: camera=(), microphone=(), geolocation=()\n",
);
console.log(
  "Pages static build ready; SPA fallback retained; no Functions or proxy.",
);
