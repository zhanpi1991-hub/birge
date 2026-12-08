import type { Activity, Child, Goal, Plan } from "@/lib/types";

export const specialist = { id: 2, full_name: "Aigerim Sadykova", email: "aigerim@birge.demo" };
export const parentUser = { id: 4, full_name: "Madina Abenova", email: "madina@birge.demo" };

export const goal = (over: Partial<Goal> = {}): Goal => ({
  id: 10, plan_id: 5, title: "Follows two-step instructions", description: null, expected_outcome: "Follows without prompt",
  baseline: "One-step with gesture", target_milestone: "4 of 5 opportunities", status: "in_progress", review_date: "2026-12-20",
  approved_for_parent: true, milestones: [], activity_counts: { total: 2, completed: 1 }, ...over,
});

export const activity = (over: Partial<Activity> = {}): Activity => ({
  id: 1, plan_id: 5, child_id: 1, child_code: "BRG-0001", goal_id: 10, goal_title: "Follows two-step instructions",
  title: "Two-step game at breakfast", instructions: "Give two short instructions.", assignee: parentUser, due_date: "2026-12-12",
  status: "pending", is_overdue: false, created_at: "2026-11-10T05:00:00Z", completed_at: null, feedback: [], ...over,
});

export const child = (over: Partial<Child> = {}): Child => ({
  id: 1, case_code: "BRG-0001", display_name: "Learner A", age_range: "6-8", status: "active", admin_notes: "note",
  specialists: [specialist], parents: [parentUser], active_plan: { id: 5, title: "Plan", status: "active", review_date: "2026-12-18" },
  consents: { data_processing: "granted", parent_portal_access: "granted" }, created_at: "2026-10-01T05:00:00Z", ...over,
});

export const plan = (over: Partial<Plan> = {}): Plan => ({
  id: 5, child_id: 1, child_code: "BRG-0001", title: "Communication plan", description: "Coordinated plan", status: "active",
  review_date: "2026-12-18", created_at: "2026-10-01T05:00:00Z", updated_at: "2026-10-01T05:00:00Z", specialists: [specialist],
  goals: [goal()], activities: [activity()], ...over,
});
