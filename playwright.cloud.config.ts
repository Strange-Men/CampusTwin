import { defineConfig } from "@playwright/test";

// Real cloud acceptance only (Cloudflare Pages -> Render HTTPS). Secrets must come from the
// process environment; traces, video and storage state stay off so credentials are never saved.
export default defineConfig({
  testDir: "./tests/cloud",
  testMatch: "**/*.cloud.ts",
  workers: 1,
  timeout: 20 * 60 * 1000,
  retries: 0,
  outputDir: ".runtime/cloud-results",
  reporter: [["list"], ["json", { outputFile: ".runtime/cloud-report.json" }]],
  use: {
    baseURL: process.env.CAMPUS_CLOUD_PAGE_URL,
    viewport: { width: 1920, height: 1080 },
    screenshot: "off",
    trace: "off",
    video: "off",
    storageState: undefined,
    launchOptions: {
      args: [
        "--use-gl=angle",
        "--use-angle=swiftshader",
        "--enable-unsafe-swiftshader",
      ],
    },
  },
});
