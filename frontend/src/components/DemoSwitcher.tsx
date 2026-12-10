"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { homeFor, useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import type { Me, Role } from "@/lib/types";
import { Alert, cx } from "./ui";

interface DemoAccount {
  email: string;
  role: Role;
  full_name: string;
}

const ROLE_KEYS = { admin: "role.admin", specialist: "role.specialist", parent: "role.parent", child: "role.child" } as const;

/** One-click sign-in for the synthetic demo accounts. Renders nothing unless the API is in explicit demo mode. */
export function DemoSwitcher({ variant = "panel" }: { variant?: "panel" | "bar" }) {
  const { me, switchTo } = useAuth();
  const { t } = useI18n();
  const router = useRouter();
  const [accounts, setAccounts] = useState<DemoAccount[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    api<DemoAccount[]>("/demo/accounts")
      .then((a) => alive && setAccounts(a))
      .catch(() => {}); // 404 outside demo mode: the switcher simply does not exist
    return () => {
      alive = false;
    };
  }, []);

  if (accounts.length === 0) return null;

  async function go(a: DemoAccount) {
    setBusy(true);
    setError(null);
    try {
      const m = await api<Me>("/demo/login", { method: "POST", body: { email: a.email } });
      switchTo(m);
      router.replace(homeFor(m.role));
    } catch (x) {
      // Never fail silently: e.g. a rejected Origin (403) or an unreachable API must be visible, not look like a dead button.
      setError(errorMessage(x));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-label={t("demo.title")} className={cx("no-print", variant === "panel" ? "rounded-xl border border-dashed border-line bg-surface p-4" : "px-3 pb-3")}>
      <p className="text-xs font-semibold uppercase tracking-wide text-ink-faint">{t("demo.title")}</p>
      {variant === "panel" && <p className="mt-1 text-xs text-ink-soft">{t("demo.hint")}</p>}
      <div className="mt-2 flex flex-wrap gap-2">
        {accounts.map((a) => (
          <button
            key={a.email}
            type="button"
            disabled={busy}
            aria-pressed={me?.user.email === a.email}
            onClick={() => go(a)}
            className={cx(
              "rounded-full border px-3 py-1.5 text-xs font-medium",
              me?.user.email === a.email ? "border-brand-600 bg-brand-50 text-brand-800" : "border-line bg-surface text-ink-soft hover:bg-canvas",
            )}
          >
            {t(ROLE_KEYS[a.role])}
          </button>
        ))}
      </div>
      {error && (
        <div className="mt-3">
          <Alert>{error}</Alert>
        </div>
      )}
    </section>
  );
}
