import { afterEach, describe, expect, it, vi } from "vitest";
import { fmtDate, fmtDateTime, pct, setLocale, todayAlmaty } from "@/lib/format";

afterEach(() => vi.useRealTimers());

describe("date helpers", () => {
  it("todayAlmaty uses the Kazakhstan calendar, not UTC", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-08T21:30:00Z")); // 02:30 on 9 Dec in Almaty (UTC+5)
    expect(todayAlmaty()).toBe("2026-12-09");
    vi.setSystemTime(new Date("2026-12-09T18:59:00Z")); // 23:59 on 9 Dec
    expect(todayAlmaty()).toBe("2026-12-09");
  });
  it("calendar dates do not shift with the viewer's timezone", () => {
    expect(fmtDate("2026-12-09")).toBe("9 Dec 2026");
    expect(fmtDate(null)).toBe("—");
  });
  it("never shows a fabricated rate", () => {
    expect(pct(null)).toBe("—");
    expect(pct(0)).toBe("0%");
    expect(pct(4 / 7)).toBe("57%");
  });
});

describe("locale-aware dates (regression: Kazakh month names)", () => {
  const sample = "2026-12-09T13:27:00Z"; // 18:27 in Almaty
  afterEach(() => {
    vi.restoreAllMocks();
    setLocale("en");
  });

  it.each([
    ["en", /^9 Dec 2026$/, /^9 Dec, 18:27$/],
    ["ru", /^9 дек\. 2026 г\.$/, /^9 дек\., 18:27$/],
    ["kk", /^2026 ж\. 9 жел\.$/, /^9 жел\., 18:27$/],
  ] as const)("%s shows a real month name, never a numeric placeholder", (lang, dateRe, timeRe) => {
    setLocale(lang);
    expect(fmtDate("2026-12-09")).toMatch(dateRe);
    expect(fmtDateTime(sample)).toMatch(timeRe);
    expect(fmtDate("2026-12-09")).not.toMatch(/M\d/);
  });

  it("covers every month in Kazakh and keeps Almaty midnight on the right calendar day", () => {
    setLocale("kk");
    for (let m = 1; m <= 12; m++) expect(fmtDate(`2026-${String(m).padStart(2, "0")}-15`)).toMatch(/\p{L}{3}/u);
    expect(fmtDate("2026-12-08T19:30:00Z")).toContain("9 жел.");
  });

  it("falls back to a Kazakh month table when the browser's ICU data prints M12", () => {
    const real = Intl.DateTimeFormat;
    vi.spyOn(Intl, "DateTimeFormat").mockImplementation(function (loc: string, opts: Intl.DateTimeFormatOptions) {
      const f = new real(loc, opts);
      if (loc !== "kk-KZ") return f;
      return {
        format: () => "M12 9",
        formatToParts: (d: Date) => f.formatToParts(d).map((p) => (p.type === "month" ? { ...p, value: "M12" } : p)),
      };
    } as unknown as typeof Intl.DateTimeFormat);
    setLocale("kk");
    expect(fmtDate("2026-12-09")).toBe("2026 ж. 9 жел.");
    expect(fmtDateTime(sample)).toBe("9 жел., 18:27");
  });
});
