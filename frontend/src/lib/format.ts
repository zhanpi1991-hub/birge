import { en, type Key } from "@/locales/en";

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

/** Translation keys for server codes. Use with the `label` helper: label(t, GOAL_STATUS, status). */
export const GOAL_STATUS = (s: string) => `status.goal.${s}`;
export const PLAN_STATUS = (s: string) => `status.plan.${s}`;
export const ACTIVITY_STATUS = (s: string) => `status.activity.${s}`;
export const CASE_STATUS = (s: string) => `status.case.${s}`;
export const CONSENT_NAME = (s: string) => `consent.name.${s}`;
export const CONSENT_STATE = (s: string) => `consent.state.${s}`;
export const AUDIT_ACTION = (s: string) => `audit.action.${s}`;

/** Translates a server code; an unknown code is shown as-is rather than hidden or mistranslated. */
export function label(t: (k: Key) => string, make: (code: string) => string, code: string): string {
  const key = make(code) as Key;
  return key in en ? t(key) : code;
}
