import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import FamilyPage from "@/app/(app)/family/page";
import FamilyReportPage from "@/app/(app)/family/reports/[id]/page";
import { LANG_STORAGE_KEY } from "@/lib/api";
import { AuthProvider } from "@/lib/auth";
import { I18nProvider } from "@/lib/i18n";
import { en } from "@/locales/en";
import { kk } from "@/locales/kk";
import { ru } from "@/locales/ru";
import type { FamilyChild, FamilyHub, FamilyReport } from "@/lib/types";
import { authRoutes, fail, meOf, mockApi, ok } from "./fakeApi";
import { nav } from "./setup";

const child: FamilyChild = {
  id: 1,
  display_name: "Learner A",
  age_range: "6-8",
  consents: { data_processing: "granted", parent_portal_access: "granted", child_space_access: "granted", ai_companion: "withdrawn" },
  consent_history: [{ type: "ai_companion", status: "withdrawn", at: "2026-12-01T08:00:00+00:00" }],
};
const hub: FamilyHub = {
  child: { id: 1, display_name: "Learner A", age_range: "6-8" },
  specialists: ["Aigerim Sadykova"],
  last_updated: "2026-12-08T10:30:00+00:00",
  plan: { title: "Routines and communication plan", description: "Building daily routines.", status: "active", review_date: "2027-01-15" },
  goals: [{ id: 5, title: "Uses a visual schedule", description: null, expected_outcome: null, status: "in_progress", review_date: null, activities_total: 4, activities_completed: 3 }],
  activities: [
    { id: 9, title: "Morning routine", goal_title: "Uses a visual schedule", due_date: "2026-12-09", status: "pending", completed_at: null },
    { id: 8, title: "Packing the bag", goal_title: null, due_date: "2026-12-08", status: "completed", completed_at: "2026-12-08T07:00:00+00:00" },
  ],
  completion_history: [{ id: 8, title: "Packing the bag", completed_at: "2026-12-08T07:00:00+00:00" }],
  activity_summary: { due_28: 20, completed_28: 17, overdue: 1 },
  reports: [{ id: 3, title: "Autumn report", period: { from: "2026-11-12", to: "2026-12-09" }, approved_at: "2026-12-09T09:00:00+00:00", approved_by: "Aigerim Sadykova" }],
  help_requests: [{ id: 1, child_id: 1, child_code: "BRG-0001", child_name: "Learner A", target: "parent", status: "open", activity_title: null, created_at: "2026-12-08T09:00:00+00:00", acknowledged_at: null, resolved_at: null }],
  messages: [{ id: 2, kind: "observation", content: "He used the picture cards at the shop.", activity_title: null, created_at: "2026-12-07T12:00:00+00:00", seen_by_team: true }],
  data_processing_granted: true,
};
const wrap = (ui: React.ReactNode) => render(<AuthProvider><I18nProvider>{ui}</I18nProvider></AuthProvider>);
const routes = (extra = {}) => ({
  ...authRoutes(meOf("parent")),
  "GET /family/children": ok([child]),
  "GET /family/children/1/hub": ok(hub),
  ...extra,
});
beforeEach(() => {
  window.localStorage.clear();
  nav.params = {};
  nav.search = "";
});

describe("Parent Hub", () => {
  it("shows the approved plan, goals, activities, reports, help status and when it was last updated", async () => {
    const user = userEvent.setup();
    mockApi(routes());
    wrap(<FamilyPage />);
    expect(await screen.findByText(/Information last updated/)).toBeInTheDocument();
    expect(screen.getByText("Routines and communication plan")).toBeInTheDocument();
    expect(screen.getByText("Aigerim Sadykova")).toBeInTheDocument();
    expect(screen.getByText("17")).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Support plan" }));
    expect(screen.getByText("3 of 4 linked activities completed")).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Activities" }));
    expect(screen.getByText("Morning routine")).toBeInTheDocument();
    expect(screen.getByText(/Completed .*8 Dec/)).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Reports" }));
    expect(screen.getByRole("link", { name: "Open report" })).toHaveAttribute("href", "/family/reports/3?child=1");
    await user.click(screen.getByRole("tab", { name: "Help requests" }));
    expect(screen.getByText("New")).toBeInTheDocument();
  });

  it("has keyboard-operable tabs", async () => {
    const user = userEvent.setup();
    mockApi(routes());
    wrap(<FamilyPage />);
    const first = await screen.findByRole("tab", { name: "Overview" });
    first.focus();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Support plan" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tablist")).toHaveAccessibleName("Family hub sections");
  });

  it("explains that nothing is shown when portal consent is withdrawn, and still offers the permissions", async () => {
    const user = userEvent.setup();
    mockApi({
      ...routes(),
      "GET /family/children": ok([{ ...child, consents: { ...child.consents, parent_portal_access: "withdrawn" } }]),
      "GET /family/children/1/hub": fail(403, { detail: "Portal access requires granted parent consent" }),
    });
    wrap(<FamilyPage />);
    expect(await screen.findByText(/Family access is switched off/)).toBeInTheDocument();
    expect(screen.queryByText("Routines and communication plan")).not.toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Permissions" }));
    expect(screen.getByRole("button", { name: "Allow: Family access to this hub" })).toBeInTheDocument();
  });

  it("explains each permission and withdraws only after confirmation", async () => {
    const user = userEvent.setup();
    const calls = mockApi(routes({ "POST /children/1/consents": () => ({ status: 201, body: {} }) }));
    wrap(<FamilyPage />);
    await user.click(await screen.findByRole("tab", { name: "Permissions" }));
    for (const k of ["data_processing", "parent_portal_access", "child_space_access", "ai_companion"] as const) {
      expect(screen.getByText(en[`hub.perm.${k}.on`])).toBeInTheDocument();
      expect(screen.getByText(en[`hub.perm.${k}.off`])).toBeInTheDocument();
    }
    await user.click(screen.getByRole("button", { name: "Withdraw: Child space" }));
    expect(calls.some((c) => c.method === "POST")).toBe(false); // nothing happens until confirmed
    const dialog = screen.getByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "Withdraw" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    expect(calls.find((c) => c.method === "POST")!.body).toEqual({ consent_type: "child_space_access", status: "withdrawn" });
    expect(await screen.findByText(/already in effect/)).toBeInTheDocument();
  });

  it("sends a message to the team and shows whether it was seen", async () => {
    const user = userEvent.setup();
    const calls = mockApi(routes({ "POST /family/children/1/messages": () => ({ status: 201, body: {} }) }));
    wrap(<FamilyPage />);
    await user.click(await screen.findByRole("tab", { name: "Message the team" }));
    expect(screen.getByText("Seen by the team")).toBeInTheDocument();
    expect(screen.getByText("He used the picture cards at the shop.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    await user.type(screen.getByLabelText("Your message"), "Slept badly last night");
    await user.selectOptions(screen.getByLabelText("What is this?"), "question");
    await user.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    expect(calls.find((c) => c.method === "POST")!.body).toEqual({ kind: "question", content: "Slept badly last night", activity_id: null });
    expect(await screen.findByText(/The team will see it/)).toBeInTheDocument();
  });

  it("pauses messages while data-processing permission is withdrawn", async () => {
    const user = userEvent.setup();
    mockApi(routes({ "GET /family/children/1/hub": ok({ ...hub, data_processing_granted: false }) }));
    wrap(<FamilyPage />);
    await user.click(await screen.findByRole("tab", { name: "Message the team" }));
    expect(screen.getAllByText(/Messages are paused/).length).toBeGreaterThan(0);
    await user.type(screen.getByLabelText("Your message"), "hello");
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
  });

  it("is not available to other roles", async () => {
    mockApi({ ...authRoutes(meOf("specialist")) });
    wrap(<FamilyPage />);
    expect((await screen.findAllByText(/You do not have access|cannot open this area/)).length).toBeGreaterThan(0);
    expect(screen.queryByRole("tab", { name: "Overview" })).not.toBeInTheDocument();
  });

  it("is available in Russian and Kazakh with a draft-translation notice", async () => {
    window.localStorage.setItem(LANG_STORAGE_KEY, "ru");
    mockApi(routes());
    wrap(<FamilyPage />);
    expect(await screen.findByRole("tab", { name: ru["hub.tab.plan"] })).toBeInTheDocument();
    expect(screen.getByText(ru["hub.draftNotice"])).toBeInTheDocument();
  });

  it("has Russian and Kazakh text for every hub key (drafts, not yet reviewed by native speakers)", () => {
    const hubKeys = Object.keys(en).filter((k) => k.startsWith("hub.")) as (keyof typeof en)[];
    expect(hubKeys.length).toBeGreaterThan(90);
    for (const k of hubKeys) {
      expect(ru[k], k).not.toBe(en[k]);
      expect(kk[k], k).not.toBe(en[k]);
    }
  });
});

describe("family report view", () => {
  const rep: FamilyReport = {
    id: 3,
    shared_at: "2026-12-09T09:00:00+00:00",
    title: "Autumn report",
    period: { from: "2026-11-12", to: "2026-12-09" },
    approved_at: "2026-12-09T09:00:00+00:00",
    approved_by: "Aigerim Sadykova",
    summary: "Thank you for the notes from home.",
    activity: { due: 20, completed: 17, completion_rate: 0.85 },
    goals: [
      { id: 5, title: "Uses a visual schedule", status: "in_progress", activities_due: 4, activities_completed: 3, summary: "Using the schedule more often." },
      { id: 6, title: "Greets peers", status: "not_started", activities_due: 0, activities_completed: 0, summary: null },
    ],
    follow_ups: [{ text: "Review meeting", due: "2027-01-15" }],
    limitations: ["recorded_only", "not_achievement", "no_diagnosis"],
  };
  it("shows only the family content, marks missing summaries, and states its limits", async () => {
    nav.params = { id: "3" };
    nav.search = "child=1";
    mockApi({ ...authRoutes(meOf("parent")), "GET /family/children/1/reports/3": ok(rep) });
    wrap(<FamilyReportPage />);
    expect(await screen.findByText("Thank you for the notes from home.")).toBeInTheDocument();
    expect(screen.getByText("Using the schedule more often.")).toBeInTheDocument();
    expect(screen.getByText(en["hub.report.noSummary"])).toBeInTheDocument();
    expect(screen.getByText(/Review meeting/)).toBeInTheDocument();
    expect(screen.getByText(en["hub.limit.no_diagnosis"])).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Print or save as PDF" })).toBeInTheDocument();
  });
  it("says so when the report is gone (for example sharing was withdrawn)", async () => {
    nav.params = { id: "3" };
    nav.search = "child=1";
    mockApi({ ...authRoutes(meOf("parent")), "GET /family/children/1/reports/3": fail(404, { detail: "Report not found" }) });
    wrap(<FamilyReportPage />);
    expect(await screen.findByText("Report not found")).toBeInTheDocument();
  });
});
