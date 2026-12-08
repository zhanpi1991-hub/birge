"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { RoleGate } from "@/components/AppShell";
import { AsyncBoundary, Badge, Button, Logo, goalTone, planTone, useAsync } from "@/components/ui";
import { api } from "@/lib/api";
import { GOAL_STATUS_LABEL, PLAN_STATUS_LABEL, fmtDate, pct } from "@/lib/format";
import type { Report } from "@/lib/types";

export default function ReportPage() {
  return (
    <RoleGate roles={["admin", "specialist"]}>
      <ReportInner />
    </RoleGate>
  );
}

function ReportInner() {
  const { id } = useParams<{ id: string }>();
  const { data: r, error, loading, reload } = useAsync(() => api<Report>(`/children/${id}/report`), [id]);
  return (
    <AsyncBoundary loading={loading} error={error} onRetry={reload}>
      {r && (
        <>
          <div className="no-print mb-4 flex items-center justify-between">
            <Link href={`/cases/${id}`} className="text-sm text-brand-700 hover:underline">← Back to case</Link>
            <Button onClick={() => window.print()}>Print / save as PDF</Button>
          </div>
          <article className="print-page space-y-7 rounded-xl border border-line bg-surface p-8" aria-label="Case support summary">
            <header className="flex items-start justify-between border-b border-line pb-5">
              <div>
                <Logo />
                <h1 className="mt-4 text-2xl font-semibold tracking-tight">Support summary · {r.case.case_code}</h1>
                <p className="text-sm text-ink-soft">
                  {r.case.display_name}{r.case.age_range ? ` · age ${r.case.age_range}` : ""} · Generated {fmtDate(r.generated_at)}
                </p>
              </div>
              <div className="text-right text-sm text-ink-soft">
                <p>Specialists</p>
                <p className="font-medium text-ink">{r.case.specialists.join(", ") || "—"}</p>
              </div>
            </header>

            <section aria-labelledby="r-overall">
              <h2 id="r-overall" className="mb-2 text-base font-semibold">Overview</h2>
              <p className="text-sm">
                Activities completed: <strong>{r.overall.tasks.completed}</strong> of <strong>{r.overall.tasks.total}</strong> ({pct(r.overall.tasks.completion_rate)}) ·
                pending {r.overall.tasks.pending} · overdue {r.overall.tasks.overdue}. Goals with a documented milestone: <strong>{r.overall.goals.milestones_reached}</strong> of {r.overall.goals.total}.
              </p>
            </section>

            {r.plans.length === 0 && <p className="text-sm text-ink-soft">No support plan has been recorded for this case.</p>}
            {r.plans.map((p) => (
              <section key={p.id} aria-label={`Plan ${p.title}`}>
                <div className="mb-2 flex items-center gap-3">
                  <h2 className="text-base font-semibold">{p.title}</h2>
                  <Badge tone={planTone(p.status)}>{PLAN_STATUS_LABEL[p.status]}</Badge>
                </div>
                {p.description && <p className="mb-2 text-sm text-ink-soft">{p.description}</p>}
                <p className="mb-3 text-xs text-ink-faint">Created {fmtDate(p.created_at)} · Review date {fmtDate(p.review_date)} · Activities {p.activity_stats.completed}/{p.activity_stats.total} completed ({pct(p.activity_stats.completion_rate)}), overdue {p.activity_stats.overdue}</p>
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-line text-xs uppercase tracking-wide text-ink-faint">
                      <th scope="col" className="py-2 pr-3">Goal</th><th scope="col" className="py-2 pr-3">Status</th><th scope="col" className="py-2 pr-3">Latest documented note</th><th scope="col" className="py-2">Review</th>
                    </tr>
                  </thead>
                  <tbody>
                    {p.goals.map((g, i) => (
                      <tr key={i} className="border-b border-line align-top">
                        <td className="py-2 pr-3 font-medium">{g.title}<div className="text-xs font-normal text-ink-faint">Target: {g.target_milestone ?? "—"}</div></td>
                        <td className="py-2 pr-3"><Badge tone={goalTone(g.status)}>{GOAL_STATUS_LABEL[g.status]}</Badge></td>
                        <td className="py-2 pr-3 text-ink-soft">{g.latest_milestone_note ?? "—"}</td>
                        <td className="py-2 whitespace-nowrap">{fmtDate(g.review_date)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            ))}

            <section aria-labelledby="r-obs">
              <h2 id="r-obs" className="mb-2 text-base font-semibold">Recent session observations</h2>
              {r.recent_observations.length === 0 ? <p className="text-sm text-ink-soft">None recorded.</p> : (
                <ul className="space-y-3 text-sm">
                  {r.recent_observations.map((o, i) => (
                    <li key={i}><span className="font-medium">{fmtDate(o.session_date)}</span> · {o.specialist}{o.goal_title ? ` · ${o.goal_title}` : ""}
                      <p className="text-ink-soft">{o.observations}</p>{o.follow_up && <p className="text-ink-soft">Follow-up: {o.follow_up}</p>}</li>
                  ))}
                </ul>
              )}
            </section>
            <footer className="border-t border-line pt-4 text-xs text-ink-faint">{r.disclaimer}</footer>
          </article>
        </>
      )}
    </AsyncBoundary>
  );
}
