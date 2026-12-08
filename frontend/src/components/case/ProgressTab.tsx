"use client";

import { api } from "@/lib/api";
import { GOAL_STATUS_LABEL, fmtDate, fmtDateTime } from "@/lib/format";
import type { Child, Progress } from "@/lib/types";
import { CompletionMeter, GoalStatusBars, WeeklyBars } from "../charts";
import { AsyncBoundary, Alert, Badge, Card, EmptyState, StatTile, goalTone, useAsync } from "../ui";

export function ProgressTab({ child, version }: { child: Child; version: number }) {
  const { data: p, error, loading, reload } = useAsync(() => api<Progress>(`/children/${child.id}/progress`), [child.id, version]);
  return (
    <AsyncBoundary loading={loading && !p} error={error} onRetry={reload}>
      {p && (
        <div className="space-y-6">
          <Alert tone="info">{p.notice}</Alert>

          <section aria-labelledby="h-tasks">
            <h2 id="h-tasks" className="mb-3 text-base font-semibold">1 · Task completion</h2>
            <div className="grid gap-4 lg:grid-cols-[1fr_2fr]">
              <Card title="Completion rate">
                <CompletionMeter rate={p.tasks.completion_rate} completed={p.tasks.completed} total={p.tasks.total} />
                <div className="mt-4 grid grid-cols-2 gap-3">
                  <StatTile label="Pending" value={p.tasks.pending} />
                  <StatTile label="Overdue" value={p.tasks.overdue} tone={p.tasks.overdue ? "bad" : undefined} />
                </div>
              </Card>
              <Card title="Activities completed per week">
                {p.weekly_completions.some((w) => w.completed > 0) ? (
                  <WeeklyBars data={p.weekly_completions} />
                ) : (
                  <EmptyState title="No completed activities in the last 8 weeks" />
                )}
              </Card>
            </div>
          </section>

          <section aria-labelledby="h-goals">
            <h2 id="h-goals" className="mb-3 text-base font-semibold">2 · Documented milestone status</h2>
            <div className="grid gap-4 lg:grid-cols-2">
              <Card title={`Goals (${p.goals.total})`}>
                {p.goals.total === 0 ? <EmptyState title="No goals recorded" /> : <GoalStatusBars byStatus={p.goals.by_status} total={p.goals.total} />}
              </Card>
              <Card title="Goals requiring review">
                {p.goals.needs_review.length === 0 ? (
                  <p className="text-sm text-ink-soft">No goals are flagged or past their review date.</p>
                ) : (
                  <ul className="space-y-2">
                    {p.goals.needs_review.map((g) => (
                      <li key={g.goal_id} className="text-sm">
                        <span className="font-medium">{g.title}</span>
                        <div className="text-xs text-ink-faint">{g.reason}{g.review_date ? ` · ${fmtDate(g.review_date)}` : ""}</div>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </div>
            <Card title="Milestone history" className="mt-4">
              {p.milestone_history.length === 0 ? (
                <EmptyState title="No milestones documented yet" />
              ) : (
                <ol className="space-y-3 border-l-2 border-brand-100 pl-4">
                  {p.milestone_history.slice(0, 10).map((m, i) => (
                    <li key={i} className="text-sm">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium">{m.goal_title}</span>
                        <Badge tone={goalTone(m.status)}>{GOAL_STATUS_LABEL[m.status]}</Badge>
                        <span className="text-xs text-ink-faint">{fmtDateTime(m.recorded_at)} · {m.recorded_by}</span>
                      </div>
                      <p className="text-ink-soft">{m.note}</p>
                    </li>
                  ))}
                </ol>
              )}
            </Card>
          </section>

          <section aria-labelledby="h-recent">
            <h2 id="h-recent" className="mb-3 text-base font-semibold">3 · Recent changes and observations</h2>
            <Card>
              {p.recent_changes.length === 0 ? (
                <EmptyState title="Nothing recorded yet" />
              ) : (
                <ul className="divide-y divide-line">
                  {p.recent_changes.map((e, i) => (
                    <li key={i} className="flex justify-between gap-3 py-2 text-sm first:pt-0 last:pb-0">
                      <span>{e.text}</span>
                      <span className="shrink-0 text-xs text-ink-faint">{fmtDateTime(e.at)}</span>
                    </li>
                  ))}
                </ul>
              )}
              {p.observation_count !== null && <p className="mt-3 text-xs text-ink-faint">{p.observation_count} session observation(s) recorded in total.</p>}
            </Card>
          </section>
        </div>
      )}
    </AsyncBoundary>
  );
}
