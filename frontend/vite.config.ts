/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// API runs on $PORT (team.py port); Vite dev on $PORT+1000 with /api proxied to it.
const apiPort = Number(process.env.PORT ?? 3001);

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    port: apiPort + 1000,
    strictPort: true,
    proxy: { "/api": `http://127.0.0.1:${apiPort}` },
  },
  build: { outDir: "dist", sourcemap: false },
  test: { globals: true, environment: "jsdom", include: ["src/**/*.test.{ts,tsx}"] },
});
