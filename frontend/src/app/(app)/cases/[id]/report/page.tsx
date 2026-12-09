"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { RoleGate } from "@/components/AppShell";
import { AsyncBoundary, Badge, Button, Logo, goalTone, planTone, useAsync } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate, pct } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Report } from "@/lib/types";

export default function ReportPage() {
  return (
    <RoleGate roles={["admin", "specialist"]}>
      <ReportInner />
    </RoleGate>
  );
}

function ReportInner() {
  const { t } = useI18n();
  const { id } = useParams<{ id: string }>();
  const { data: r, error, loading, reload } = useAsync(() => api<Report>(`/children/${id}/report`), [id]);
  return (
    <AsyncBoundary loading={loading} error={error} onRetry={reload}>
      {r && (
        <>
          <div className="no-print mb-4 flex items-center justify-between">
            <Link href={`/cases/${id}`} className="text-sm text-brand-700 hover:underline">{t("rep.back")}</Link>
            <Button onClick={() => window.print()}>{t("rep.print")}</Button>
          </div>
          <article className="print-page space-y-7 rounded-xl border border-line bg-surface p-8" aria-label={t("rep.ariaSummary")}>
            <header className="flex items-start justify-between border-b border-line pb-5">
              <div>
                <Logo />
                <h1 className="mt-4 text-2xl font-semibold tracking-tight">{t("rep.summaryTitle", { code: r.case.case_code })}</h1>
                <p className="text-sm text-ink-soft">
                  {r.case.display_name}{r.case.age_range ? ` · ${t("cases.age", { range: r.case.age_range })}` : ""} · {t("rep.generated", { date: fmtDate(r.generated_at) })}
                </p>
              </div>
              <div className="text-right text-sm text-ink-soft">
                <p>{t("plan.specialists")}</p>
                <p className="font-medium text-ink">{r.case.specialists.join(", ") || "—"}</p>
              </div>
            </header>

            <section aria-labelledby="r-overall">
              <h2 id="r-overall" className="mb-2 text-base font-semibold">{t("rep.overview")}</h2>
              <p className="text-sm">
                {t("rep.overviewText", { done: r.overall.tasks.completed, total: r.overall.tasks.total, rate: pct(r.overall.tasks.completion_rate), pending: r.overall.tasks.pending, overdue: r.overall.tasks.overdue, goalsDone: r.overall.goals.milestones_reached, goalsTotal: r.overall.goals.total })}
              </p>
            </section>

            {r.plans.length === 0 && <p className="text-sm text-ink-soft">{t("rep.noPlan")}</p>}
            {r.plans.map((p) => (
              <section key={p.id} aria-label={t("rep.planAria", { title: p.title })}>
                <div className="mb-2 flex items-center gap-3">
                  <h2 className="text-base font-semibold">{p.title}</h2>
                  <Badge tone={planTone(p.status)}>{t(`status.plan.${p.status}`)}</Badge>
                </div>
                {p.description && <p className="mb-2 text-sm text-ink-soft">{p.description}</p>}
                <p className="mb-3 text-xs text-ink-faint">{t("rep.planMeta", { created: fmtDate(p.created_at), review: fmtDate(p.review_date), done: p.activity_stats.completed, total: p.activity_stats.total, rate: pct(p.activity_stats.completion_rate), overdue: p.activity_stats.overdue })}</p>
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-line text-xs uppercase tracking-wide text-ink-faint">
                      <th scope="col" className="py-2 pr-3">{t("rep.colGoal")}</th><th scope="col" className="py-2 pr-3">{t("rep.colStatus")}</th><th scope="col" className="py-2 pr-3">{t("rep.colNote")}</th><th scope="col" className="py-2">{t("rep.colReview")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {p.goals.map((g, i) => (
                      <tr key={i} className="border-b border-line align-top">
                        <td className="py-2 pr-3 font-medium">{g.title}<div className="text-xs font-normal text-ink-faint">{t("rep.target", { value: g.target_milestone ?? "—" })}</div></td>
                        <td className="py-2 pr-3"><Badge tone={goalTone(g.status)}>{t(`status.goal.${g.status}`)}</Badge></td>
                        <td className="py-2 pr-3 text-ink-soft">{g.latest_milestone_note ?? "—"}</td>
                        <td className="py-2 whitespace-nowrap">{fmtDate(g.review_date)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            ))}

            <section aria-labelledby="r-obs">
              <h2 id="r-obs" className="mb-2 text-base font-semibold">{t("rep.recentObs")}</h2>
              {r.recent_observations.length === 0 ? <p className="text-sm text-ink-soft">{t("rep.noneRecorded")}</p> : (
                <ul className="space-y-3 text-sm">
                  {r.recent_observations.map((o, i) => (
                    <li key={i}><span className="font-medium">{fmtDate(o.session_date)}</span> · {o.specialist}{o.goal_title ? ` · ${o.goal_title}` : ""}
                      <p className="text-ink-soft">{o.observations}</p>{o.follow_up && <p className="text-ink-soft">{t("rep.followUp", { text: o.follow_up })}</p>}</li>
                  ))}
                </ul>
              )}
            </section>
            <footer className="border-t border-line pt-4 text-xs text-ink-faint">{t("rep.disclaimer")}</footer>
          </article>
        </>
      )}
    </AsyncBoundary>
  );
}
