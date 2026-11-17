import { expect, type APIRequestContext, type Page } from "@playwright/test";

export const PASSWORD = process.env.E2E_PASSWORD ?? "";

export async function login(page: Page, email = "engineer@urbanbank.demo") {
  if (!PASSWORD) throw new Error("Set E2E_PASSWORD to the stack's DEMO_USER_PASSWORD");
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("link", { name: "Overview" })).toBeVisible();
}

/** Picks a healthy simulated server with no active fault, via the API, so runs don't collide. */
export async function pickHealthyServer(request: APIRequestContext, role = "core-banking") {
  const login = await request.post("/api/v1/auth/login", { data: { email: "engineer@urbanbank.demo", password: PASSWORD } });
  const token = (await login.json()).access_token as string;
  const headers = { Authorization: `Bearer ${token}` };
  const servers = await (await request.get(`/api/v1/servers?status=healthy&role=${role}&page_size=50`, { headers })).json();
  const faults = await (await request.get("/api/v1/simulation/faults?status=active&page_size=200", { headers })).json();
  const open = await (await request.get("/api/v1/incidents?open_only=true&page_size=200", { headers })).json();
  const busy = new Set([
    ...faults.items.map((f: { server_id: number }) => f.server_id),
    ...open.items.map((i: { server_id: number }) => i.server_id),
  ]);
  const server = servers.items.find((s: { id: number }) => !busy.has(s.id));
  if (!server) throw new Error("No healthy server available for the test");
  return server as { id: number; hostname: string; branch_id: number };
}

export async function injectFromLab(page: Page, server: { id: number; hostname: string }, scenario: string, behaviour: string) {
  await page.goto(`/simulation?server=${server.id}`);
  await expect(page.getByLabel("Server")).toHaveValue(String(server.id));
  await page.getByRole("radio", { name: new RegExp(scenario, "i") }).click();
  await page.getByRole("radio", { name: behaviour, exact: true }).click();
  await page.getByRole("button", { name: "Inject fault" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Inject fault" }).click();
  // Wait for detection: the live-run panel links to the incident once it opens.
  await expect(page.getByRole("link", { name: /Investigate & recover/ })).toBeVisible({ timeout: 30_000 });
}
