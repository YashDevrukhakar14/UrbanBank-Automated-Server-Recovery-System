import { describe, expect, it } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { makeUser, mockApi, renderApp } from "@/test/utils";
import type { IncidentDetail, Overview, Page, IncidentListItem } from "@/lib/types";

const unauth = { __status: 401, error: { code: "unauthenticated", message: "Authentication required" } };

const overview: Overview = {
  generated_at: "2026-11-17T12:00:00Z",
  overall_status: "outage",
  worker: { status: "running", last_cycle_at: "2026-11-17T12:00:00Z", age_seconds: 2 },
  servers: { total: 54, healthy: 53, degraded: 0, unavailable: 1 },
  branches: {
    total: 1, healthy: 0, degraded: 0, unavailable: 1,
    items: [{ id: 3, code: "PUN-SHV", name: "Shivajinagar", city: "Pune", state: "Maharashtra", region: "West", tier: "branch",
      status: "unavailable", servers_total: 4, servers_healthy: 3, servers_degraded: 0, servers_unavailable: 1, open_incidents: 1, availability_24h: 0.9991 }],
  },
  incidents: {
    open: 1, open_by_severity: { critical: 1 },
    items: [{ id: 17, reference: "INC-00017", title: "Server unreachable — heartbeat lost on pun-shv-core-01", severity: "critical",
      status: "detected", hostname: "pun-shv-core-01", branch_code: "PUN-SHV", detected_at: "2026-11-17T11:59:00Z", escalated: false }],
    trend_7d: [],
  },
  alerts_firing: 3,
  availability_24h: 0.99987,
  utilization: { cpu: 31.2, memory: 50.1, disk: 58.3, hottest: [] },
  events: [],
  recovery: [],
};

function incident(overrides: Partial<IncidentDetail> = {}): IncidentDetail {
  return {
    id: 17, reference: "INC-00017", title: "Primary service unavailable on pun-shv-core-01", description: "", category: "service_unavailable",
    severity: "critical", status: "detected", origin: "runtime",
    server: { id: 9, hostname: "pun-shv-core-01", role: "core-banking", ip_address: "10.23.1.10", status: "unavailable", agent_type: "simulated" },
    branch: { id: 3, code: "PUN-SHV", name: "Shivajinagar", city: "Pune" },
    onset_at: "2026-11-17T11:58:52Z", detected_at: "2026-11-17T11:59:00Z", acknowledged_at: null, resolved_at: null, closed_at: null,
    conditions_cleared_at: null, time_to_detect_seconds: 8, time_to_resolve_seconds: null, assignee: null, escalated: false,
    resolved_by_recovery: false, resolution_summary: null, trigger_snapshot: { alerts: [] }, fault: null, alerts: [], executions: [],
    runbooks: [
      { id: 1, key: "restart-service", name: "Restart application service", description: "Restarts it", steps: [{ action: "restart_service", label: "Restart primary application service" }], max_attempts: 3, min_role: "responder", allowed: true },
      { id: 2, key: "power-cycle", name: "Power-cycle server", description: "BMC", steps: [], max_attempts: 2, min_role: "engineer", allowed: false },
    ],
    allowed_transitions: ["acknowledged", "investigating", "recovery_in_progress", "resolved"],
    ...overrides,
  };
}

describe("authentication", () => {
  it("redirects anonymous users to the sign-in page", async () => {
    mockApi({ "GET /auth/me": unauth });
    renderApp("/incidents");
    expect(await screen.findByRole("heading", { name: /sign in to the console/i })).toBeInTheDocument();
  });

  it("shows the server's error message on failed login", async () => {
    mockApi({
      "GET /auth/me": unauth,
      "POST /auth/login": { __status: 401, error: { code: "unauthenticated", message: "Invalid email or password" } },
    });
    renderApp("/login");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Email"), "admin@urbanbank.demo");
    await user.type(screen.getByLabelText("Password"), "wrong");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password");
  });
});

describe("overview", () => {
  it("summarises live state from the API, not hardcoded values", async () => {
    mockApi({ "GET /auth/me": makeUser("observer"), "GET /dashboard/overview": overview, "GET /settings": { runtime: [], environment: { app_env: "test" } } });
    renderApp("/");
    expect(
      await screen.findByRole("heading", { name: /1 server unavailable · 1 critical incident open/i }, { timeout: 10000 }),
    ).toBeInTheDocument();
    expect(screen.getByText("99.987%")).toBeInTheDocument();
    expect(screen.getAllByText("INC-00017").length).toBeGreaterThan(0);
  });

  it("offers a retry when the API is unreachable", async () => {
    mockApi({ "GET /auth/me": makeUser("observer"), "GET /dashboard/overview": { __status: 503, error: { code: "x", message: "Database unavailable" } } });
    renderApp("/");
    expect(await screen.findByText("Database unavailable", {}, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /retry/i }).length).toBeGreaterThan(0);
  });
});

describe("incidents", () => {
  const page: Page<IncidentListItem> = {
    items: [{ id: 17, reference: "INC-00017", title: "CPU saturation on pun-shv-core-01", category: "cpu_saturation", severity: "high",
      status: "detected", server_id: 9, hostname: "pun-shv-core-01", branch_id: 3, branch_code: "PUN-SHV", branch_name: "Shivajinagar",
      detected_at: "2026-11-17T11:59:00Z", resolved_at: null, assignee_id: null, escalated: false, origin: "runtime", age_seconds: 60 }],
    meta: { page: 1, page_size: 25, total: 1, pages: 1 },
  };

  it("lists incidents and pushes filters to the API", async () => {
    const { calls } = mockApi({ "GET /auth/me": makeUser(), "GET /incidents": page, "GET /branches": [] });
    renderApp("/incidents");
    expect(await screen.findByText("CPU saturation on pun-shv-core-01")).toBeInTheDocument();
    const first = calls.find((c) => c.url.pathname.endsWith("/incidents"))!;
    expect(first.url.searchParams.get("open_only")).toBe("true");

    await userEvent.setup().selectOptions(screen.getByLabelText("Severity"), "critical");
    await waitFor(() =>
      expect(calls.some((c) => c.url.pathname.endsWith("/incidents") && c.url.searchParams.get("severity") === "critical")).toBe(true),
    );
  });

  it("hides operational actions from read-only observers", async () => {
    mockApi({ "GET /auth/me": makeUser("observer"), "GET /incidents/INC-00017": incident(), "GET /incidents/INC-00017/timeline": [], "GET /servers/9/metrics": { points: [] } });
    renderApp("/incidents/INC-00017");
    expect(await screen.findByText("Read-only access")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /run recovery/i })).not.toBeInTheDocument();
  });

  it("lets a responder queue an allowed runbook and blocks one above their role", async () => {
    const { calls } = mockApi({
      "GET /auth/me": makeUser("responder"),
      "GET /incidents/INC-00017": incident(),
      "GET /incidents/INC-00017/timeline": [{ id: 1, kind: "detected", message: "Detected by monitoring", actor: null, data: {}, created_at: "2026-11-17T11:59:00Z" }],
      "GET /servers/9/metrics": { points: [] },
      "GET /users/directory": [],
      "POST /incidents/17/recovery": { id: 41, runbook_id: 1, runbook_name: "Restart application service", status: "pending", attempt: 1, trigger: "manual", queued_at: "", started_at: null, finished_at: null, step_results: [], verification: {}, error: null },
    });
    renderApp("/incidents/INC-00017");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /run recovery/i }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("radio", { name: /power-cycle/i })).toBeDisabled();
    expect(within(dialog).getByText(/requires engineer role/i)).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: /execute/i }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.url.pathname.endsWith("/incidents/17/recovery"))).toBe(true));
    const post = calls.find((c) => c.method === "POST")!;
    expect(post.body).toEqual({ runbook_id: 1 });
    expect(screen.getByText("Detected by monitoring")).toBeInTheDocument();
  });

  it("shows escalation clearly when automated recovery is exhausted", async () => {
    mockApi({
      "GET /auth/me": makeUser("engineer"),
      "GET /incidents/INC-00017": incident({ status: "investigating", escalated: true }),
      "GET /incidents/INC-00017/timeline": [],
      "GET /servers/9/metrics": { points: [] },
      "GET /users/directory": [],
    });
    renderApp("/incidents/INC-00017");
    expect(await screen.findByText(/automated recovery exhausted its retries/i)).toBeInTheDocument();
  });
});

describe("failure lab", () => {
  it("is not available to roles without simulation permission", async () => {
    mockApi({ "GET /auth/me": makeUser("responder"), "GET /simulation/scenarios": [], "GET /branches": [], "GET /simulation/faults": { items: [], meta: { page: 1, page_size: 50, total: 0, pages: 1 } } });
    renderApp("/simulation");
    expect(await screen.findByText(/requires the infrastructure engineer or administrator role/i)).toBeInTheDocument();
  });
});
