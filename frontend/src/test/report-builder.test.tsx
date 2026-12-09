import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ReportsPage from "@/app/(app)/cases/[id]/reports/page";
import ReportBuilderPage from "@/app/(app)/cases/[id]/reports/[reportId]/page";
import { AuthProvider } from "@/lib/auth";
import { I18nProvider } from "@/lib/i18n";
import type { ReportDetail, ReportMeta } from "@/lib/types";
import { authRoutes, fail, meOf, mockApi, ok } from "./fakeApi";
import { nav, router } from "./setup";

const snapshot: ReportDetail["snapshot"] = {
  generated_at: "2026-12-09T10:00:00+00:00",
  period: { from: "2026-11-12", to: "2026-12-09", days: 28 },
  evidence_days: 21,
  fingerprint: "abc",
  activity: {
    basis: "calculated",
    completion: { due: 10, completed: 6, completed_on_time: 5, completed_late: 1, completed_after_period: 0, not_completed: 4, completed_without_timestamp: 0, completion_rate: 0.6, evidence: { due: [] } },
    overdue_count: 2,
    overdue_as_of: "2026-12-09",
    incomplete_in_period: [{ kind: "activity", id: 9, ref: "activity:9", date: "2026-12-01", label: "Reading aloud (due 2026-12-01, pending)" }],
    comparison: null,
  },
  goals: [
    { id: 5, title: "Uses a visual schedule", status: "in_progress", baseline: null, target: "Moves between activities", review_date: null, review_reason: null, recent_evidence: 2, last_evidence: "2026-12-05", activities_due: 4, activities_completed: 3 },
    { id: 6, title: "Internal-only goal", status: "in_progress", baseline: "b", target: "t", review_date: null, review_reason: null, recent_evidence: 0, last_evidence: null, activities_due: 0, activities_completed: 0 },
  ],
  observations: [{ id: 3, ref: "observation:3", date: "2026-12-05", goal_id: 5, text: "Moved to snack with the schedule.", follow_up: null }],
  milestones: [],
  insights: [
    {
      key: "theme:schedule",
      type: "repeated_theme",
      title: "“schedule” appears in 3 of 4 observations",
      summary: "The word appears in 3 observations.",
      caveat: "A recurring word is a prompt to re-read the notes.",
      evidence: [{ kind: "observation", id: 3, ref: "observation:3", date: "2026-12-05", label: "Moved to snack" }],
      review: { reviewed_by: "Aigerim Sadykova", reviewed_at: "2026-12-09T09:00:00+00:00", interpretation: "Matches the new schedule.", follow_up: null, follow_up_due: null, follow_up_done: false, changed_since_review: false },
    },
  ],
  unreviewed_insight_count: 2,
  missing: [{ code: "goal_no_recent_evidence", title: "No recent records for goal “Internal-only goal”", summary: "No record in 21 days.", evidence: [] }],
  limitations: [{ code: "no_diagnosis", text: "This report contains no diagnosis, assessment or treatment recommendation." }],
};
const detail = (over: Partial<ReportDetail> = {}): ReportDetail => ({
  id: 7,
  child_id: 4,
  title: "Support report",
  status: "draft",
  period: { from: "2026-11-12", to: "2026-12-09" },
  created_by: "Aigerim Sadykova",
  created_at: "2026-12-09T10:00:00+00:00",
  updated_at: "2026-12-09T10:00:00+00:00",
  approved_by: null,
  approved_at: null,
  shared_with_family: false,
  shared_at: null,
  child: { id: 4, case_code: "BRG-0001", display_name: "Learner A" },
  evidence_days: 21,
  selection: { goal_ids: [5, 6], observation_ids: [3], milestone_ids: [], insight_keys: ["theme:schedule"] },
  snapshot,
  edits: { interpretation: null, limitations_note: null, family_summary: null, goal_texts: {}, follow_ups: [] },
  family_preview: { title: "Support report", period: { from: "2026-11-12", to: "2026-12-09" }, approved_at: "", approved_by: "A", summary: null, activity: { due: 10, completed: 6, completion_rate: 0.6 }, goals: [{ id: 5, title: "Uses a visual schedule", status: "in_progress", activities_due: 4, activities_completed: 3, summary: null }], follow_ups: [], limitations: [] },
  can_edit: true,
  stale: false,
  ...over,
});
const wrap = (ui: React.ReactNode) => render(<AuthProvider><I18nProvider>{ui}</I18nProvider></AuthProvider>);
beforeEach(() => {
  nav.params = { id: "4", reportId: "7" };
  nav.search = "";
});

describe("report builder", () => {
  it("separates recorded facts, calculated metrics and specialist interpretation, and shows what is missing", async () => {
    mockApi({ ...authRoutes(meOf("specialist")), "GET /reports/7": ok(detail()) });
    wrap(<ReportBuilderPage />);
    expect(await screen.findByText(/Draft — private to you/)).toBeInTheDocument();
    const stats = screen.getByRole("heading", { name: "Activity statistics" }).closest("section")!;
    expect(within(stats).getByText("Calculated")).toBeInTheDocument();
    expect(within(stats).getByText("6 (60%)")).toBeInTheDocument();
    expect(within(stats).getByText(/Reading aloud/)).toBeInTheDocument();
    const obs = screen.getByRole("heading", { name: "Observations" }).closest("section")!;
    expect(within(obs).getByText("Recorded fact")).toBeInTheDocument();
    expect(within(obs).getByText("Moved to snack with the schedule.")).toBeInTheDocument();
    const missing = screen.getByRole("heading", { name: "Missing evidence" }).closest("section")!;
    expect(within(missing).getByText(/No recent records for goal/)).toBeInTheDocument();
    const goals = screen.getByRole("heading", { name: "Goals and progress summaries" }).closest("section")!;
    expect(within(goals).getByText((_, el) => el?.tagName === "P" && /Baseline: not recorded/.test(el.textContent ?? ""))).toBeInTheDocument();
    expect(screen.getByText(/2 calculated insight\(s\) have not been reviewed/)).toBeInTheDocument();
    expect(screen.getByText(/Matches the new schedule/)).toBeInTheDocument();
    expect(screen.getAllByText(/AI-generated/i)).toHaveLength(1); // only the disclaimer: nothing in the report claims AI authorship
    expect(screen.getByText(/Nothing here is AI-generated/)).toBeInTheDocument();
  });

  it("offers a family sentence only for goals that are approved for parents", async () => {
    mockApi({ ...authRoutes(meOf("specialist")), "GET /reports/7": ok(detail()) });
    wrap(<ReportBuilderPage />);
    await screen.findByText("Internal-only goal");
    expect(screen.getAllByLabelText(/Sentence for the family/)).toHaveLength(1);
    expect(screen.getByText(/not approved for family sharing/)).toBeInTheDocument();
  });

  it("saves edits and keeps the specialist's own words in the request", async () => {
    const user = userEvent.setup();
    const calls = mockApi({ ...authRoutes(meOf("specialist")), "GET /reports/7": ok(detail()), "PATCH /reports/7": ({ body }) => ({ body: detail({ edits: (body as { interpretation: string }) && { ...detail().edits, interpretation: (body as { interpretation: string }).interpretation } }) }) });
    wrap(<ReportBuilderPage />);
    await user.type(await screen.findByLabelText(/Your overall interpretation/), "My reading of the notes");
    await user.click(screen.getByRole("button", { name: "Save draft" }));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
    expect((calls.find((c) => c.method === "PATCH")!.body as { interpretation: string }).interpretation).toBe("My reading of the notes");
    expect(await screen.findByText("Draft saved.")).toBeInTheDocument();
  });

  it("blocks approval of a stale draft and refreshes without losing text", async () => {
    const user = userEvent.setup();
    const calls = mockApi({ ...authRoutes(meOf("specialist")), "GET /reports/7": ok(detail({ stale: true })), "POST /reports/7/refresh": ok(detail({ stale: false })) });
    wrap(<ReportBuilderPage />);
    expect(await screen.findByText(/records have changed since this draft was generated/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Review and approve…" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Refresh from records" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/reports/7/refresh")).toBe(true));
    await waitFor(() => expect(screen.getByRole("button", { name: "Review and approve…" })).toBeEnabled());
  });

  it("needs explicit confirmation to approve, and sharing needs a family summary", async () => {
    const user = userEvent.setup();
    const calls = mockApi({ ...authRoutes(meOf("specialist")), "GET /reports/7": ok(detail()), "POST /reports/7/approve": ok(detail({ status: "approved", can_edit: false, approved_by: "Aigerim Sadykova", approved_at: "2026-12-09T11:00:00+00:00" })) });
    wrap(<ReportBuilderPage />);
    await user.click(await screen.findByRole("button", { name: "Review and approve…" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("button", { name: "Approve" })).toBeDisabled();
    expect(within(dialog).getByLabelText(/Also share the family version/)).toBeDisabled();
    await user.click(within(dialog).getByLabelText(/I have read the whole report/));
    await user.click(within(dialog).getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/reports/7/approve")).toBe(true));
    expect(calls.find((c) => c.path === "/reports/7/approve")!.body).toEqual({ confirm: true, share_with_family: false });
    expect(await screen.findByText(/Approved 9 Dec 2026 by Aigerim Sadykova/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save draft" })).not.toBeInTheDocument(); // frozen
  });

  it("is read-only for administrators and logs printing", async () => {
    const user = userEvent.setup();
    const print = vi.fn();
    vi.stubGlobal("print", print);
    const calls = mockApi({ ...authRoutes(meOf("admin")), "GET /reports/7": ok(detail({ status: "approved", can_edit: false, approved_by: "Aigerim Sadykova", approved_at: "2026-12-09T11:00:00+00:00" })), "POST /reports/7/print-log": () => ({ status: 204 }) });
    wrap(<ReportBuilderPage />);
    await screen.findByText(/Approved 9 Dec 2026/);
    expect(screen.queryByRole("button", { name: "Save draft" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Share with family" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Your overall interpretation/)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Print / save as PDF" }));
    await waitFor(() => expect(print).toHaveBeenCalled());
    expect(calls.some((c) => c.path === "/reports/7/print-log")).toBe(true);
  });

  it("lets the specialist stop sharing at once", async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      ...authRoutes(meOf("specialist")),
      "GET /reports/7": ok(detail({ status: "approved", can_edit: false, shared_with_family: true, approved_by: "A", approved_at: "2026-12-09T11:00:00+00:00" })),
      "POST /reports/7/sharing": ok(detail({ status: "approved", can_edit: false, shared_with_family: false, approved_by: "A", approved_at: "2026-12-09T11:00:00+00:00" })),
    });
    wrap(<ReportBuilderPage />);
    await user.click(await screen.findByRole("button", { name: "Stop sharing" }));
    await waitFor(() => expect(calls.find((c) => c.path === "/reports/7/sharing")?.body).toEqual({ shared: false }));
    expect(await screen.findByRole("button", { name: "Share with family" })).toBeInTheDocument();
  });

  it("shows the server's answer when a draft belongs to someone else", async () => {
    mockApi({ ...authRoutes(meOf("specialist")), "GET /reports/7": fail(404, { detail: "Report not found" }) });
    wrap(<ReportBuilderPage />);
    expect(await screen.findByText("Report not found")).toBeInTheDocument();
  });
});

describe("report list and creation", () => {
  const meta: ReportMeta = { id: 7, child_id: 4, title: "Support report", status: "draft", period: { from: "2026-11-12", to: "2026-12-09" }, created_by: "A", created_at: "2026-12-09T10:00:00+00:00", updated_at: "2026-12-09T10:00:00+00:00", approved_by: null, approved_at: null, shared_with_family: false, shared_at: null };
  const intel = {
    goals: [{ id: 5, title: "Uses a visual schedule" }],
    timeline: [
      { kind: "observation", id: 3, ref: "observation:3", date: "2026-12-05", text: "Moved to snack", follow_up: null },
      { kind: "observation", id: 4, ref: "observation:4", date: "2026-12-06", text: "Needed a prompt", follow_up: null },
    ],
    insights: [{ key: "theme:schedule", title: "Recurring wording", review: { id: 1 } }, { key: "theme:other", title: "Not reviewed", review: null }],
  };
  it("lets the specialist choose goals and evidence, offers only reviewed insights, and opens the new draft", async () => {
    const user = userEvent.setup();
    nav.params = { id: "4" };
    const calls = mockApi({ ...authRoutes(meOf("specialist")), "GET /children/4/reports": ok([meta]), "GET /children/4/intelligence": ok(intel), "POST /children/4/reports": () => ({ status: 201, body: { id: 11 } }) });
    wrap(<ReportsPage />);
    expect(await screen.findByText("Draft (private)")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Choose what to include" }));
    expect(await screen.findByLabelText("Uses a visual schedule")).toBeChecked();
    expect(screen.getByLabelText("Recurring wording")).toBeChecked();
    expect(screen.queryByLabelText("Not reviewed")).not.toBeInTheDocument();
    await user.click(screen.getByLabelText(/Needed a prompt/));
    await user.click(screen.getByRole("button", { name: "Create private draft" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    const body = calls.find((c) => c.method === "POST")!.body as Record<string, unknown>;
    expect(body.goal_ids).toEqual([5]);
    expect(body.observation_ids).toEqual([3]);
    expect(body.insight_keys).toEqual(["theme:schedule"]);
    expect(router.push).toHaveBeenCalledWith("/cases/4/reports/11");
  });
  it("hides authoring from administrators", async () => {
    nav.params = { id: "4" };
    mockApi({ ...authRoutes(meOf("admin")), "GET /children/4/reports": ok([]) });
    wrap(<ReportsPage />);
    expect(await screen.findByText("No reports yet")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Choose what to include" })).not.toBeInTheDocument();
  });
});
