"use client";

import { Fragment, createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { Key } from "@/locales/en";
import { LANG_STORAGE_KEY, api } from "./api";
import { useAuth } from "./auth";
import { setLocale } from "./format";
import { translate } from "./translate";
import type { Lang, Me } from "./types";

export { translate };

export const LANGS: { code: Lang; label: string }[] = [
  { code: "en", label: "English" },
  { code: "ru", label: "Русский" },
  { code: "kk", label: "Қазақша" },
];
export type TFn = (key: Key, vars?: Record<string, string | number>) => string;

interface I18n {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: TFn;
}
const Ctx = createContext<I18n>({ lang: "en", setLang: () => {}, t: (k, v) => translate("en", k, v) });

const isLang = (v: unknown): v is Lang => v === "en" || v === "ru" || v === "kk";

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const { me } = useAuth();
  const [lang, setLangState] = useState<Lang>("en");
  const explicit = useRef(false); // the user picked a language while signed out
  const synced = useRef<number | null>(null);

  useEffect(() => {
    try {
      const stored = window.localStorage.getItem(LANG_STORAGE_KEY);
      // eslint-disable-next-line react-hooks/set-state-in-effect
      if (isLang(stored)) setLangState(stored);
    } catch {
      /* storage unavailable */
    }
  }, []);

  // Signed in: the account's saved language wins, unless the user just chose one on the sign-in page.
  useEffect(() => {
    if (!me || synced.current === me.user.id) return;
    synced.current = me.user.id;
    if (explicit.current) {
      explicit.current = false;
      api<Me>("/auth/me/language", { method: "PATCH", body: { language: lang } }).catch(() => {});
    } else if (isLang(me.language)) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setLangState(me.language);
      try {
        window.localStorage.setItem(LANG_STORAGE_KEY, me.language);
      } catch {
        /* ignore */
      }
    }
  }, [me, lang]);

  useEffect(() => {
    if (!me) synced.current = null;
  }, [me]);

  const setLang = useCallback(
    (l: Lang) => {
      try {
        window.localStorage.setItem(LANG_STORAGE_KEY, l);
      } catch {
        /* ignore */
      }
      if (!me) {
        explicit.current = true;
        setLangState(l);
        return;
      }
      // Save first: the server localizes child tasks by the account language, and the remount below refetches them.
      api<Me>("/auth/me/language", { method: "PATCH", body: { language: l } })
        .catch(() => {})
        .finally(() => setLangState(l));
    },
    [me],
  );

  setLocale(lang);
  useEffect(() => {
    document.documentElement.lang = lang;
    // Next re-applies its static metadata title after hydration and on navigation, so set ours after that.
    const apply = () => {
      document.title = translate(lang, "app.title");
    };
    apply();
    const timer = window.setTimeout(apply, 300);
    const observer = new MutationObserver(() => {
      if (document.title !== translate(lang, "app.title")) apply();
    });
    const titleEl = document.querySelector("title");
    if (titleEl) observer.observe(titleEl, { childList: true, characterData: true, subtree: true });
    return () => {
      window.clearTimeout(timer);
      observer.disconnect();
    };
  }, [lang]);

  const value = useMemo<I18n>(() => ({ lang, setLang, t: (k, v) => translate(lang, k, v) }), [lang, setLang]);
  // Remount the subtree so that components that format dates at render time pick up the new language.
  return (
    <Ctx.Provider value={value}>
      <Fragment key={lang}>{children}</Fragment>
    </Ctx.Provider>
  );
}

export function useI18n(): I18n {
  return useContext(Ctx);
}

export function LanguageSelect({ className }: { className?: string }) {
  const { lang, setLang, t } = useI18n();
  return (
    <label className={className}>
      <span className="sr-only">{t("common.language")}</span>
      <select
        value={lang}
        onChange={(e) => setLang(e.target.value as Lang)}
        aria-label={t("common.language")}
        className="min-h-11 rounded-lg border border-line bg-surface px-2 text-sm"
      >
        {LANGS.map((l) => (
          <option key={l.code} value={l.code} lang={l.code}>
            {l.label}
          </option>
        ))}
      </select>
    </label>
  );
}
