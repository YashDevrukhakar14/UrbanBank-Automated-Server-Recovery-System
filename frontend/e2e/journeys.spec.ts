import { expect, test } from "@playwright/test";
import { injectFromLab, login, pickHealthyServer } from "./helpers";

test.describe("Scenario 1 — healthy infrastructure", () => {
  test("dashboard, branches and server metrics load from live data", async ({ page }) => {
    await login(page, "observer@urbanbank.demo");
    await expect(page.getByText(/Network status/i)).toBeVisible();
    await expect(page.getByText(/monitor running/i)).toBeVisible();

    await page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "Branches" }).click();
    await expect(page.getByRole("heading", { name: "Branch directory" })).toBeVisible();
    await expect(page.locator("tbody tr")).toHaveCount(12);

    await page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "Infrastructure" }).click();
    await page.locator("tbody tr").first().click();
    await expect(page.getByText("Resource utilisation")).toBeVisible();
    await expect(page.getByText(/Simulated agent · raw samples/)).toBeVisible();
    await expect(page.locator(".recharts-line").first()).toBeVisible();
  });
});

test.describe("Scenario 2 — server failure, detection and verified recovery", () => {
  test("inject service failure, detect, investigate, recover, verify", async ({ page, request }) => {
    const server = await pickHealthyServer(request);
    await login(page);
    await injectFromLab(page, server, "Application service unavailable", "Recoverable");

    await page.getByRole("link", { name: /Investigate & recover/ }).click();
    await expect(page.getByRole("heading", { name: new RegExp(server.hostname) })).toBeVisible();
    await expect(page.getByText("Service unavailable").first()).toBeVisible();

    await page.getByRole("button", { name: "Acknowledge" }).click();
    await expect(page.getByText("Incident acknowledged")).toBeVisible();

    await page.getByRole("button", { name: "Run recovery" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Execute" }).click();

    await expect(page.getByText(/Post-recovery verification passed all \d+ enabled rules/)).toBeVisible({ timeout: 45_000 });
    await expect(page.getByText("Verification passed", { exact: true })).toBeVisible();
    await expect(page.getByText("Resolved", { exact: true }).first()).toBeVisible();

    await page.goto(`/infrastructure/${server.id}`);
    await expect(page.getByText("Healthy").first()).toBeVisible({ timeout: 20_000 });
  });
});

test.describe("Scenario 3 — failed recovery", () => {
  test("unrecoverable fault retries, escalates and stays unresolved", async ({ page, request }) => {
    const server = await pickHealthyServer(request, "database");
    await login(page);
    await injectFromLab(page, server, "Application service unavailable", "Unrecoverable");
    await page.getByRole("link", { name: /Investigate & recover/ }).click();

    await page.getByRole("button", { name: "Run recovery" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Execute" }).click();

    await expect(page.getByText(/Automated recovery exhausted its retries/)).toBeVisible({ timeout: 60_000 });
    await expect(page.getByText(/attempt 3 · retry/)).toBeVisible();
    await expect(page.getByText("Verification failed").first()).toBeVisible();
    await expect(page.getByText("Investigating", { exact: true }).first()).toBeVisible();
    await expect(page.getByText("Resolved by runbook")).toHaveCount(0);

    // Clean up so the server returns to health for later runs.
    await page.goto("/simulation");
    const row = page.locator("tr", { hasText: server.hostname });
    await row.getByRole("button", { name: "Clear" }).click();
    await expect(row).toHaveCount(0);
  });
});
