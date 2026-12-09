import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import IntelligencePage from "@/app/(app)/cases/[id]/intelligence/page";
import { BandBars, ComparisonBars, TrendChart } from "@/components/intelligence/charts";
import { AuthProvider } from "@/lib/auth";
import { I18nProvider } from "@/lib/i18n";
import { authRoutes, fail, meOf, mockApi, ok } from "./fakeApi";
import { draft, intel } from "./fixtures-reports";
import { nav } from "./setup";

const wrap = () =>
  render(
    <AuthProvider>
      <I18nProvider>
        <IntelligencePage />
      </I18nProvider>
    </AuthProvider>,
  );

describe("intelligence charts", () => {
  it("TrendChart gives every value in a table, a legend that is not colour-only, and an empty state", () => {
    const { unmount } = render(<TrendChart points={intel.series.points} granularity="week" title="Due and completed" description="Per week" />);
    const table = screen.getByRole("table");
    expect(within(table).getAllByRole("row")).toHaveLength(3);
    expect(within(table).getByText("7")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Legend" })).toHaveTextContent("Due (by due date)");
    expect(screen.getByRole("group", { name: /16 Nov.*: Due: 7, Completed: 4/ })).toBeInTheDocument();
    unmount();
    render(<TrendChart points={[{ start: "2026-12-01", end: "2026-12-01", due: 0, completed: 0 }]} granularity="day" title="t" description="d" />);
    expect(screen.getByText(/No activities were due or completed/)).toBeInTheDocument();
  });

  it("ComparisonBars prints counts and says n/a rather than inventing a rate", () => {
    render(<ComparisonBars current={intel.comparison!.current} previous={{ ...intel.comparison!.previous, due: 0, completed: 0, completion_rate: null }} title="Share" description="d" />);
    expect(screen.getByText("6 of 10 · 60%")).toBeInTheDocument();
    expect(screen.getByText("No activities due")).toBeInTheDocument();
  });

  it("BandBars prints each value", () => {
    render(<BandBars bands={{ "1-3 days": 2, "15+ days": 0 }} title="Days overdue" description="d" />);
    expect(screen.getByText("1-3 days").parentElement).toHaveTextContent("2");
  });
});

describe("intelligence page", () => {
  it("shows figures, definitions, evidence-backed insights, and empty-safe sections", async () => {
    nav.params = { id: "4" };
    mockApi({ ...authRoutes(meOf("specialist")), "GET /children/4/intelligence": ok(intel) });
    wrap();
    expect(await screen.findByText("BRG-0001 · Learner A")).toBeInTheDocument();
    expect(screen.getByText("6 (60%)")).toBeInTheDocument();
    expect(screen.getByText(/Nothing on this page is a diagnosis/)).toBeInTheDocument();
    expect(screen.getByText("No recent records")).toBeInTheDocument();
    expect(screen.getByText("Review: Review date 2026-12-01 reached")).toBeInTheDocument();
    expect(screen.getByText(/Fewer than 5 activities were due/)).toBeInTheDocument();
    expect(screen.getByText("1 record(s) · 12 Nov 2026 – 9 Dec 2026")).toBeInTheDocument();
    expect(screen.getByText("Follow-up: Call the family")).toBeInTheDocument();
  });

  it("applies filters to the request and blocks an invalid range", async () => {
    const user = userEvent.setup();
    nav.params = { id: "4" };
    const calls = mockApi({ ...authRoutes(meOf("admin")), "GET /children/4/intelligence": ok(intel) });
    wrap();
    await screen.findByText("BRG-0001 · Learner A");
    await user.click(screen.getByRole("button", { name: "Last 7 days" }));
    await waitFor(() => expect(calls.filter((c) => c.path === "/children/4/intelligence")).toHaveLength(2));
    const last = calls.filter((c) => c.path === "/children/4/intelligence").at(-1)!;
    expect(last.method).toBe("GET");
    await user.clear(screen.getByLabelText("From"));
    await user.type(screen.getByLabelText("From"), "2026-12-30");
    await user.clear(screen.getByLabelText("To"));
    await user.type(screen.getByLabelText("To"), "2026-12-01");
    expect(screen.getByRole("button", { name: "Apply" })).toBeDisabled();
    expect(screen.getByRole("alert")).toHaveTextContent("start date must not be after the end date");
  });

  it("lets the specialist inspect the evidence, then review with an interpretation and follow-up", async () => {
    const user = userEvent.setup();
    nav.params = { id: "4" };
    const calls = mockApi({
      ...authRoutes(meOf("specialist")),
      "GET /children/4/intelligence": ok(intel),
      "POST /children/4/insights/review": ok({ id: 1 }),
    });
    wrap();
    await user.click(await screen.findByRole("button", { name: /Inspect: “transition”/ }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Hard transition after the break")).toBeInTheDocument();
    expect(within(dialog).getByText(/Period used: 12 Nov 2026 – 9 Dec 2026/)).toBeInTheDocument();
    expect(within(dialog).getByText(/Reviewing never changes goals, plans or activities/)).toBeInTheDocument();
    await user.type(within(dialog).getByLabelText(/Your interpretation/), "Known schedule change");
    await user.type(within(dialog).getByLabelText(/Follow-up action/), "Ask the family");
    await user.type(within(dialog).getByLabelText("Follow-up due date"), "2026-12-20");
    await user.click(within(dialog).getByRole("button", { name: "Mark as reviewed" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/children/4/insights/review")).toBe(true));
    const post = calls.find((c) => c.path === "/children/4/insights/review")!;
    expect(post.body).toEqual({
      insight_key: "theme:transition",
      period_from: "2026-11-12",
      period_to: "2026-12-09",
      evidence_days: 21,
      interpretation: "Known schedule change",
      follow_up: "Ask the family",
      follow_up_due: "2026-12-20",
    });
    expect(calls.filter((c) => c.method === "POST").every((c) => !/goals|plans|activities/.test(c.path))).toBe(true);
  });

  it("is read-only for administrators", async () => {
    const user = userEvent.setup();
    nav.params = { id: "4" };
    mockApi({ ...authRoutes(meOf("admin")), "GET /children/4/intelligence": ok(intel) });
    wrap();
    await user.click(await screen.findByRole("button", { name: /Inspect/ }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).queryByRole("button", { name: "Mark as reviewed" })).not.toBeInTheDocument();
    expect(within(dialog).getByText(/Only the assigned specialist can review/)).toBeInTheDocument();
    expect(screen.getByText(/Only the assigned specialist can generate and approve drafts/)).toBeInTheDocument();
  });

  it("labels drafts as drafts, never saves them on generation, and saves privately only on approval", async () => {
    const user = userEvent.setup();
    nav.params = { id: "4" };
    const calls = mockApi({
      ...authRoutes(meOf("specialist")),
      "GET /children/4/intelligence": ok(intel),
      "POST /children/4/drafts": ok(draft),
      "POST /children/4/drafts/approve": ok({ id: 1 }),
    });
    wrap();
    expect(await screen.findByText(/No AI provider is configured/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Summarise observations" }));
    expect(await screen.findByText(/DRAFT — Calculated draft/)).toHaveTextContent("Not AI-generated");
    expect(calls.some((c) => c.path.endsWith("/approve"))).toBe(false);
    const box = screen.getByLabelText("Edit before approving");
    await user.clear(box);
    await user.type(box, "My edited text");
    await user.click(screen.getByRole("button", { name: "Approve and save privately" }));
    expect(await screen.findByText(/private note. It is not shared with the family/)).toBeInTheDocument();
    expect(calls.find((c) => c.path.endsWith("/approve"))!.body).toEqual({ kind: "summary", content: "My edited text", from_draft: true });
  });

  it("shows the server's message when the case cannot be read", async () => {
    nav.params = { id: "4" };
    mockApi({ ...authRoutes(meOf("specialist")), "GET /children/4/intelligence": fail(404, { detail: "Case not found" }) });
    wrap();
    expect(await screen.findByText("Case not found")).toBeInTheDocument();
  });

  it("is not available to parents or children", async () => {
    nav.params = { id: "4" };
    mockApi({ ...authRoutes(meOf("parent")) });
    wrap();
    expect(await screen.findByText("You do not have access to this page.")).toBeInTheDocument();
  });
});
