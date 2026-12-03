import { defineConfig } from "@playwright/test";

// Local cross-origin integration: static production build on http://localhost:5173 calls the
// API directly on http://127.0.0.1:8000. Servers are started by scripts/verify-cross-origin.mjs.
export default defineConfig({
  testDir: "./tests/cross",
  testMatch: "**/*.cross.ts",
  workers: 1,
  timeout: 120_000,
  use: {
    baseURL: "http://localhost:5173",
    viewport: { width: 1440, height: 1080 },
    screenshot: "only-on-failure",
    trace: "off",
    launchOptions: {
      args: [
        "--use-gl=angle",
        "--use-angle=swiftshader",
        "--enable-unsafe-swiftshader",
      ],
    },
  },
});
