"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { iconFor } from "@/components/child/icons";
import { Alert, Loading, useAsync } from "@/components/ui";
import { useI18n } from "@/lib/i18n";
import type { ChildTaskDetail } from "@/lib/types";

export default function ChildTaskPage() {
  const { t } = useI18n();
  const { id } = useParams<{ id: string }>();
  const { data, error, loading, reload } = useAsync(() => api<ChildTaskDetail>(`/child/tasks/${id}`), [id]);
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  if (loading && !data) return <Loading />;
  if (error || !data) return <Alert>{t("child.taskError")}</Alert>;

  const n = data.steps.length;
  const lastStepSeen = n === 0 || step >= n - 1;

  async function finish() {
    setBusy(true);
    setErr(null);
    try {
      await api(`/child/tasks/${id}/complete`, { method: "POST" });
      await reload();
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <Link href="/child" className="inline-flex min-h-11 items-center text-lg font-semibold text-brand-700">
        ‹ {t("child.back")}
      </Link>
      <div className="flex items-center gap-4">
        <span aria-hidden className="text-5xl">{data.done ? "✅" : iconFor(data.icon)}</span>
        <h1 className="text-3xl font-extrabold text-brand-900">{data.title}</h1>
      </div>

      {data.done ? (
        <p role="status" className="rounded-2xl bg-ok-bg p-6 text-center text-2xl font-bold text-ok-fg">
          🎉 {t("child.great")}
        </p>
      ) : (
        <>
          {n > 0 && (
            <section aria-label={t("child.step", { i: step + 1, n })} className="space-y-4 rounded-3xl bg-white p-6">
              <p className="text-sm font-semibold text-ink-soft" aria-live="polite">
                {t("child.step", { i: step + 1, n })}
              </p>
              <div className="flex gap-1" aria-hidden>
                {data.steps.map((_, i) => (
                  <span key={i} className={`h-2 flex-1 rounded-full ${i <= step ? "bg-brand-600" : "bg-brand-100"}`} />
                ))}
              </div>
              <p className="min-h-24 text-3xl font-bold leading-snug">{data.steps[step]}</p>
              <div className="flex gap-3">
                <button
                  type="button"
                  disabled={step === 0}
                  onClick={() => setStep(step - 1)}
                  className="min-h-14 flex-1 rounded-2xl border-2 border-brand-200 bg-white text-lg font-bold text-brand-800 disabled:opacity-40"
                >
                  ‹ {t("child.prevStep")}
                </button>
                <button
                  type="button"
                  disabled={lastStepSeen}
                  onClick={() => setStep(step + 1)}
                  className="min-h-14 flex-1 rounded-2xl bg-brand-700 text-lg font-bold text-white disabled:opacity-40"
                >
                  {t("child.nextStep")} ›
                </button>
              </div>
              {lastStepSeen && <p className="text-center font-semibold text-brand-800">{t("child.allSteps")}</p>}
            </section>
          )}
          {err && <Alert>{err}</Alert>}
          <button
            type="button"
            disabled={busy}
            onClick={finish}
            className="min-h-20 w-full rounded-3xl bg-ok-fg text-2xl font-extrabold text-white hover:opacity-90 disabled:opacity-60"
          >
            ✅ {t("child.imDone")}
          </button>
        </>
      )}
    </div>
  );
}
