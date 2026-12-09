export type Role = "admin" | "specialist" | "parent" | "child";
export type Lang = "en" | "ru" | "kk";
export type ChildStatus = "active" | "paused" | "closed";
export type PlanStatus = "draft" | "active" | "on_hold" | "completed" | "archived";
export type GoalStatus =
  | "not_started"
  | "in_progress"
  | "milestone_reached"
  | "needs_review"
  | "discontinued";
export type ActivityStatus = "pending" | "in_progress" | "completed" | "cancelled";

export interface UserBrief {
  id: number;
  full_name: string;
  email: string;
}
export interface UserOut extends UserBrief {
  role: Role;
  is_active: boolean;
}
export interface Me {
  user: UserBrief;
  role: Role;
  organization: { id: number; name: string };
  language?: Lang;
}

export interface PlanBrief {
  id: number;
  title: string;
  status: PlanStatus;
  review_date: string | null;
}
export interface Child {
  id: number;
  case_code: string;
  display_name: string;
  age_range: string | null;
  status: ChildStatus;
  admin_notes: string | null;
  specialists: UserBrief[];
  parents: UserBrief[];
  active_plan: PlanBrief | null;
  consents: Record<string, string>;
  created_at: string;
}
export interface Consent {
  id: number;
  consent_type: "data_processing" | "parent_portal_access";
  status: "pending" | "granted" | "withdrawn";
  granted_at: string | null;
  withdrawn_at: string | null;
  created_at: string;
  note: string | null;
}

export interface Milestone {
  id: number;
  status: GoalStatus;
  note: string;
  recorded_at: string;
  recorded_by: UserBrief;
}
export interface Goal {
  id: number;
  plan_id: number;
  title: string;
  description: string | null;
  expected_outcome: string | null;
  baseline: string | null;
  target_milestone: string | null;
  status: GoalStatus;
  review_date: string | null;
  approved_for_parent: boolean;
  milestones: Milestone[];
  activity_counts: { total: number; completed: number } | null;
}
export interface Feedback {
  id: number;
  content: string;
  created_at: string;
  author: UserBrief;
}
export interface Activity {
  id: number;
  plan_id: number;
  child_id: number;
  child_code: string;
  goal_id: number | null;
  goal_title: string | null;
  title: string;
  instructions: string | null;
  assignee: UserBrief | null;
  due_date: string | null;
  status: ActivityStatus;
  is_overdue: boolean;
  created_at: string;
  completed_at: string | null;
  feedback: Feedback[];
}
export interface Plan {
  id: number;
  child_id: number;
  child_code: string;
  title: string;
  description: string | null;
  status: PlanStatus;
  review_date: string | null;
  created_at: string;
  updated_at: string;
  specialists: UserBrief[];
  goals: Goal[];
  activities: Activity[];
}
export interface Observation {
  id: number;
  plan_id: number;
  child_id: number;
  goal_id: number | null;
  goal_title: string | null;
  session_date: string;
  activities_performed: string | null;
  observations: string;
  follow_up: string | null;
  created_at: string;
  specialist: UserBrief;
}

export interface TaskStats {
  total: number;
  completed: number;
  pending: number;
  overdue: number;
  completion_rate: number | null;
}
export interface Progress {
  child_id: number;
  as_of: string;
  tasks: TaskStats;
  goals: {
    total: number;
    by_status: Record<string, number>;
    milestones_reached: number;
    needs_review: { goal_id: number; title: string; review_date: string | null; reason: string }[];
  };
  milestone_history: {
    goal_id: number;
    goal_title: string;
    status: GoalStatus;
    note: string;
    recorded_at: string;
    recorded_by: string;
  }[];
  weekly_completions: { week_start: string; completed: number }[];
  observation_count: number | null;
  recent_changes: { type: string; at: string; text: string }[];
  notice: string;
}
export interface Dashboard {
  as_of: string;
  scope: "organization" | "assigned_cases";
  active_cases: number;
  active_specialists: number;
  active_plans: number;
  pending_activities: number;
  overdue_activities: number;
  completion_rate: number | null;
  cases_requiring_review: { child_id: number; case_code: string; display_name: string; reasons: string[] }[];
  recent_activity: { type: string; at: string; case_code: string; text: string }[];
}
export interface AuditEvent {
  id: number;
  action: string;
  entity_type: string | null;
  entity_id: number | null;
  child_id: number | null;
  child_code: string | null;
  actor: UserBrief | null;
  detail: Record<string, unknown> | null;
  created_at: string;
}
export interface Report {
  generated_at: string;
  case: {
    case_code: string;
    display_name: string;
    age_range: string | null;
    status: string;
    specialists: string[];
    consents: Record<string, string>;
  };
  plans: {
    id: number;
    title: string;
    description: string | null;
    status: PlanStatus;
    review_date: string | null;
    created_at: string;
    goals: {
      title: string;
      status: GoalStatus;
      expected_outcome: string | null;
      baseline: string | null;
      target_milestone: string | null;
      review_date: string | null;
      latest_milestone_note: string | null;
      latest_milestone_at: string | null;
    }[];
    activity_stats: TaskStats;
  }[];
  overall: { tasks: TaskStats; goals: Progress["goals"] };
  recent_observations: {
    session_date: string;
    specialist: string;
    goal_title: string | null;
    observations: string;
    follow_up: string | null;
  }[];
  disclaimer: string;
}

// ---- Child space
export type Feeling = "happy" | "calm" | "tired" | "worried" | "upset";
export interface ChildTask {
  id: number;
  title: string;
  icon: string | null;
  time_of_day: "morning" | "afternoon" | "evening" | null;
  status: string;
  done: boolean;
  carried_over: boolean;
  step_count: number;
}
export interface ChildTaskDetail extends ChildTask {
  steps: string[];
  instructions: string | null;
}
export interface ChildReminder {
  kind: "now" | "later" | "waiting";
  task_id: number;
  title: string;
  time_of_day: string | null;
}
export interface ChildBadge {
  key: string;
  earned: boolean;
  threshold: number;
  value: number;
}
export interface ChildAchievements {
  completed_total: number;
  completed_today: number;
  streak_days: number;
  badges: ChildBadge[];
}
export interface ChildHelp {
  id: number;
  target: "parent" | "specialist";
  status: "open" | "acknowledged" | "resolved";
  created_at: string;
}
export interface ChildHome {
  as_of: string;
  display_name: string;
  language: string;
  schedule: ChildTask[];
  later_count: number;
  reminders: ChildReminder[];
  checkin_today: Feeling | null;
  open_help: ChildHelp[];
  achievements: ChildAchievements;
  milo_enabled: boolean;
}
export interface MiloReply {
  intent: string;
  text: string;
  action: "open_task" | "offer_help" | null;
  task_id: number | null;
  safety: boolean;
  disclosure: string;
}

// ---- Help-request inbox (adults)
export interface HelpRequestItem {
  id: number;
  child_id: number;
  child_code: string;
  child_name: string;
  target: "parent" | "specialist";
  status: "open" | "acknowledged" | "resolved";
  activity_title: string | null;
  created_at: string;
  acknowledged_at: string | null;
  resolved_at: string | null;
}
