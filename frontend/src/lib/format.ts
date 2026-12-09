const TZ = "Asia/Almaty";
const LOCALES: Record<string, string> = { en: "en-GB", ru: "ru-RU", kk: "kk-KZ" };
let LOCALE = "en-GB";

/** Called by the i18n provider; dates are rendered in the selected language, always in Almaty time. */
export function setLocale(lang: string) {
  LOCALE = LOCALES[lang] ?? "en-GB";
}

/** Today's calendar date (YYYY-MM-DD) in Kazakhstan, matching the backend's definition of "today". */
export function todayAlmaty(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: TZ }).format(new Date());
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  // Date-only strings are calendar dates; avoid timezone shifts.
  const d = /^\d{4}-\d{2}-\d{2}$/.test(iso) ? new Date(`${iso}T12:00:00Z`) : new Date(iso);
  return d.toLocaleDateString(LOCALE, {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: /^\d{4}-\d{2}-\d{2}$/.test(iso) ? "UTC" : TZ,
  });
}

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString(LOCALE, {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: TZ,
  });
}

export function pct(rate: number | null | undefined): string {
  return rate === null || rate === undefined ? "—" : `${Math.round(rate * 100)}%`;
}

export const GOAL_STATUS_LABEL: Record<string, string> = {
  not_started: "Not started",
  in_progress: "In progress",
  milestone_reached: "Milestone documented",
  needs_review: "Needs review",
  discontinued: "Discontinued",
};
export const PLAN_STATUS_LABEL: Record<string, string> = {
  draft: "Draft",
  active: "Active",
  on_hold: "On hold",
  completed: "Completed",
  archived: "Archived",
};
export const ACTIVITY_STATUS_LABEL: Record<string, string> = {
  pending: "To do",
  in_progress: "In progress",
  completed: "Completed",
  cancelled: "Cancelled",
};
export const CASE_STATUS_LABEL: Record<string, string> = {
  active: "Active",
  paused: "Paused",
  closed: "Closed",
};
export const CONSENT_LABEL: Record<string, string> = {
  data_processing: "Data processing for support coordination",
  parent_portal_access: "Parent portal access",
};
export const ACTION_LABEL: Record<string, string> = {
  "auth.login": "Signed in",
  "auth.login_failed": "Failed sign-in",
  "access.denied": "Access denied",
  "child.create": "Case created",
  "child.update": "Case updated",
  "child.view": "Case viewed",
  "child.assign_specialists": "Specialists assigned",
  "child.associate_parents": "Parents associated",
  "consent.granted": "Consent granted",
  "consent.withdrawn": "Consent withdrawn",
  "plan.create": "Plan created",
  "plan.update": "Plan updated",
  "plan.status_change": "Plan status changed",
  "goal.create": "Goal created",
  "goal.update": "Goal updated",
  "goal.milestone": "Milestone documented",
  "activity.create": "Activity created",
  "activity.update": "Activity updated",
  "activity.complete": "Activity completed",
  "activity.reopen": "Activity reopened",
  "feedback.create": "Feedback submitted",
  "observation.create": "Observation recorded",
  "report.generate": "Report generated",
  "user.create": "User created",
  "user.update": "User updated",
};
