"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuth } from "@/lib/auth";
import type { Role } from "@/lib/types";
import { Button, Loading, Logo, cx } from "./ui";

const NAV: Record<Role, { href: string; label: string }[]> = {
  admin: [
    { href: "/dashboard", label: "Dashboard" },
    { href: "/cases", label: "Cases" },
    { href: "/activities", label: "Activities" },
    { href: "/people", label: "People" },
    { href: "/audit", label: "Audit log" },
  ],
  specialist: [
    { href: "/dashboard", label: "Dashboard" },
    { href: "/cases", label: "My cases" },
    { href: "/activities", label: "Activities" },
  ],
  parent: [
    { href: "/cases", label: "My child" },
    { href: "/activities", label: "Activities" },
  ],
};
const ROLE_LABEL: Record<Role, string> = { admin: "Administrator", specialist: "Specialist", parent: "Parent" };

export function AppShell({ children }: { children: React.ReactNode }) {
  const { me, loading, logout } = useAuth();
  const router = useRouter();
  const path = usePathname();

  useEffect(() => {
    if (!loading && !me) router.replace("/login");
  }, [loading, me, router]);

  if (loading || !me) return <Loading label="Loading your workspace…" />;
  const items = NAV[me.role];

  return (
    <div className="min-h-screen md:flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2">
        Skip to content
      </a>
      <aside className="no-print border-b border-line bg-surface md:sticky md:top-0 md:h-screen md:w-60 md:shrink-0 md:border-b-0 md:border-r">
        <div className="flex items-center justify-between px-5 py-4 md:block">
          <Logo />
          <p className="hidden pt-1 text-xs text-ink-faint md:block">{me.organization.name}</p>
        </div>
        <nav aria-label="Main" className="flex gap-1 overflow-x-auto px-3 pb-3 md:flex-col md:pb-0">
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
                {i.label}
              </Link>
            );
          })}
        </nav>
        <div className="hidden border-t border-line p-4 md:absolute md:bottom-0 md:block md:w-60">
          <p className="truncate text-sm font-medium">{me.user.full_name}</p>
          <p className="mb-3 text-xs text-ink-faint">{ROLE_LABEL[me.role]}</p>
          <Button variant="secondary" className="w-full" onClick={async () => { await logout(); router.replace("/login"); }}>
            Sign out
          </Button>
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <div className="no-print flex items-center justify-between border-b border-line bg-surface px-4 py-2 md:hidden">
          <span className="text-sm">{me.user.full_name} · {ROLE_LABEL[me.role]}</span>
          <Button variant="ghost" onClick={async () => { await logout(); router.replace("/login"); }}>Sign out</Button>
        </div>
        <main id="main" className="mx-auto max-w-6xl px-4 py-8 md:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}

export function RoleGate({ roles, children }: { roles: Role[]; children: React.ReactNode }) {
  const { me } = useAuth();
  if (!me) return null;
  if (!roles.includes(me.role))
    return (
      <div role="alert" className="rounded-xl border border-line bg-surface p-8 text-center">
        <p className="font-medium">You do not have access to this page.</p>
        <p className="mt-1 text-sm text-ink-soft">Your role ({ROLE_LABEL[me.role]}) cannot open this area.</p>
      </div>
    );
  return <>{children}</>;
}
