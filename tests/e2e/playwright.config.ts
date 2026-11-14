import { defineConfig, devices } from "@playwright/test";

const port = process.env.PORT || "3005";
const baseURL = process.env.E2E_BASE_URL || `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./specs",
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
