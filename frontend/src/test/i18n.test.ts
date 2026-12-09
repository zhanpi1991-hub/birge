import { describe, expect, it } from "vitest";
import { en } from "@/locales/en";
import { kk } from "@/locales/kk";
import { ru } from "@/locales/ru";
import { fmtDate, setLocale } from "@/lib/format";
import { translate } from "@/lib/i18n";

describe("localization", () => {
  it("every language defines exactly the English keys with no empty strings", () => {
    const keys = Object.keys(en).sort();
    for (const d of [ru, kk]) {
      expect(Object.keys(d).sort()).toEqual(keys);
      expect(Object.values(d).every((v) => v.trim().length > 0)).toBe(true);
    }
  });

  it("keeps placeholders identical across languages", () => {
    const ph = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort().join(",");
    for (const k of Object.keys(en) as (keyof typeof en)[]) {
      expect(ph(ru[k]), k).toBe(ph(en[k]));
      expect(ph(kk[k]), k).toBe(ph(en[k]));
    }
  });

  it("interpolates variables and falls back to English for unknown languages", () => {
    expect(translate("ru", "child.hi", { name: "Аян" })).toBe("Привет, Аян!");
    expect(translate("kk", "child.step", { i: 1, n: 3 })).toBe("3 ішінен 1-қадам");
    expect(translate("fr" as "en", "child.done")).toBe("Done");
  });

  it("formats dates in the selected locale, in Almaty time", () => {
    setLocale("en");
    const a = fmtDate("2026-03-05T10:00:00Z");
    setLocale("ru");
    const b = fmtDate("2026-03-05T10:00:00Z");
    setLocale("en");
    expect(a).not.toBe(b);
    expect(b).toMatch(/2026/);
  });
});
