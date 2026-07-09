import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { "@": path.resolve(import.meta.dirname, "./src") },
  },
  server: {
    port: 5180,
    // 开发模式下禁用静态资源缓存，避免代码更新后浏览器仍加载旧 chunk
    headers: {
      "cache-control": "no-store, must-revalidate",
    },
    proxy: {
      "/api": {
        target: `http://${process.env.BACKEND_HOST ?? "localhost"}:${process.env.BACKEND_PORT ?? 8765}`,
        changeOrigin: true,
        // SSE 流式需要禁用缓冲、避免代理超时
        configure: (proxy) => {
          proxy.on("proxyRes", (proxyRes) => {
            proxyRes.headers["cache-control"] = "no-cache";
            proxyRes.headers["x-accel-buffering"] = "no";
          });
        },
        timeout: 0,
        proxyTimeout: 0,
      },
      "/health": {
        target: `http://${process.env.BACKEND_HOST ?? "localhost"}:${process.env.BACKEND_PORT ?? 8765}`,
        changeOrigin: true,
      },
    },
  },
});
