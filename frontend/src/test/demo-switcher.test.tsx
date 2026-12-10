import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import LoginPage from "@/app/login/page";
import { AuthProvider } from "@/lib/auth";
import type { Me } from "@/lib/types";
import { authRoutes, fail, meOf, mockApi, ok } from "./fakeApi";
import { nav, router } from "./setup";

const ACCOUNTS = [
  { email: "admin@birge.demo", role: "admin", full_name: "Admin" },
  { email: "specialist@birge.demo", role: "specialist", full_name: "Specialist" },
  { email: "parent@birge.demo", role: "parent", full_name: "Parent" },
  { email: "child@birge.demo", role: "child", full_name: "Child" },
];
const HOME = { admin: "/dashboard", specialist: "/dashboard", parent: "/family", child: "/child" } as const;

const demoRoutes = (login: Parameters<typeof mockApi>[0][string]) => ({
  ...authRoutes(null),
  "GET /demo/accounts": ok(ACCOUNTS),
  "POST /demo/login": login,
});

beforeEach(() => {
  router.replace.mockClear();
  nav.path = "/login";
});

describe("demo role switcher on the login page", () => {
  it("lists a clickable button for each demo role and none is disabled", async () => {
    mockApi(demoRoutes(() => ({ body: meOf("admin") })));
    render(<AuthProvider><LoginPage /></AuthProvider>);
    for (const name of ["Administrator", "Specialist", "Parent", "Child"]) {
      expect(await screen.findByRole("button", { name })).toBeEnabled();
    }
  });

  it.each([
    ["Administrator", "admin"],
    ["Specialist", "specialist"],
    ["Parent", "parent"],
    ["Child", "child"],
  ] as const)("clicking %s signs in as that demo account and goes to its home page", async (label, role) => {
    const user = userEvent.setup();
    const calls = mockApi(demoRoutes(({ body }) => ({ body: meOf(ACCOUNTS.find((a) => a.email === (body as { email: string }).email)!.role as Me["role"]) })));
    render(<AuthProvider><LoginPage /></AuthProvider>);
    await user.click(await screen.findByRole("button", { name: label }));
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith(HOME[role]));
    const login = calls.find((c) => c.path === "/demo/login")!;
    expect(login.method).toBe("POST");
    expect(login.body).toEqual({ email: `${role}@birge.demo` });
  });

  it("shows the server's reason and stays on the page when sign-in is refused (regression: it used to fail silently)", async () => {
    const user = userEvent.setup();
    mockApi(demoRoutes(fail(403, { detail: "Origin not allowed" })));
    render(<AuthProvider><LoginPage /></AuthProvider>);
    await user.click(await screen.findByRole("button", { name: "Parent" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Origin not allowed");
    expect(router.replace).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Parent" })).toBeEnabled();
  });

  it("shows an error when the API cannot be reached, and a retry clears it", async () => {
    const user = userEvent.setup();
    let reachable = false;
    mockApi(demoRoutes(() => ({ body: meOf("parent") })));
    const working = globalThis.fetch;
    vi.stubGlobal("fetch", vi.fn(async (input: string, init?: RequestInit) => {
      if (!reachable && String(input).endsWith("/demo/login")) throw new TypeError("Failed to fetch");
      return working(input, init);
    }));
    render(<AuthProvider><LoginPage /></AuthProvider>);
    await user.click(await screen.findByRole("button", { name: "Parent" }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(router.replace).not.toHaveBeenCalled();
    reachable = true;
    await user.click(screen.getByRole("button", { name: "Parent" }));
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/family"));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("is absent when the API is not in demo mode (404)", async () => {
    mockApi({ ...authRoutes(null), "GET /demo/accounts": fail(404, { detail: "Not found" }) });
    render(<AuthProvider><LoginPage /></AuthProvider>);
    await screen.findByLabelText("Email");
    await waitFor(() => expect(screen.queryByRole("button", { name: "Administrator" })).not.toBeInTheDocument());
    expect(screen.queryByText("Demo accounts")).not.toBeInTheDocument();
  });
});
