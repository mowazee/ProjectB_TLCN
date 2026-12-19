/// <reference types="vitest/config" />
import { readFileSync } from "node:fs";
import { fileURLToPath, URL } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// DEV: Vite proxy /api -> FastAPI để SPA và API cùng origin (SDD mục 14, không cần CORS).
const apiTarget = process.env.VITE_DEV_API_TARGET ?? "http://127.0.0.1:8000";

// v0.25: phiên bản hiện ở màn hình đăng nhập và thanh bên. Bản phát hành: APP_VERSION = tag (vd. v0.25.0, workflow
// release truyền vào Docker build); chạy cục bộ: version trong package.json. Bỏ chữ "v" ở đầu.
const pkg = JSON.parse(readFileSync(new URL("./package.json", import.meta.url), "utf-8")) as { version: string };
const appVersion = (process.env.APP_VERSION || pkg.version).replace(/^v/, "");

export default defineConfig({
  plugins: [react()],
  define: { __APP_VERSION__: JSON.stringify(appVersion) },
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: {
    port: 5173,
    proxy: { "/api": { target: apiTarget, changeOrigin: false } },
  },
  // Demo cục bộ không có Nginx: `vite preview` phục vụ bản build + proxy /api (cùng origin như production)
  preview: {
    port: 8080,
    strictPort: true,
    proxy: { "/api": { target: apiTarget, changeOrigin: false } },
  },
  build: { outDir: "dist", sourcemap: true },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: { modules: { classNameStrategy: "non-scoped" } },
    // Báo cáo độ phủ (npm run test:coverage): text cho log CI, html + lcov làm minh chứng/SonarCloud
    coverage: {
      provider: "v8",
      reporter: ["text-summary", "html", "lcov"],
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/**/*.test.{ts,tsx}", "src/test/**", "src/shared/api/schema.d.ts", "src/main.tsx"],
    },
  },
});
