import { afterEach, describe, expect, it, vi } from "vitest";
import { fmtDate, pct, todayAlmaty } from "@/lib/format";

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
