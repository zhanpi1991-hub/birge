import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import ChildHomePage from "@/app/(child)/child/page";
import ChildTaskPage from "@/app/(child)/child/tasks/[id]/page";
import { AuthProvider } from "@/lib/auth";
import { I18nProvider } from "@/lib/i18n";
import type { ChildHome } from "@/lib/types";
import { authRoutes, fail, meOf, mockApi, ok } from "./fakeApi";
import { nav } from "./setup";

const home: ChildHome = {
  as_of: "2026-12-01",
  display_name: "Ayan",
  language: "en",
  schedule: [
    { id: 7, title: "Brush teeth", icon: "brush", time_of_day: "morning", status: "pending", done: false, carried_over: false, step_count: 3 },
    { id: 8, title: "Pack the bag", icon: "bag", time_of_day: "evening", status: "completed", done: true, carried_over: false, step_count: 0 },
  ],
  later_count: 2,
  reminders: [{ kind: "now", task_id: 7, title: "Brush teeth", time_of_day: "morning" }],
  checkin_today: null,
  open_help: [],
  achievements: { completed_total: 4, completed_today: 1, streak_days: 2, badges: [] },
  milo_enabled: true,
};
const wrap = (ui: React.ReactNode) => render(<AuthProvider><I18nProvider>{ui}</I18nProvider></AuthProvider>);

describe("child space", () => {
  it("shows the day grouped by time of day, a reminder, and records a feeling", async () => {
    const user = userEvent.setup();
    const calls = mockApi({ ...authRoutes(meOf("child")), "GET /child/home": ok(home), "POST /child/checkin": ok({}) });
    wrap(<ChildHomePage />);
    expect(await screen.findByRole("heading", { name: "Morning" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Evening" })).toBeInTheDocument();
    expect(screen.getByText("Time for: Brush teeth")).toBeInTheDocument();
    expect(screen.getByText("2 more on other days")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Calm/ }));
    await waitFor(() => expect(calls.find((c) => c.path === "/child/checkin")?.body).toEqual({ feeling: "calm" }));
  });

  it("walks through task steps and completes the task only on the big button", async () => {
    const user = userEvent.setup();
    nav.params = { id: "7" };
    const detail = { ...home.schedule[0], steps: ["Wet the brush", "Brush", "Rinse"], instructions: null };
    const calls = mockApi({
      ...authRoutes(meOf("child")),
      "GET /child/tasks/7": ok(detail),
      "POST /child/tasks/7/complete": ok({}),
    });
    wrap(<ChildTaskPage />);
    expect(await screen.findByText("Wet the brush")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Next step/ })).toBeEnabled();
    await user.click(screen.getByRole("button", { name: /Next step/ }));
    await user.click(screen.getByRole("button", { name: /Next step/ }));
    expect(screen.getByText("Rinse")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Next step/ })).toBeDisabled();
    expect(calls.some((c) => c.path.endsWith("/complete"))).toBe(false);
    await user.click(screen.getByRole("button", { name: /I did it/ }));
    await waitFor(() => expect(calls.some((c) => c.path === "/child/tasks/7/complete" && c.method === "POST")).toBe(true));
  });

  it("shows a calm message, not internals, when the space is not switched on", async () => {
    mockApi({ ...authRoutes(meOf("child")), "GET /child/home": fail(403, { detail: "Child space is not switched on for this account" }) });
    wrap(<ChildHomePage />);
    expect(await screen.findByText(/not ready yet/)).toBeInTheDocument();
  });
});
