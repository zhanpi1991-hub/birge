import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import CasesPage from "@/app/(app)/cases/page";
import DashboardPage from "@/app/(app)/dashboard/page";
import { ActivityForm, ActivityList } from "@/components/ActivityList";
import { PlanTab } from "@/components/case/PlanTab";
import { ConsentTab } from "@/components/case/ConsentTab";
import { AuthProvider } from "@/lib/auth";
import type { Dashboard } from "@/lib/types";
import { authRoutes, fail, meOf, mockApi, ok } from "./fakeApi";
import { activity, child, goal, parentUser, plan, specialist } from "./fixtures";

const wrap = (ui: React.ReactElement) => render(<AuthProvider>{ui}</AuthProvider>);

describe("dashboard", () => {
  it("shows exactly the metrics returned by the API", async () => {
    const data: Dashboard = {
      as_of: "2026-12-09", scope: "organization", active_cases: 17, active_specialists: 6, active_plans: 11,
      pending_activities: 23, overdue_activities: 4, completion_rate: 0.5,
      cases_requiring_review: [{ child_id: 3, case_code: "BRG-0003", display_name: "Learner C", reasons: ["Plan review due 2026-12-18"] }],
      recent_activity: [{ type: "milestone", at: "2026-12-08T05:00:00Z", case_code: "BRG-0003", text: "Milestone documented for 'Greets peers'" }],
    };
    mockApi({ ...authRoutes(meOf("admin")), "GET /dashboard": ok(data) });
    wrap(<DashboardPage />);
    const tile = async (label: string) => (await screen.findByText(label)).parentElement!;
    expect(await tile("Active cases")).toHaveTextContent("17");
    expect(await tile("Active specialists")).toHaveTextContent("6");
    expect(await tile("Pending activities")).toHaveTextContent("23");
    expect(await tile("Overdue")).toHaveTextContent("4");
    expect(await tile("Completion rate")).toHaveTextContent("50%");
    expect(screen.getByRole("link", { name: /BRG-0003/ })).toHaveAttribute("href", "/cases/3");
    expect(screen.getByText("Plan review due 2026-12-18")).toBeInTheDocument();
    expect(screen.getByText("Milestone documented for 'Greets peers'")).toBeInTheDocument();
  });

  it("parents cannot open it, and a failing API shows a retryable error", async () => {
    mockApi({ ...authRoutes(meOf("parent")) });
    const { unmount } = wrap(<DashboardPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("do not have access");
    unmount();
    mockApi({ ...authRoutes(meOf("admin")), "GET /dashboard": fail(500, { detail: "Internal server error" }) });
    wrap(<DashboardPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Internal server error");
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});

describe("administrator creates a case", () => {
  it("submits the entered profile with chosen specialists and parents", async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      ...authRoutes(meOf("admin")),
      "GET /children": ok([]),
      "GET /users": ok([
        { ...specialist, role: "specialist", is_active: true },
        { ...parentUser, role: "parent", is_active: true },
      ]),
      "POST /children": ({ body }) => ({ status: 201, body: { ...child(), ...(body as object) } }),
    });
    wrap(<CasesPage />);
    expect(await screen.findByText("No cases found")).toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: "New case" })[0]);
    const dialog = await screen.findByRole("dialog", { name: "New case" });
    await user.type(within(dialog).getByLabelText("Case code"), "BRG-0100");
    await user.type(within(dialog).getByLabelText("Display name (pseudonym)"), "Learner Z");
    await user.type(within(dialog).getByLabelText("Age range"), "6-8");
    await user.click(await within(dialog).findByLabelText("Aigerim Sadykova"));
    await user.click(within(dialog).getByLabelText("Madina Abenova"));
    await user.click(within(dialog).getByRole("button", { name: "Create case" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    const post = calls.find((c) => c.method === "POST" && c.path === "/children")!;
    expect(post.body).toMatchObject({ case_code: "BRG-0100", display_name: "Learner Z", age_range: "6-8", specialist_ids: [2], parent_ids: [4] });
    expect(calls.filter((c) => c.method === "GET" && c.path === "/children").length).toBe(2); // list reloaded
  });

  it("keeps the dialog open and shows the server's validation message", async () => {
    const user = userEvent.setup();
    mockApi({
      ...authRoutes(meOf("admin")),
      "GET /children": ok([]),
      "GET /users": ok([]),
      "POST /children": fail(409, { detail: "This case code is already in use" }),
    });
    wrap(<CasesPage />);
    await user.click((await screen.findAllByRole("button", { name: "New case" }))[0]);
    const dialog = await screen.findByRole("dialog");
    await user.type(within(dialog).getByLabelText("Case code"), "BRG-0001");
    await user.type(within(dialog).getByLabelText("Display name (pseudonym)"), "Dup");
    await user.click(within(dialog).getByRole("button", { name: "Create case" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("already in use");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("only administrators get the New case action", async () => {
    mockApi({ ...authRoutes(meOf("specialist")), "GET /children": ok([child()]) });
    wrap(<CasesPage />);
    expect(await screen.findByRole("link", { name: "BRG-0001" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "New case" })).not.toBeInTheDocument();
  });
});

describe("specialist creates and assigns an activity", () => {
  it("posts the activity to the plan with goal, assignee and due date", async () => {
    const user = userEvent.setup();
    const onDone = vi.fn();
    const onClose = vi.fn();
    const calls = mockApi({ "POST /plans/5/activities": ({ body }) => ({ status: 201, body: { ...activity(), ...(body as object) } }) });
    render(<ActivityForm planId={5} people={[specialist, parentUser]} goals={[goal()]} onClose={onClose} onDone={onDone} />);
    await user.type(screen.getByLabelText("Title"), "Story time labelling");
    await user.type(screen.getByLabelText("Instructions"), "Name feelings in a picture book.");
    await user.selectOptions(screen.getByLabelText("Related goal"), "10");
    await user.selectOptions(screen.getByLabelText("Assigned to"), "4");
    await user.type(screen.getByLabelText("Due date"), "2026-12-15");
    await user.click(screen.getByRole("button", { name: "Create activity" }));
    await waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(calls[0].body).toEqual({
      title: "Story time labelling", instructions: "Name feelings in a picture book.", goal_id: 10, assignee_id: 4, due_date: "2026-12-15",
    });
    expect(onClose).toHaveBeenCalled();
  });
});

describe("parent activity workflow", () => {
  const list = (acts = [activity(), activity({ id: 2, title: "Specialist-only task", assignee: specialist })]) => {
    const onChange = vi.fn();
    mockApi({
      ...authRoutes(meOf("parent", 4, "Madina Abenova")),
      "POST /activities/1/complete": ok({}),
      "POST /activities/1/feedback": ({ body }) => ({ status: 201, body }),
    });
    const utils = wrap(<ActivityList activities={acts} onChange={onChange} />);
    return { onChange, ...utils };
  };

  it("can complete only their own activities", async () => {
    const user = userEvent.setup();
    const { onChange } = list();
    const mine = await screen.findByTestId("activity-1");
    expect(within(mine).getByRole("button", { name: /Mark "Two-step game at breakfast" as completed/ })).toBeInTheDocument();
    const other = screen.getByTestId("activity-2");
    expect(within(other).queryByRole("button", { name: /as completed/ })).not.toBeInTheDocument();
    await user.click(within(mine).getByRole("button", { name: /as completed/ }));
    await waitFor(() => expect(onChange).toHaveBeenCalled());
    expect((fetch as unknown as { mock: { calls: unknown[][] } }).mock.calls.some((c) => String(c[0]).endsWith("/activities/1/complete"))).toBe(true);
  });

  it("submits feedback that the specialist will see", async () => {
    const user = userEvent.setup();
    const { onChange } = list();
    await user.click(await screen.findByRole("button", { name: /Add feedback to "Two-step game at breakfast"/ }));
    const dialog = await screen.findByRole("dialog");
    await user.type(within(dialog).getByLabelText("How did it go?"), "Loved it, needed one repeat.");
    await user.click(within(dialog).getByRole("button", { name: "Submit feedback" }));
    await waitFor(() => expect(onChange).toHaveBeenCalled());
    const call = (fetch as unknown as { mock: { calls: [string, RequestInit][] } }).mock.calls.find((c) => c[0].endsWith("/feedback"))!;
    expect(JSON.parse(call[1].body as string)).toEqual({ content: "Loved it, needed one repeat." });
  });

  it("shows overdue and completed states from the data; admins get no action buttons", async () => {
    mockApi(authRoutes(meOf("admin")));
    wrap(<ActivityList activities={[activity({ id: 3, is_overdue: true, due_date: "2026-12-01" }), activity({ id: 4, status: "completed", completed_at: "2026-12-05T10:00:00Z" })]} onChange={() => {}} />);
    expect(await screen.findByText("Overdue")).toBeInTheDocument();
    expect(screen.getByText(/Completed 5 Dec/)).toBeInTheDocument();
    // administrators can read activities but not complete them or leave feedback
    expect(screen.queryByRole("button", { name: /as completed|Add feedback/ })).not.toBeInTheDocument();
  });
});

describe("specialist documents a milestone", () => {
  it("records a documented status and note, separate from activity completion", async () => {
    const user = userEvent.setup();
    const reload = vi.fn();
    const calls = mockApi({
      ...authRoutes(meOf("specialist", 2, "Aigerim Sadykova")),
      "POST /goals/10/milestones": ok({}),
    });
    wrap(<PlanTab child={child()} plans={[plan()]} role="specialist" reload={reload} />);
    expect(await screen.findByText(/does not by itself change the milestone status/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Document milestone for Follows two-step/ }));
    const dialog = await screen.findByRole("dialog");
    await user.selectOptions(within(dialog).getByLabelText("Goal status"), "milestone_reached");
    await user.type(within(dialog).getByLabelText("What was observed?"), "Followed 4 of 5 two-step instructions.");
    await user.click(within(dialog).getByRole("button", { name: "Save milestone" }));
    await waitFor(() => expect(reload).toHaveBeenCalled());
    expect(calls.find((c) => c.path === "/goals/10/milestones")!.body).toEqual({
      status: "milestone_reached", note: "Followed 4 of 5 two-step instructions.", next_review_date: null,
    });
  });

  it("parents and admins get no editing controls; plan creation is blocked without consent", async () => {
    mockApi(authRoutes(meOf("parent")));
    const { unmount } = wrap(<PlanTab child={child()} plans={[plan()]} role="parent" reload={() => {}} />);
    expect(await screen.findByText("Communication plan")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Document milestone/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add goal" })).not.toBeInTheDocument();
    unmount();
    mockApi(authRoutes(meOf("specialist")));
    wrap(<PlanTab child={child({ consents: { data_processing: "pending", parent_portal_access: "granted" } })} plans={[]} role="specialist" reload={() => {}} />);
    expect(await screen.findByText(/consent must be granted/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create support plan" })).not.toBeInTheDocument();
  });
});

describe("consent", () => {
  it("a parent grants portal consent and the change is sent to the API", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    const calls = mockApi({
      ...authRoutes(meOf("parent")),
      "GET /children/1/consents": ok([{ id: 1, consent_type: "parent_portal_access", status: "pending", granted_at: null, withdrawn_at: null, created_at: "2026-12-01T05:00:00Z", note: null }]),
      "POST /children/1/consents": ok({}),
    });
    wrap(<ConsentTab child={child({ consents: { data_processing: "granted", parent_portal_access: "pending" } })} role="parent" onChange={onChange} />);
    await user.click(await screen.findByRole("button", { name: "Grant consent: Parent portal access" }));
    await waitFor(() => expect(onChange).toHaveBeenCalled());
    expect(calls.find((c) => c.method === "POST")!.body).toEqual({ consent_type: "parent_portal_access", status: "granted" });
    expect(screen.getByRole("button", { name: "Withdraw consent: Parent portal access" })).toBeDisabled();
  });
});

describe("empty plan state wording follows the viewer's role", () => {
  it("administrators are not told to wait for 'your specialist'", async () => {
    mockApi(authRoutes(meOf("admin")));
    const pending = child({ consents: { data_processing: "pending", parent_portal_access: "granted" } });
    const { unmount } = wrap(<PlanTab child={pending} plans={[]} role="admin" reload={() => {}} />);
    expect(await screen.findByText(/Record data-processing consent on the Consent tab/)).toBeInTheDocument();
    expect(screen.queryByText(/your specialist/)).not.toBeInTheDocument();
    unmount();
    wrap(<PlanTab child={child()} plans={[]} role="admin" reload={() => {}} />);
    expect(await screen.findByText(/assigned specialist can create/)).toBeInTheDocument();
  });

  it("parents keep the family-facing wording", async () => {
    mockApi(authRoutes(meOf("parent")));
    wrap(<PlanTab child={child()} plans={[]} role="parent" reload={() => {}} />);
    expect(await screen.findByText(/once your specialist shares it/)).toBeInTheDocument();
  });
});
