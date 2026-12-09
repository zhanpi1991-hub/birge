import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, describe, expect, it } from "vitest";
import { AppShell, RoleGate } from "@/components/AppShell";
import { AuthProvider } from "@/lib/auth";
import LoginPage from "@/app/login/page";
import { authRoutes, fail, meOf, mockApi } from "./fakeApi";
import { nav, router } from "./setup";

beforeEach(() => {
  router.replace.mockClear();
  nav.path = "/dashboard";
});

describe("login", () => {
  it("signs in and sends each role to its home page", async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      ...authRoutes(null),
      "POST /auth/login": ({ body }) => ({ body: meOf((body as { email: string }).email.startsWith("madina") ? "parent" : "admin") }),
    });
    const { unmount } = render(<AuthProvider><LoginPage /></AuthProvider>);
    await user.type(await screen.findByLabelText("Email"), "madina@birge.demo");
    await user.type(screen.getByLabelText("Password"), "BirgeDemo2026!");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/family"));
    const login = calls.find((c) => c.path === "/auth/login")!;
    expect(login.method).toBe("POST");
    expect(login.body).toEqual({ email: "madina@birge.demo", password: "BirgeDemo2026!" });
    unmount();

    router.replace.mockClear();
    render(<AuthProvider><LoginPage /></AuthProvider>);
    await user.type(await screen.findByLabelText("Email"), "admin@birge.demo");
    await user.type(screen.getByLabelText("Password"), "BirgeDemo2026!");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/dashboard"));
  });

  it("shows the server error and stays on the page when credentials are wrong", async () => {
    const user = userEvent.setup();
    mockApi({ ...authRoutes(null), "POST /auth/login": fail(401, { detail: "Incorrect email or password" }) });
    render(<AuthProvider><LoginPage /></AuthProvider>);
    await user.type(await screen.findByLabelText("Email"), "admin@birge.demo");
    await user.type(screen.getByLabelText("Password"), "wrong");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password");
    expect(router.replace).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
  });

  it("already signed-in users are redirected away from the login page", async () => {
    mockApi(authRoutes(meOf("specialist")));
    render(<AuthProvider><LoginPage /></AuthProvider>);
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/dashboard"));
  });
});

describe("navigation and role-specific interface", () => {
  const links = async (role: "admin" | "specialist" | "parent") => {
    mockApi(authRoutes(meOf(role)));
    render(<AuthProvider><AppShell><p>content</p></AppShell></AuthProvider>);
    const nav_ = await screen.findByRole("navigation", { name: "Main" });
    return Array.from(nav_.querySelectorAll("a")).map((a) => [a.textContent, a.getAttribute("href")]);
  };

  it("administrator sees organization tools", async () => {
    expect(await links("admin")).toEqual([
      ["Dashboard", "/dashboard"], ["Cases", "/cases"], ["Activities", "/activities"], ["Help requests", "/help"], ["People", "/people"], ["Audit log", "/audit"],
    ]);
  });
  it("specialist sees only caseload tools", async () => {
    expect(await links("specialist")).toEqual([["Dashboard", "/dashboard"], ["My cases", "/cases"], ["Activities", "/activities"], ["Help requests", "/help"]]);
  });
  it("parent sees only their child and activities", async () => {
    expect(await links("parent")).toEqual([["Family hub", "/family"], ["My child", "/cases"], ["Activities", "/activities"], ["Help requests", "/help"]]);
  });

  it("marks the current page and redirects unauthenticated visitors to login", async () => {
    nav.path = "/cases/3";
    mockApi(authRoutes(meOf("admin")));
    const { unmount } = render(<AuthProvider><AppShell><p>content</p></AppShell></AuthProvider>);
    expect(await screen.findByRole("link", { name: "Cases" })).toHaveAttribute("aria-current", "page");
    unmount();
    mockApi(authRoutes(null));
    render(<AuthProvider><AppShell><p>secret</p></AppShell></AuthProvider>);
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
    expect(screen.queryByText("secret")).not.toBeInTheDocument();
  });

  it("signing out calls the API and returns to login", async () => {
    const user = userEvent.setup();
    const calls = mockApi({ ...authRoutes(meOf("admin")), "POST /auth/logout": () => ({ status: 204 }) });
    render(<AuthProvider><AppShell><p>content</p></AppShell></AuthProvider>);
    await user.click((await screen.findAllByRole("button", { name: "Sign out" }))[0]);
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
    expect(calls.some((c) => c.method === "POST" && c.path === "/auth/logout")).toBe(true);
  });

  it("role gate blocks areas the role cannot use", async () => {
    mockApi(authRoutes(meOf("parent")));
    render(<AuthProvider><RoleGate roles={["admin"]}><p>admin only</p></RoleGate></AuthProvider>);
    expect(await screen.findByRole("alert")).toHaveTextContent("do not have access");
    expect(screen.queryByText("admin only")).not.toBeInTheDocument();
  });
});

describe("session expiry and keyboard access", () => {
  it("an expired session mid-use sends the user back to sign-in", async () => {
    mockApi({
      ...authRoutes(meOf("admin")),
      "GET /dashboard": fail(401, { detail: "Not authenticated" }),
    });
    const Dash = (await import("@/app/(app)/dashboard/page")).default;
    render(<AuthProvider><AppShell><Dash /></AppShell></AuthProvider>);
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
  });

  it("case tabs follow the ARIA tabs keyboard pattern", async () => {
    const { Tabs } = await import("@/components/ui");
    const user = userEvent.setup();
    const seen: string[] = [];
    const Harness = () => {
      const [a, setA] = useState("one");
      return <Tabs tabs={[{ id: "one", label: "One" }, { id: "two", label: "Two" }, { id: "three", label: "Three" }]} active={a} onChange={(id) => { seen.push(id); setA(id); }} />;
    };
    render(<Harness />);
    screen.getByRole("tab", { name: "One" }).focus();
    await user.keyboard("{ArrowRight}{ArrowRight}{ArrowRight}");
    expect(seen).toEqual(["two", "three", "one"]); // wraps around
    expect(screen.getByRole("tab", { name: "One" })).toHaveAttribute("tabindex", "0");
    expect(screen.getByRole("tab", { name: "Two" })).toHaveAttribute("tabindex", "-1");
    await user.keyboard("{End}");
    expect(screen.getByRole("tab", { name: "Three" })).toHaveFocus();
  });
});
