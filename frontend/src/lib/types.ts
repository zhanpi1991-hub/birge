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
  source: "ai" | "rules" | "safety";
  ai_available: boolean;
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

// ---- Specialist Intelligence (calculated from records; never a diagnosis)
export interface EvidenceItem {
  kind: "observation" | "activity" | "goal" | "milestone" | "plan";
  id: number;
  ref: string;
  date: string | null;
  label: string;
}
export interface InsightReviewOut {
  id: number;
  reviewed_by: string;
  reviewed_at: string;
  period_from: string;
  period_to: string;
  interpretation: string | null;
  follow_up: string | null;
  follow_up_due: string | null;
  follow_up_done: boolean;
  changed_since_review: boolean;
}
export interface Insight {
  key: string;
  type: "repeated_theme" | "frequently_incomplete" | "activity_change" | "insufficient_evidence" | "data_gap";
  title: string;
  summary: string;
  period: { from: string; to: string };
  metric: Record<string, number> | null;
  evidence: EvidenceItem[];
  caveat: string;
  review: InsightReviewOut | null;
}
export interface CompletionMetrics {
  due: number;
  completed: number;
  completed_on_time: number;
  completed_late: number;
  completed_after_period: number;
  not_completed: number;
  completed_without_timestamp: number;
  completion_rate: number | null;
  evidence: { due: EvidenceItem[] };
}
export interface SeriesPoint {
  start: string;
  end: string;
  due: number;
  completed: number;
}
export interface PeriodSummary {
  from: string;
  to: string;
  due: number;
  completed: number;
  completion_rate: number | null;
  observations: number;
  milestone_entries: number;
}
export interface IntelGoal {
  id: number;
  title: string;
  status: string;
  review_date: string | null;
  review_reason: string | null;
  recent_evidence: number;
  last_evidence: string | null;
  has_recent_evidence: boolean;
  milestones_in_period: { id: number; status: string; date: string; note: string }[];
}
export interface TimelineItem {
  kind: "observation" | "milestone";
  id: number;
  ref: string;
  date: string;
  goal_id: number | null;
  text: string;
  follow_up: string | null;
  status?: string;
}
export interface Intelligence {
  child: { id: number; case_code: string; display_name: string };
  as_of: string;
  period: { from: string; to: string; days: number };
  previous_period: { from: string; to: string; days: number };
  evidence_days: number;
  completion: CompletionMetrics;
  series: { granularity: "day" | "week"; points: SeriesPoint[] };
  overdue: { as_of: string; count: number; bands: Record<string, number>; items: (EvidenceItem & { days_overdue: number; goal_id: number | null })[] };
  comparison: {
    current: PeriodSummary;
    previous: PeriodSummary;
    completion_rate_difference: number | null;
    small_numbers: boolean;
    note: string;
  } | null;
  goals: IntelGoal[];
  timeline: TimelineItem[];
  insights: Insight[];
  definitions: Record<string, string>;
  notice: string;
  ai: { configured: boolean; provider: string; is_ai: boolean; message: string };
}
export interface Draft {
  kind: "summary" | "report_section" | "review_questions";
  title: string;
  text: string;
  items: string[];
  label: string;
  provider: string;
  is_ai: boolean;
  requires_approval: boolean;
  period: { from: string; to: string };
  evidence: EvidenceItem[];
}

// ---- Report builder and Parent Hub (Phase 5 and 6)
export type ConsentKind = "data_processing" | "parent_portal_access" | "child_space_access" | "ai_companion";
export type ConsentState = "granted" | "withdrawn" | "pending";

export interface FamilyChild {
  id: number;
  display_name: string;
  age_range: string | null;
  consents: Record<ConsentKind, ConsentState>;
  consent_history: { type: ConsentKind; status: ConsentState; at: string }[];
}
export interface FamilyMessage {
  id: number;
  kind: "observation" | "feedback" | "question";
  content: string;
  activity_title: string | null;
  created_at: string;
  seen_by_team: boolean;
}
export interface FamilyHub {
  child: { id: number; display_name: string; age_range: string | null };
  specialists: string[];
  last_updated: string | null;
  plan: { title: string; description: string | null; status: string; review_date: string | null } | null;
  goals: {
    id: number;
    title: string;
    description: string | null;
    expected_outcome: string | null;
    status: string;
    review_date: string | null;
    activities_total: number;
    activities_completed: number;
  }[];
  activities: { id: number; title: string; goal_title: string | null; due_date: string | null; status: string; completed_at: string | null }[];
  completion_history: { id: number; title: string; completed_at: string | null }[];
  activity_summary: { due_28: number; completed_28: number; overdue: number };
  reports: { id: number; title: string; period: { from: string; to: string }; approved_at: string; approved_by: string | null }[];
  help_requests: HelpRequestItem[];
  messages: FamilyMessage[];
  data_processing_granted: boolean;
}
export interface FamilyReport {
  id: number;
  shared_at: string | null;
  title: string;
  period: { from: string; to: string };
  approved_at: string;
  approved_by: string | null;
  summary: string | null;
  activity: { due: number; completed: number; completion_rate: number | null };
  goals: { id: number; title: string; status: string; activities_due: number; activities_completed: number; summary: string | null }[];
  follow_ups: { text: string; due: string | null }[];
  limitations: string[];
}

export interface ReportMeta {
  id: number;
  child_id: number;
  title: string;
  status: "draft" | "approved";
  period: { from: string; to: string };
  created_by: string;
  created_at: string;
  updated_at: string;
  approved_by: string | null;
  approved_at: string | null;
  shared_with_family: boolean;
  shared_at: string | null;
}
export interface ReportEvidence {
  kind: string;
  id: number;
  ref: string;
  date: string | null;
  label: string;
}
export interface ReportSnapshot {
  generated_at: string;
  period: { from: string; to: string; days: number };
  evidence_days: number;
  fingerprint: string;
  activity: {
    basis: "calculated";
    completion: CompletionMetrics;
    overdue_count: number;
    overdue_as_of: string;
    incomplete_in_period: ReportEvidence[];
    comparison: Intelligence["comparison"];
  };
  goals: {
    id: number;
    title: string;
    status: string;
    baseline: string | null;
    target: string | null;
    review_date: string | null;
    review_reason: string | null;
    recent_evidence: number;
    last_evidence: string | null;
    activities_due: number;
    activities_completed: number;
  }[];
  observations: { id: number; ref: string; date: string; goal_id: number | null; text: string; follow_up: string | null }[];
  milestones: { id: number; ref: string; date: string; goal_id: number; status: string; note: string }[];
  insights: {
    key: string;
    type: string;
    title: string;
    summary: string;
    caveat: string;
    evidence: ReportEvidence[];
    review: {
      reviewed_by: string;
      reviewed_at: string;
      interpretation: string | null;
      follow_up: string | null;
      follow_up_due: string | null;
      follow_up_done: boolean;
      changed_since_review: boolean;
    };
  }[];
  unreviewed_insight_count: number;
  missing: { code: string; title: string; summary: string; evidence: ReportEvidence[] }[];
  limitations: { code: string; text: string }[];
}
export interface ReportEdits {
  interpretation: string | null;
  limitations_note: string | null;
  family_summary: string | null;
  goal_texts: Record<string, { specialist?: string | null; family?: string | null }>;
  follow_ups: { text: string; due?: string | null; family_visible: boolean }[];
}
export interface ReportDetail extends ReportMeta {
  child: { id: number; case_code: string; display_name: string };
  evidence_days: number;
  selection: { goal_ids: number[]; observation_ids: number[]; milestone_ids: number[]; insight_keys: string[] };
  snapshot: ReportSnapshot;
  edits: ReportEdits;
  family_preview: Omit<FamilyReport, "id" | "shared_at">;
  can_edit: boolean;
  stale: boolean;
}
export interface StaffFamilyMessage {
  id: number;
  kind: FamilyMessage["kind"];
  content: string;
  from: string;
  activity_title: string | null;
  created_at: string;
  read_at: string | null;
}
