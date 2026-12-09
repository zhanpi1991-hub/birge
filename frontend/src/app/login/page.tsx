"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Alert, Button, Logo, TextField } from "@/components/ui";
import { errorMessage } from "@/lib/api";
import { homeFor, useAuth } from "@/lib/auth";
import { LanguageSelect, useI18n } from "@/lib/i18n";
import { DemoSwitcher } from "@/components/DemoSwitcher";

export default function LoginPage() {
  const { me, loading, login } = useAuth();
  const { t } = useI18n();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!loading && me) router.replace(homeFor(me.role));
  }, [loading, me, router]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const m = await login(email, password);
      router.replace(homeFor(m.role));
    } catch (x) {
      setError(errorMessage(x));
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="hidden flex-col justify-between bg-brand-900 p-12 text-white lg:flex">
        <span className="inline-flex items-center gap-2 text-xl font-semibold tracking-tight">
          <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
            <circle cx="12" cy="16" r="9" fill="#abd6d1" />
            <circle cx="20" cy="16" r="9" fill="#2a8079" fillOpacity="0.9" />
          </svg>
          BIRGE
        </span>
        <div>
          <p className="max-w-md text-3xl font-semibold leading-tight tracking-tight">
            {t("login.tagline")}
          </p>
          <p className="mt-4 max-w-md text-brand-100">
            {t("login.blurb")}
          </p>
        </div>
        <p className="text-xs text-brand-200">{t("login.demoNote")}</p>
      </div>
      <div className="relative flex items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm space-y-5" aria-label={t("login.title")}>
          <div className="lg:hidden">
            <Logo />
          </div>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">{t("login.title")}</h1>
            <p className="mt-1 text-sm text-ink-soft">{t("login.subtitle")}</p>
          </div>
          <TextField label={t("login.email")} type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
          <TextField label={t("login.password")} type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          {error && <Alert>{error}</Alert>}
          <Button type="submit" loading={busy} className="w-full">
            {t("login.title")}
          </Button>
          <DemoSwitcher />
        </form>
        <LanguageSelect className="absolute right-4 top-4" />
      </div>
    </div>
  );
}
