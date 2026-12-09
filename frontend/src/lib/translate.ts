import { en, type Key } from "@/locales/en";
import { kk } from "@/locales/kk";
import { ru } from "@/locales/ru";
import type { Lang } from "./types";

const DICTS: Record<Lang, Record<Key, string>> = { en, ru, kk };

/** Looks a key up in the language's dictionary (English is the fallback) and fills {placeholders}. */
export function translate(lang: Lang | string, key: Key, vars?: Record<string, string | number>): string {
  const raw = DICTS[lang as Lang]?.[key] ?? en[key] ?? key;
  return vars ? raw.replace(/\{(\w+)\}/g, (_, k) => (k in vars ? String(vars[k]) : `{${k}}`)) : raw;
}
