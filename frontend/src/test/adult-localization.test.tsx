import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import ActivitiesPage from "@/app/(app)/activities/page";
import AuditPage from "@/app/(app)/audit/page";
import CasePage from "@/app/(app)/cases/[id]/page";
import IntelligencePage from "@/app/(app)/cases/[id]/intelligence/page";
import PrintReportPage from "@/app/(app)/cases/[id]/report/page";
import ReportBuilderPage from "@/app/(app)/cases/[id]/reports/[reportId]/page";
import ReportsPage from "@/app/(app)/cases/[id]/reports/page";
import CasesPage from "@/app/(app)/cases/page";
import DashboardPage from "@/app/(app)/dashboard/page";
import PeoplePage from "@/app/(app)/people/page";
import { LANG_STORAGE_KEY } from "@/lib/api";
import { AuthProvider } from "@/lib/auth";
import { I18nProvider } from "@/lib/i18n";
import type { AuditEvent, Dashboard, Progress, Report } from "@/lib/types";
import { en, type Key } from "@/locales/en";
import { kk } from "@/locales/kk";
import { ru } from "@/locales/ru";
import { authRoutes, meOf, mockApi, ok } from "./fakeApi";
import { activity, child, parentUser, plan, specialist } from "./fixtures";
import { detail, intel } from "./fixtures-reports";
import { nav } from "./setup";

const DICTS = { ru, kk } as const;
type L = keyof typeof DICTS;
const LANGS: L[] = ["ru", "kk"];

// English strings that are legitimately identical in Russian/Kazakh (proper nouns, abbreviations).
const SAME_AS_ENGLISH = new Set<string>(["people.email", "audit.g.all"].filter((k) => en[k as Key] === ru[k as Key]));

/** Visible text plus accessible names; this is what a user (or screen reader) is shown. */
function visible(): string {
  const parts = [document.body.textContent ?? ""];
  document.body.querySelectorAll<HTMLElement>("[aria-label],[placeholder],[title]").forEach((e) => {
    parts.push(e.getAttribute("aria-label") ?? "", e.getAttribute("placeholder") ?? "", e.getAttribute("title") ?? "");
  });
  return parts.join(" \n ");
}

/** English dictionary sentences (3+ words, no placeholders) that appear on screen although the language is not English. */
function englishLeaks(lang: L, ignore: string[] = []): string[] {
  const text = visible();
  return (Object.keys(en) as Key[])
    .filter((k) => !SAME_AS_ENGLISH.has(k) && en[k].split(" ").length >= 3 && !en[k].includes("{") && en[k] !== DICTS[lang][k])
    .filter((k) => text.includes(en[k]) && !ignore.includes(k))
    .map((k) => `${k}: ${en[k]}`);
}

const wrap = (ui: React.ReactNode) =>
  render(
    <AuthProvider>
      <I18nProvider>{ui}</I18nProvider>
    </AuthProvider>,
  );

beforeEach(() => {
  window.localStorage.clear();
  nav.path = "/dashboard";
  nav.params = {};
  nav.search = "";
});

describe("localization completeness", () => {
  it("every language has a non-English translation for every key except an explicit allow-list", () => {
    const same = (Object.keys(en) as Key[]).filter((k) => !SAME_AS_ENGLISH.has(k) && en[k].split(" ").length >= 3);
    for (const l of LANGS) {
      const untranslated = same.filter((k) => DICTS[l][k] === en[k]);
      expect(untranslated, `${l} keys identical to English`).toEqual([]);
    }
  });

  it("every translation key used in the source exists in the English dictionary", () => {
    const root = join(__dirname, "..");
    const files: string[] = [];
    const walk = (d: string) =>
      readdirSync(d).forEach((f) => {
        const p = join(d, f);
        if (statSync(p).isDirectory()) {
          if (f !== "test" && f !== "locales") walk(p);
        } else if (/\.(tsx?|ts)$/.test(f)) files.push(p);
      });
    walk(root);
    const missing: string[] = [];
    for (const f of files) {
      const src = readFileSync(f, "utf8");
      for (const m of src.matchAll(/\bt\(\s*"([A-Za-z0-9_.+\-]+)"/g)) if (!(m[1] in en)) missing.push(`${f}: ${m[1]}`);
    }
    expect(missing).toEqual([]);
  });

  it("every key prefix built dynamically has a full set of keys", () => {
    const sets: Record<string, string[]> = {
      "status.goal.": ["not_started", "in_progress", "milestone_reached", "needs_review", "discontinued"],
      "status.plan.": ["draft", "active", "on_hold", "completed", "archived"],
      "status.activity.": ["pending", "in_progress", "completed", "cancelled"],
      "status.case.": ["active", "paused", "closed"],
      "consent.name.": ["data_processing", "parent_portal_access"],
      "int.type.": ["repeated_theme", "frequently_incomplete", "activity_change", "insufficient_evidence", "data_gap"],
      "band.": ["1-3 days", "4-7 days", "8-14 days", "15+ days"],
      "fm.kind.": ["observation", "feedback", "question"],
      "dash.type.": ["milestone", "activity_completed", "feedback", "observation"],
      "rb.limit.": ["recorded_only", "not_achievement", "observations_moments", "no_diagnosis", "timezone"],
      "role.": ["admin", "specialist", "parent", "child"],
    };
    for (const [prefix, codes] of Object.entries(sets)) for (const c of codes) expect(`${prefix}${c}` in en, `${prefix}${c}`).toBe(true);
  });
});

describe.each(LANGS)("adult pages in %s show no English text", (lang) => {
  const d = DICTS[lang];
  beforeEach(() => window.localStorage.setItem(LANG_STORAGE_KEY, lang));

  it("dashboard", async () => {
    const data: Dashboard = {
      as_of: "2026-12-09", scope: "organization", active_cases: 17, active_specialists: 6, active_plans: 11, pending_activities: 23,
      overdue_activities: 4, completion_rate: 0.5, cases_requiring_review: [{ child_id: 3, case_code: "BRG-0003", display_name: "Learner C", reasons: [] }],
      recent_activity: [{ type: "milestone", at: "2026-12-08T05:00:00Z", case_code: "BRG-0003", text: "x" }],
    };
    mockApi({ ...authRoutes(meOf("admin")), "GET /dashboard": ok(data) });
    wrap(<DashboardPage />);
    expect(await screen.findByText(d["dash.titleOrg"])).toBeInTheDocument();
    expect(screen.getByText(d["dash.activeCases"])).toBeInTheDocument();
    expect(screen.getByText(d["dash.type.milestone"])).toBeInTheDocument();
    expect(englishLeaks(lang)).toEqual([]);
  });

  it("cases list and the new-case form", async () => {
    mockApi({ ...authRoutes(meOf("admin")), "GET /children": ok([child()]), "GET /users": ok([{ ...specialist, role: "specialist", is_active: true }]) });
    wrap(<CasesPage />);
    expect(await screen.findByText(d["cases.colPlan"])).toBeInTheDocument();
    expect(screen.getAllByText(d["status.case.active"]).length).toBeGreaterThan(0);
    await userEvent.setup().click(screen.getAllByRole("button", { name: d["cases.new"] })[0]);
    expect(await screen.findByText(d["cases.pseudoNote"])).toBeInTheDocument();
    expect(englishLeaks(lang)).toEqual([]);
  });

  it("case details and every tab a specialist sees", async () => {
    nav.params = { id: "1" };
    const prog: Progress = {
      child_id: 1, as_of: "2026-12-09", tasks: { total: 4, completed: 2, pending: 2, overdue: 1, completion_rate: 0.5 },
      goals: { total: 1, by_status: { in_progress: 1 }, milestones_reached: 0, needs_review: [{ goal_id: 10, title: "G", review_date: null, reason: "r" }] },
      milestone_history: [], weekly_completions: [{ week_start: "2026-12-07", completed: 2 }], observation_count: 3, recent_changes: [], notice: d["rep.disclaimer"],
    };
    const user = userEvent.setup();
    mockApi({
      ...authRoutes(meOf("specialist", 2)),
      "GET /children/1": ok(child()),
      "GET /plans": ok([plan()]),
      "GET /children/1/family-messages": ok([{ id: 1, kind: "question", content: "Hello", from: "Madina", activity_title: null, created_at: "2026-12-08T10:00:00Z", read_at: null }]),
      "GET /activities": ok([activity()]),
      "GET /observations": ok([{ id: 1, plan_id: 5, child_id: 1, goal_id: 10, goal_title: "G", session_date: "2026-12-01", activities_performed: null, observations: "Obs text", follow_up: null, created_at: "2026-12-01T10:00:00Z", specialist }]),
      "GET /children/1/progress": ok(prog),
    });
    wrap(<CasePage />);
    expect(await screen.findByText(d["case.profile"])).toBeInTheDocument();
    expect(await screen.findByText(d["fm.title"])).toBeInTheDocument();
    expect(englishLeaks(lang)).toEqual([]);
    for (const [label, sentinel] of [
      [d["case.tab.planGoals"], d["plan.goals"]],
      [d["case.tab.activities"], d["act.assignedTo"].replace("{name}", "Madina Abenova")],
      [d["case.tab.observations"], d["obs.record"]],
      [d["case.tab.progress"], d["prog.h1"]],
    ] as const) {
      await user.click(screen.getByRole("tab", { name: label }));
      expect((await screen.findAllByText(sentinel, { exact: false })).length).toBeGreaterThan(0);
      expect(englishLeaks(lang), label).toEqual([]);
    }
  });

  it("consent tab and edit forms for an administrator", async () => {
    nav.params = { id: "1" };
    const user = userEvent.setup();
    mockApi({
      ...authRoutes(meOf("admin")),
      "GET /children/1": ok(child({ consents: { data_processing: "granted", parent_portal_access: "withdrawn" } })),
      "GET /plans": ok([plan()]),
      "GET /children/1/family-messages": ok([]),
      "GET /children/1/consents": ok([{ id: 1, consent_type: "data_processing", status: "granted", granted_at: "2026-12-01T10:00:00Z", withdrawn_at: null, created_at: "2026-12-01T10:00:00Z", note: null }]),
      "GET /users": ok([{ ...specialist, role: "specialist", is_active: true }, { ...parentUser, role: "parent", is_active: true }]),
    });
    wrap(<CasePage />);
    await user.click(await screen.findByRole("tab", { name: d["case.tab.consent"] }));
    expect(await screen.findByText(d["consentTab.intro"])).toBeInTheDocument();
    expect(englishLeaks(lang)).toEqual([]);
    await user.click(screen.getByRole("tab", { name: d["case.tab.overview"] }));
    await user.click(await screen.findByRole("button", { name: d["ui.manage"] }));
    expect(await screen.findByText(d["case.manageTitle"])).toBeInTheDocument();
    expect(englishLeaks(lang)).toEqual([]);
  });

  it("people and audit", async () => {
    const events: AuditEvent[] = [
      { id: 1, action: "report.approve", entity_type: "report", entity_id: 7, child_id: 1, child_code: "BRG-0001", actor: specialist, detail: null, created_at: "2026-12-09T10:00:00Z" },
      { id: 2, action: "consent.withdrawn", entity_type: "child", entity_id: 1, child_id: 1, child_code: "BRG-0001", actor: parentUser, detail: null, created_at: "2026-12-09T11:00:00Z" },
    ];
    mockApi({ ...authRoutes(meOf("admin")), "GET /users": ok([{ ...specialist, role: "specialist", is_active: true }]), "GET /audit": ok(events) });
    const { unmount } = wrap(<PeoplePage />);
    expect(await screen.findByText(d["people.subtitle"])).toBeInTheDocument();
    expect(await screen.findByText(d["role.specialist"], { selector: "td" })).toBeInTheDocument();
    expect(englishLeaks(lang)).toEqual([]);
    unmount();
    wrap(<AuditPage />);
    expect(await screen.findByText(d["audit.action.report.approve"])).toBeInTheDocument();
    expect(screen.getByText(d["audit.action.consent.withdrawn"])).toBeInTheDocument();
    expect(englishLeaks(lang)).toEqual([]);
  });

  it("activities, including the feedback form", async () => {
    mockApi({ ...authRoutes(meOf("specialist", 2)), "GET /activities": ok([activity({ is_overdue: true })]) });
    wrap(<ActivitiesPage />);
    expect(await screen.findByText(d["acts.titleStaff"])).toBeInTheDocument();
    expect(await screen.findByText(d["act.overdue"], { selector: "span" })).toBeInTheDocument();
    await userEvent.setup().click(await screen.findByRole("button", { name: d["act.addFeedbackNamed"].replace("{title}", "Two-step game at breakfast") }));
    expect(await screen.findByText(d["act.fb.hint"])).toBeInTheDocument();
    expect(englishLeaks(lang)).toEqual([]);
  });

  it("specialist intelligence and the insight review dialog", async () => {
    nav.params = { id: "4" };
    const data = { ...intel, insights: [{ key: "gap:x", type: "data_gap" as const, title: "Gap title", summary: "Gap summary", period: { from: "2026-11-12", to: "2026-12-09" }, metric: null, evidence: [], caveat: "Gap caveat", review: null }] };
    mockApi({ ...authRoutes(meOf("specialist", 2)), "GET /children/4/intelligence": ok(data) });
    wrap(<IntelligencePage />);
    expect(await screen.findByText(d["int.title"])).toBeInTheDocument();
    expect(await screen.findByText(d["int.trend"])).toBeInTheDocument();
    expect(screen.getByText(d["int.type.data_gap"])).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: new RegExp(`^${d["int.inspect"]}: Gap title`) }));
    expect(await screen.findByLabelText(d["int.yourInterpretation"])).toBeInTheDocument();
    // Server-written narrative (title, summary, notice, definitions) comes from the API in the request language.
    // The fixture's notice and definitions are server text (the API returns them in the request language), so they are ignored here.
    const leaks = englishLeaks(lang, ["hub.overdue", "int.subtitleDefault", "rb.limit.timezone"]);
    expect(leaks).toEqual([]);
  });

  it("report list and the new-report chooser", async () => {
    nav.params = { id: "4" };
    mockApi({
      ...authRoutes(meOf("specialist", 2)),
      "GET /children/4/reports": ok([{ id: 7, title: "Support report", status: "draft", period: { from: "2026-11-12", to: "2026-12-09" }, created_by: "A", created_at: "2026-12-09T10:00:00+00:00", updated_at: "2026-12-09T10:00:00+00:00", approved_by: null, approved_at: null, shared_with_family: false, shared_at: null }]),
      "GET /children/4/intelligence": ok(intel),
    });
    wrap(<ReportsPage />);
    expect(await screen.findByText(d["rl.draftPrivate"])).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: d["rl.choose"] }));
    expect(await screen.findByText(d["rl.insightsLegend"])).toBeInTheDocument();
    expect(englishLeaks(lang)).toEqual([]);
  });

  it("report builder: draft, stale draft, approval dialog and an approved report", async () => {
    nav.params = { id: "4", reportId: "7" };
    const user = userEvent.setup();
    mockApi({ ...authRoutes(meOf("specialist", 2)), "GET /reports/7": ok(detail({ stale: false })) });
    const { unmount } = wrap(<ReportBuilderPage />);
    expect(await screen.findByText(d["rb.sec.activity"])).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: d["rb.reviewApprove"] }));
    expect(await screen.findByText(d["rb.ap.text"])).toBeInTheDocument();
    expect(englishLeaks(lang, ["int.noRecent"])).toEqual([]);
    unmount();
    mockApi({ ...authRoutes(meOf("specialist", 2)), "GET /reports/7": ok(detail({ stale: true })) });
    const second = wrap(<ReportBuilderPage />);
    expect(await screen.findByText(d["rb.staleAlert"], { exact: false })).toBeInTheDocument();
    second.unmount();
    mockApi({ ...authRoutes(meOf("admin")), "GET /reports/7": ok(detail({ status: "approved", can_edit: false, approved_by: "Aigerim Sadykova", approved_at: "2026-12-09T12:00:00+00:00", shared_with_family: true })) });
    wrap(<ReportBuilderPage />);
    expect(await screen.findByText(d["rb.sharedBadge"])).toBeInTheDocument();
    expect(englishLeaks(lang, ["int.noRecent"])).toEqual([]);
  });

  it("printable case summary", async () => {
    nav.params = { id: "1" };
    const stats = { total: 4, completed: 2, pending: 2, overdue: 1, completion_rate: 0.5 };
    const r: Report = {
      generated_at: "2026-12-09T10:00:00Z",
      case: { case_code: "BRG-0001", display_name: "Learner A", age_range: "6-8", status: "active", specialists: ["Aigerim"], consents: {} },
      plans: [{ id: 5, title: "Plan", description: null, status: "active", review_date: "2026-12-18", created_at: "2026-10-01T05:00:00Z", goals: [{ title: "G", status: "in_progress", expected_outcome: null, baseline: null, target_milestone: null, review_date: null, latest_milestone_note: null, latest_milestone_at: null }], activity_stats: stats }],
      overall: { tasks: stats, goals: { total: 1, by_status: {}, milestones_reached: 0, needs_review: [] } },
      recent_observations: [], disclaimer: "x",
    };
    mockApi({ ...authRoutes(meOf("specialist", 2)), "GET /children/1/report": ok(r) });
    wrap(<PrintReportPage />);
    expect(await screen.findByText(d["rep.overview"])).toBeInTheDocument();
    expect(screen.getByText(d["rep.disclaimer"])).toBeInTheDocument();
    expect(englishLeaks(lang)).toEqual([]);
  });

  it("generic errors use the selected language", async () => {
    mockApi({ ...authRoutes(meOf("admin")), "GET /dashboard": () => ({ status: 500, body: null }) });
    wrap(<DashboardPage />);
    expect(await screen.findByText(d["err.server"])).toBeInTheDocument();
    expect(screen.getByRole("button", { name: d["common.retry"] })).toBeInTheDocument();
    await waitFor(() => expect(englishLeaks(lang)).toEqual([]));
  });
});
