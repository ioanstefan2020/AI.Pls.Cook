import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./specs",
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:4005",
    headless: true,
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: {
    command:
      "sh -c '[ -d node_modules ] || npm ci --no-audit --no-fund; exec npm run dev'",
    cwd: "../../frontend",
    url: "http://127.0.0.1:4005",
    reuseExistingServer: !process.env.CI,
    env: {
      PORT: "3005",
    },
    timeout: 60_000,
  },
});
