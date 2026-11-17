import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests run against a running stack (docker compose or local dev).
 *   E2E_BASE_URL   default http://localhost:8080 (compose); use http://localhost:5173 for `npm run dev`
 *   E2E_PASSWORD   the DEMO_USER_PASSWORD the stack was seeded with (required)
 *   PW_CHANNEL     optional browser channel, e.g. "msedge" or "chrome" to use an installed browser
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"], ["html", { open: "never" }], ["junit", { outputFile: "test-results/e2e-junit.xml" }]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8080",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    viewport: { width: 1440, height: 900 },
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 }, channel: process.env.PW_CHANNEL || undefined },
    },
  ],
});
