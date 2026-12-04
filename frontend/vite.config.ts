import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

export default defineConfig(({ mode }) => {
  const envDir = fileURLToPath(new URL("..", import.meta.url));
  const env = loadEnv(mode, envDir, "");
  return {
    envDir,
    plugins: [react()],
    server: {
      proxy: {
        "/api": {
          target: env.API_PROXY_TARGET || "http://127.0.0.1:8000",
          changeOrigin: true,
        },
      },
    },
    preview: {
      proxy: {
        "/api": {
          target: env.API_PROXY_TARGET || "http://127.0.0.1:8000",
          changeOrigin: true,
        },
      },
    },
    build: {
      rollupOptions: {
        output: {
          manualChunks(id) {
            if (id.includes("/three/build/three.core")) return "three-core";
            if (id.includes("/three/build/three.module"))
              return "three-renderer";
            if (id.includes("/three/")) return "three-controls";
            if (
              id.includes("/@react-three/") ||
              id.includes("/react-reconciler/")
            )
              return "three-react";
            if (id.includes("/echarts/")) return "charts";
            if (id.includes("/zrender/")) return "chart-renderer";
            if (
              ["/react/", "/react-dom/", "/scheduler/"].some((name) =>
                id.includes(name),
              )
            )
              return "react-runtime";
          },
        },
      },
    },
    test: { environment: "node", include: ["src/**/*.test.ts"] },
  };
});
