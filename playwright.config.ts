import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 45000,
  use: {
    channel: process.env.PLAYWRIGHT_CHANNEL,
    baseURL: "http://127.0.0.1:5173",
    viewport: { width: 1440, height: 1080 },
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    launchOptions: {
      args: [
        "--use-gl=angle",
        "--use-angle=swiftshader",
        "--enable-unsafe-swiftshader",
      ],
    },
  },
  webServer: [
    {
      command: "python scripts/manage.py serve-api --test",
      url: "http://127.0.0.1:8000/api/v1/health",
      reuseExistingServer: false,
      timeout: 120000,
    },
    {
      command: "pnpm --filter frontend dev",
      env: { VITE_API_BASE_URL: "", API_PROXY_TARGET: "http://127.0.0.1:8000" },
      url: "http://127.0.0.1:5173",
      reuseExistingServer: false,
      timeout: 120000,
    },
  ],
});
