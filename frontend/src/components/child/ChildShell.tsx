"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { LanguageSelect, useI18n } from "@/lib/i18n";
import type { ChildHelp } from "@/lib/types";
import { DemoSwitcher } from "../DemoSwitcher";
import { Alert, Loading, Modal, cx } from "../ui";

/** Predictable child layout: header (help + language + sign out), content, large bottom navigation. */
export function ChildShell({ children }: { children: React.ReactNode }) {
  const { me, loading, logout } = useAuth();
  const { t } = useI18n();
  const router = useRouter();
  const path = usePathname();
  const [helpOpen, setHelpOpen] = useState(false);

  useEffect(() => {
    if (loading) return;
    if (!me) router.replace("/login");
    else if (me.role !== "child") router.replace("/");
  }, [loading, me, router]);

  if (loading || !me || me.role !== "child") return <Loading label={t("common.loadingWorkspace")} />;

  const items = [
    { href: "/child", label: t("child.navDay"), icon: "🏠" },
    { href: "/child/milo", label: t("child.navMilo"), icon: "💬" },
    { href: "/child/stars", label: t("child.navStars"), icon: "⭐" },
  ];

  return (
    <div className="child-theme flex min-h-screen flex-col bg-[#fff8ec]">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2">
        {t("common.skip")}
      </a>
      <header className="no-print flex flex-wrap items-center justify-between gap-2 px-4 py-3">
        <p className="text-lg font-bold text-brand-800">{t("child.hi", { name: me.user.full_name })}</p>
        <div className="flex items-center gap-2">
          <LanguageSelect />
          <button type="button" onClick={async () => { await logout(); router.replace("/login"); }} className="min-h-11 rounded-xl border border-line bg-white px-3 text-sm font-medium">
            {t("common.signOut")}
          </button>
        </div>
      </header>
      <main id="main" className="mx-auto w-full max-w-2xl flex-1 px-4 pb-44 pt-2">
        {children}
      </main>
      <div className="no-print fixed inset-x-0 bottom-0 border-t border-line bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-2xl items-center gap-2 px-3 py-2">
          <nav aria-label={t("child.nav")} className="flex flex-1 gap-2">
            {items.map((i) => {
              const active = path === i.href;
              return (
                <Link
                  key={i.href}
                  href={i.href}
                  aria-current={active ? "page" : undefined}
                  className={cx(
                    "flex min-h-14 flex-1 flex-col items-center justify-center rounded-2xl text-sm font-semibold",
                    active ? "bg-brand-700 text-white" : "bg-brand-50 text-brand-800",
                  )}
                >
                  <span aria-hidden className="text-xl">{i.icon}</span>
                  {i.label}
                </Link>
              );
            })}
          </nav>
          <button
            type="button"
            onClick={() => setHelpOpen(true)}
            className="min-h-14 rounded-2xl bg-[#c2410c] px-4 text-sm font-bold text-white hover:bg-[#9a3412]"
          >
            <span aria-hidden>🙋 </span>
            {t("child.help.button")}
          </button>
        </div>
        <DemoSwitcher variant="bar" />
      </div>
      {helpOpen && <HelpDialog onClose={() => setHelpOpen(false)} />}
    </div>
  );
}

export function HelpDialog({ onClose }: { onClose: () => void }) {
  const { t } = useI18n();
  const [sent, setSent] = useState<ChildHelp | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function ask(target: "parent" | "specialist") {
    setBusy(true);
    setError(null);
    try {
      setSent(await api<ChildHelp>("/child/help", { method: "POST", body: { target } }));
    } catch (e) {
      setError(errorMessage(e) || t("child.help.error"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal title={t("child.help.title")} onClose={onClose}>
      {sent ? (
        <div className="space-y-4">
          <Alert tone="ok">{t("child.help.sent")}</Alert>
          <button type="button" onClick={onClose} className="min-h-14 w-full rounded-2xl bg-brand-700 px-4 font-bold text-white">
            {t("common.back")}
          </button>
        </div>
      ) : (
        <div className="space-y-3">
          {error && <Alert>{error}</Alert>}
          <button type="button" disabled={busy} onClick={() => ask("parent")} className="min-h-14 w-full rounded-2xl bg-brand-50 px-4 text-lg font-bold text-brand-800 hover:bg-brand-100">
            👪 {t("child.help.parent")}
          </button>
          <button type="button" disabled={busy} onClick={() => ask("specialist")} className="min-h-14 w-full rounded-2xl bg-brand-50 px-4 text-lg font-bold text-brand-800 hover:bg-brand-100">
            🧑‍🏫 {t("child.help.specialist")}
          </button>
        </div>
      )}
    </Modal>
  );
}
