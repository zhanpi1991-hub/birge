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

/** Kazakh abbreviated months, used only when the browser's own ICU data has no Kazakh month names (it then prints "M12"). */
const KK_MONTHS_SHORT = ["қаң.", "ақп.", "нау.", "сәу.", "мам.", "мау.", "шіл.", "там.", "қыр.", "қаз.", "қар.", "жел."];

function parts(d: Date, tz: string, withTime: boolean) {
  const f = new Intl.DateTimeFormat(LOCALE, {
    day: "numeric",
    month: "short",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : { year: "numeric" }),
    timeZone: tz,
  } as Intl.DateTimeFormatOptions);
  return f.formatToParts(d);
}

/** True when the browser produced a real month name (letters), not a numeric placeholder such as "M12". */
function hasMonthName(ps: Intl.DateTimeFormatPart[]): boolean {
  const m = ps.find((p) => p.type === "month")?.value ?? "";
  return /\p{L}{3,}/u.test(m);
}

function render(d: Date, tz: string, withTime: boolean): string {
  const ps = parts(d, tz, withTime);
  if (LOCALE !== "kk-KZ" || hasMonthName(ps)) {
    return new Intl.DateTimeFormat(LOCALE, {
      day: "numeric",
      month: "short",
      ...(withTime ? { hour: "2-digit", minute: "2-digit" } : { year: "numeric" }),
      timeZone: tz,
    } as Intl.DateTimeFormatOptions).format(d);
  }
  // Fallback: day, month name, year (or time), built from numeric parts so no month name is hardcoded for other locales.
  const num = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "numeric", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: tz });
  const g = Object.fromEntries(num.formatToParts(d).map((p) => [p.type, p.value]));
  const head = `${Number(g.day)} ${KK_MONTHS_SHORT[Number(g.month) - 1]}`;
  return withTime ? `${head}, ${g.hour}:${g.minute}` : `${g.year} ж. ${head}`;
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  // Date-only strings are calendar dates; avoid timezone shifts.
  const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(iso);
  return render(dateOnly ? new Date(`${iso}T12:00:00Z`) : new Date(iso), dateOnly ? "UTC" : TZ, false);
}

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return render(new Date(iso), TZ, true);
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
