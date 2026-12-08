"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Alert, Button, Logo, TextField } from "@/components/ui";
import { errorMessage } from "@/lib/api";
import { homeFor, useAuth } from "@/lib/auth";

export default function LoginPage() {
  const { me, loading, login } = useAuth();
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
            One support team. One shared understanding.
          </p>
          <p className="mt-4 max-w-md text-brand-100">
            Coordinate individual support plans, measurable goals and everyday activities between
            families, specialists and administrators.
          </p>
        </div>
        <p className="text-xs text-brand-200">Demonstration environment — synthetic data only.</p>
      </div>
      <div className="flex items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm space-y-5" aria-label="Sign in">
          <div className="lg:hidden">
            <Logo />
          </div>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Sign in</h1>
            <p className="mt-1 text-sm text-ink-soft">Use the account provided by your organization.</p>
          </div>
          <TextField label="Email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
          <TextField label="Password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          {error && <Alert>{error}</Alert>}
          <Button type="submit" loading={busy} className="w-full">
            Sign in
          </Button>
        </form>
      </div>
    </div>
  );
}
