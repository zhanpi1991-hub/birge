"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { RoleGate } from "@/components/AppShell";
import { AsyncBoundary, Badge, Button, Logo, useAsync } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate, pct } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Key } from "@/locales/en";
import type { FamilyReport } from "@/lib/types";

export default function FamilyReportPage() {
  return (
    <RoleGate roles={["parent"]}>
      <Inner />
    </RoleGate>
  );
}

function Inner() {
  const { id } = useParams<{ id: string }>();
  const child = useSearchParams().get("child");
  const { t } = useI18n();
  const { data: r, error, loading, reload } = useAsync(() => api<FamilyReport>(`/family/children/${child}/reports/${id}`), [id, child]);
  return (
    <AsyncBoundary loading={loading} error={error} onRetry={reload}>
      {r && (
        <>
          <div className="no-print mb-4 flex items-center justify-between">
            <Link href="/family" className="text-sm text-brand-700 hover:underline">{t("hub.back")}</Link>
            <Button onClick={() => window.print()}>{t("hub.print")}</Button>
          </div>
          <article className="print-page space-y-6 rounded-xl border border-line bg-surface p-6 sm:p-8" aria-label={r.title}>
            <header className="border-b border-line pb-4">
              <Logo />
              <h1 className="mt-3 text-2xl font-semibold tracking-tight">{r.title}</h1>
              <p className="text-sm text-ink-soft">{t("hub.reportPeriod", { from: fmtDate(r.period.from), to: fmtDate(r.period.to) })}</p>
              <p className="text-xs text-ink-faint">{t("hub.reportApproved", { date: fmtDate(r.approved_at), name: r.approved_by ?? "" })}</p>
            </header>
            <section>
              <h2 className="mb-1 text-sm font-semibold">{t("hub.report.summary")}</h2>
              {r.summary ? <p className="whitespace-pre-line text-sm">{r.summary}</p> : null}
            </section>
            <section>
              <h2 className="mb-1 text-sm font-semibold">{t("hub.report.activity")}</h2>
              {r.activity.due === 0 ? (
                <p className="text-sm text-ink-soft">{t("hub.report.noActivities")}</p>
              ) : (
                <p className="text-sm">{t("hub.completed")}: {r.activity.completed} / {r.activity.due} ({pct(r.activity.completion_rate)})</p>
              )}
            </section>
            <section>
              <h2 className="mb-2 text-sm font-semibold">{t("hub.goals")}</h2>
              <ul className="space-y-3">
                {r.goals.map((g) => (
                  <li key={g.id} className="rounded-lg border border-line p-3 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="font-medium">{g.title}</p>
                      <Badge>{t(`hub.goal.${g.status}` as Key)}</Badge>
                    </div>
                    <p className="text-ink-soft">{g.activities_due ? t("hub.goalProgress", { done: g.activities_completed, total: g.activities_due }) : t("hub.goalNoActivities")}</p>
                    <p className="mt-1">{g.summary ?? <span className="text-ink-faint">{t("hub.report.noSummary")}</span>}</p>
                  </li>
                ))}
              </ul>
            </section>
            <section>
              <h2 className="mb-1 text-sm font-semibold">{t("hub.report.followUps")}</h2>
              {r.follow_ups.length === 0 ? (
                <p className="text-sm text-ink-soft">{t("hub.report.noFollowUps")}</p>
              ) : (
                <ul className="list-disc pl-5 text-sm">
                  {r.follow_ups.map((f, i) => (
                    <li key={i}>{f.text}{f.due ? ` (${fmtDate(f.due)})` : ""}</li>
                  ))}
                </ul>
              )}
            </section>
            <section className="rounded-lg bg-canvas p-3">
              <h2 className="mb-1 text-sm font-semibold">{t("hub.report.limits")}</h2>
              <ul className="list-disc pl-5 text-sm text-ink-soft">
                {r.limitations.map((c) => (
                  <li key={c}>{t(`hub.limit.${c}` as Key)}</li>
                ))}
              </ul>
            </section>
          </article>
        </>
      )}
    </AsyncBoundary>
  );
}
