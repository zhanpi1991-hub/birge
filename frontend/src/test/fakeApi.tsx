import { vi } from "vitest";
import type { Me } from "@/lib/types";

type Result = { status?: number; body?: unknown };
type Handler = (req: { body: unknown; url: URL }) => Result | Promise<Result>;
export interface Call {
  method: string;
  path: string;
  body: unknown;
}

/** Installs a fake `fetch` that routes "METHOD /path" to handlers and records every call. */
export function mockApi(routes: Record<string, Handler>) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: string, init?: RequestInit) => {
      const url = new URL(input, "http://localhost");
      const method = (init?.method ?? "GET").toUpperCase();
      const path = url.pathname.replace(/^\/api/, "");
      const body = init?.body ? JSON.parse(init.body as string) : undefined;
      calls.push({ method, path, body });
      const route = routes[`${method} ${path}`];
      if (route === undefined) return new Response(JSON.stringify({ detail: `No mock for ${method} ${path}` }), { status: 404 });
      const out = await (route as Handler)({ body, url });
      if (out.status === 204) return new Response(null, { status: 204 });
      return new Response(JSON.stringify(out.body ?? null), { status: out.status ?? 200, headers: { "Content-Type": "application/json" } });
    }),
  );
  return calls;
}

export const meOf = (role: Me["role"], id = 1, name = "Test User"): Me => ({
  user: { id, full_name: name, email: `${role}@birge.demo` },
  role,
  organization: { id: 1, name: "Demo Org" },
});

export const ok = (body: unknown): Handler => () => ({ body });
export const fail = (status: number, body: unknown): Handler => () => ({ status, body });
export const authRoutes = (me: Me | null) => ({
  "GET /auth/me": me ? ok(me) : fail(401, { detail: "Not authenticated" }),
});
