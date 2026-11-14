import { defineConfig, devices } from "@playwright/test";
import { execSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "../..");

let defaultPort = "3004";
try {
  defaultPort = execSync("python3 tools/team.py port", { cwd: repoRoot, encoding: "utf-8" }).trim();
} catch {
  // fallback to 3004
}

const port = process.env.PORT || defaultPort;
const baseURL = process.env.E2E_BASE_URL || `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./specs",
  testMatch: process.env.E2E_SPEC || "round2_real_demo.spec.ts",
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: "list",
  use: {
    baseURL,
    headless: true,
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: process.env.E2E_NO_SERVER
    ? undefined
    : {
        command: "make -C ../.. demo",
        url: `${baseURL}/api/health`,
        reuseExistingServer: true,
        env: {
          ...process.env,
          PORT: port,
        },
        timeout: 120_000,
      },
});
