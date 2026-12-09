"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuth } from "@/lib/auth";
import { LanguageSelect, useI18n } from "@/lib/i18n";
import type { Key } from "@/locales/en";
import type { Role } from "@/lib/types";
import { DemoSwitcher } from "./DemoSwitcher";
import { Button, Loading, Logo, cx } from "./ui";

const NAV: Record<Role, { href: string; label: Key }[]> = {
  admin: [
    { href: "/dashboard", label: "nav.dashboard" },
    { href: "/cases", label: "nav.cases" },
    { href: "/activities", label: "nav.activities" },
    { href: "/help", label: "nav.help" },
    { href: "/people", label: "nav.people" },
    { href: "/audit", label: "nav.audit" },
  ],
  specialist: [
    { href: "/dashboard", label: "nav.dashboard" },
    { href: "/cases", label: "nav.myCases" },
    { href: "/activities", label: "nav.activities" },
    { href: "/help", label: "nav.help" },
  ],
  parent: [
    { href: "/family", label: "nav.parentHub" },
    { href: "/cases", label: "nav.myChild" },
    { href: "/activities", label: "nav.activities" },
    { href: "/help", label: "nav.help" },
  ],
  child: [],
};
export const ROLE_KEY: Record<Role, Key> = {
  admin: "role.admin",
  specialist: "role.specialist",
  parent: "role.parent",
  child: "role.child",
};

export function AppShell({ children }: { children: React.ReactNode }) {
  const { me, loading, logout } = useAuth();
  const { t, lang } = useI18n();
  const router = useRouter();
  const path = usePathname();

  useEffect(() => {
    if (!loading && !me) router.replace("/login");
    if (!loading && me?.role === "child") router.replace("/child"); // children have their own space
  }, [loading, me, router]);

  if (loading || !me || me.role === "child") return <Loading label={t("common.loadingWorkspace")} />;
  const items = NAV[me.role];

  return (
    <div className="min-h-screen md:flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2">
        {t("common.skip")}
      </a>
      <aside className="no-print border-b border-line bg-surface md:sticky md:top-0 md:h-screen md:w-60 md:shrink-0 md:border-b-0 md:border-r">
        <div className="flex items-center justify-between px-5 py-4 md:block">
          <Logo />
          <p className="hidden pt-1 text-xs text-ink-faint md:block">{me.organization.name}</p>
        </div>
        <nav aria-label={t("nav.main")} className="flex gap-1 overflow-x-auto px-3 pb-3 md:flex-col md:pb-0">
          {items.map((i) => {
            const active = path === i.href || path.startsWith(i.href + "/");
            return (
              <Link
                key={i.href}
                href={i.href}
                aria-current={active ? "page" : undefined}
                className={cx(
                  "whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium",
                  active ? "bg-brand-50 text-brand-800" : "text-ink-soft hover:bg-canvas hover:text-ink",
                )}
              >
                {t(i.label)}
              </Link>
            );
          })}
        </nav>
        <div className="hidden md:block"><DemoSwitcher variant="bar" /></div>
        <div className="hidden border-t border-line p-4 md:absolute md:bottom-0 md:block md:w-60">
          <p className="truncate text-sm font-medium">{me.user.full_name}</p>
          <p className="mb-3 text-xs text-ink-faint">{t(ROLE_KEY[me.role])}</p>
          <LanguageSelect className="mb-3 block" />
          <Button variant="secondary" className="w-full" onClick={async () => { await logout(); router.replace("/login"); }}>
            {t("common.signOut")}
          </Button>
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <div className="no-print flex items-center justify-between border-b border-line bg-surface px-4 py-2 md:hidden">
          <span className="text-sm">{me.user.full_name} · {t(ROLE_KEY[me.role])}</span>
          <LanguageSelect />
          <Button variant="ghost" onClick={async () => { await logout(); router.replace("/login"); }}>{t("common.signOut")}</Button>
        </div>
        <div className="md:hidden"><DemoSwitcher variant="bar" /></div>
        <main id="main" className="mx-auto max-w-6xl px-4 py-8 md:px-8">
          {lang !== "en" && !path.startsWith("/family") && (
            <p role="note" className="no-print mb-4 rounded-lg bg-info-bg px-3 py-2 text-xs text-info-fg">{t("ui.draftTranslation")}</p>
          )}
          {children}
        </main>
      </div>
    </div>
  );
}

export function RoleGate({ roles, children }: { roles: Role[]; children: React.ReactNode }) {
  const { me } = useAuth();
  const { t } = useI18n();
  if (!me) return null;
  if (!roles.includes(me.role))
    return (
      <div role="alert" className="rounded-xl border border-line bg-surface p-8 text-center">
        <p className="font-medium">{t("common.noAccess")}</p>
        <p className="mt-1 text-sm text-ink-soft">{t("common.noAccessRole", { role: t(ROLE_KEY[me.role]) })}</p>
      </div>
    );
  return <>{children}</>;
}
