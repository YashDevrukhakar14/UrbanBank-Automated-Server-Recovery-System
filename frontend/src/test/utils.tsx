import type { ReactNode } from "react";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { vi } from "vitest";
import { AuthProvider } from "@/lib/auth";
import { TooltipProvider } from "@/components/ui/overlay";
import { AppRoutes } from "@/routes";
import type { User } from "@/lib/types";

export const ROLE_PERMS: Record<string, string[]> = {
  admin: ["alert_rules:manage", "incidents:manage", "recovery:execute", "runbooks:manage", "settings:manage", "simulation:run", "users:manage"],
  engineer: ["alert_rules:manage", "incidents:manage", "recovery:execute", "runbooks:manage", "simulation:run"],
  responder: ["incidents:manage", "recovery:execute"],
  observer: [],
};

export function makeUser(role: User["role"] = "responder"): User {
  return {
    id: 3,
    email: `${role}@urbanbank.demo`,
    full_name: "Neha Kulkarni",
    role,
    role_label: role,
    permissions: ROLE_PERMS[role],
    is_active: true,
    created_at: "2026-01-01T00:00:00Z",
    last_login_at: null,
  };
}

type Handler = unknown | ((url: URL, init: RequestInit) => unknown);
export interface MockCall {
  method: string;
  url: URL;
  headers: Record<string, string>;
  body: unknown;
}

/**
 * Mock fetch by "METHOD /path" (path relative to /api/v1, query ignored).
 * A handler returning {__status: 401, ...} produces that HTTP status.
 */
export function mockApi(routes: Record<string, Handler>) {
  const calls: MockCall[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input), "http://localhost");
    const method = (init.method ?? "GET").toUpperCase();
    const path = url.pathname.replace(/^\/api\/v1/, "");
    calls.push({
      method,
      url,
      headers: (init.headers ?? {}) as Record<string, string>,
      body: init.body ? JSON.parse(String(init.body)) : undefined,
    });
    const key = `${method} ${path}`;
    const handler = key in routes ? routes[key] : undefined;
    if (handler === undefined) {
      return new Response(JSON.stringify({ error: { code: "not_found", message: `No mock for ${key}` } }), { status: 404 });
    }
    const value = typeof handler === "function" ? (handler as (u: URL, i: RequestInit) => unknown)(url, init) : handler;
    const status = (value as { __status?: number })?.__status ?? 200;
    return new Response(JSON.stringify(value), { status, headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetchMock);
  return { calls, fetchMock };
}

export function renderApp(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, refetchInterval: false } } });
  const wrap = (children: ReactNode) => (
    <QueryClientProvider client={client}>
      <AuthProvider>
        <TooltipProvider>
          <MemoryRouter initialEntries={[path]}>{children}</MemoryRouter>
        </TooltipProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
  return render(wrap(<AppRoutes />));
}
