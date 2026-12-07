/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Development: the browser talks to Vite only; /api is proxied to uvicorn (UI-001 §8, item 7).
const apiTarget = process.env.HOMEDESIGN_API_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: Number(process.env.HOMEDESIGN_UI_PORT ?? 5173),
    strictPort: true,
    // A proposal request is synchronous and can take up to 60 s (D095; API-002 §16): the proxy's timeouts are set
    // explicitly, above that, rather than left to a library default (UI-005 §11).
    proxy: { "/api": { target: apiTarget, changeOrigin: false, timeout: 120_000, proxyTimeout: 120_000 } },
  },
  test: {
    environment: "jsdom",
    include: ["tests/**/*.test.{ts,tsx}"],
    setupFiles: ["tests/setup.ts"],
  },
});
