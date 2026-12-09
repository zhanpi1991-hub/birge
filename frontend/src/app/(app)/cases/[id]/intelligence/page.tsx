"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { RoleGate } from "@/components/AppShell";
import { BandBars, ComparisonBars, TrendChart } from "@/components/intelligence/charts";
import { Alert, AsyncBoundary, Badge, Button, Card, EmptyState, Modal, PageHeader, StatTile, TextArea, TextField, useAsync } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Key } from "@/locales/en";
import type { Draft, Insight, Intelligence } from "@/lib/types";

const iso = (d: Date) => d.toISOString().slice(0, 10);
const daysAgo = (n: number) => iso(new Date(Date.now() - n * 86400000));
const pctOf = (r: number | null, na: string) => (r === null ? na : `${Math.round(r * 100)}%`);

export default function IntelligencePage() {
  return (
    <RoleGate roles={["admin", "specialist"]}>
      <Inner />
    </RoleGate>
  );
}

function Inner() {
  const { id } = useParams<{ id: string }>();
  const { me } = useAuth();
  const { t } = useI18n();
  const pct = (r: number | null) => pctOf(r, t("chart.na"));
  const canWrite = me?.role === "specialist";
  const [from, setFrom] = useState(daysAgo(27));
  const [to, setTo] = useState(iso(new Date()));
  const [evidenceDays, setEvidenceDays] = useState(21);
  const [compare, setCompare] = useState(true);
  const [applied, setApplied] = useState({ from, to, evidenceDays, compare });
  const { data, error, loading, reload } = useAsync(
    () => api<Intelligence>(`/children/${id}/intelligence?from=${applied.from}&to=${applied.to}&evidence_days=${applied.evidenceDays}&compare=${applied.compare}`),
    [id, applied.from, applied.to, applied.evidenceDays, applied.compare],
  );
  const [open, setOpen] = useState<Insight | null>(null);
  const invalid = from > to;

  const preset = (n: number) => {
    const f = daysAgo(n - 1);
    const t = iso(new Date());
    setFrom(f);
    setTo(t);
    setApplied({ from: f, to: t, evidenceDays, compare });
  };

  return (
    <div className="space-y-6">
      <Link href={`/cases/${id}`} className="text-sm text-brand-700 hover:underline">{t("int.back")}</Link>
      <PageHeader
        title={t("int.title")}
        subtitle={data ? `${data.child.case_code} · ${data.child.display_name}` : t("int.subtitleDefault")}
      />

      <form
        className="no-print flex flex-wrap items-end gap-3 rounded-xl border border-line bg-surface p-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (!invalid) setApplied({ from, to, evidenceDays, compare });
        }}
        aria-label={t("int.filters")}
      >
        <div className="flex gap-2" role="group" aria-label={t("int.quick")}>
          {[7, 28, 90].map((n) => (
            <Button key={n} variant="secondary" onClick={() => preset(n)}>{t("int.lastDays", { n })}</Button>
          ))}
        </div>
        <TextField label={t("int.from")} type="date" value={from} max={to} onChange={(e) => setFrom(e.target.value)} />
        <TextField label={t("int.to")} type="date" value={to} min={from} onChange={(e) => setTo(e.target.value)} />
        <label className="text-sm">
          <span className="mb-1 block font-medium">{t("int.evidenceWindow")}</span>
          <select value={evidenceDays} onChange={(e) => setEvidenceDays(Number(e.target.value))} className="rounded-lg border border-line bg-surface px-2 py-2 text-sm">
            {[14, 21, 30, 60].map((n) => <option key={n} value={n}>{t("int.nDays", { n })}</option>)}
          </select>
        </label>
        <label className="flex items-center gap-2 pb-2 text-sm">
          <input type="checkbox" checked={compare} onChange={(e) => setCompare(e.target.checked)} />
          {t("int.compare")}
        </label>
        <Button type="submit" disabled={invalid}>{t("int.apply")}</Button>
        {invalid && <p role="alert" className="w-full text-sm text-bad-fg">{t("int.invalidRange")}</p>}
      </form>

      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        {data && (
          <>
            <Alert tone="info">{data.notice}</Alert>
            <p className="text-sm text-ink-soft">
              {t("int.periodLine", { from: fmtDate(data.period.from), to: fmtDate(data.period.to), days: data.period.days, tz: data.definitions.timezone })}
            </p>

            <section aria-label={t("int.keyFigures")} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatTile label={t("int.due")} value={data.completion.due} hint={data.definitions.due} />
              <StatTile label={t("int.recordedDone")} value={data.completion.due ? `${data.completion.completed} (${pct(data.completion.completion_rate)})` : "—"} hint={data.completion.due ? t("int.onTimeLate", { onTime: data.completion.completed_on_time, late: data.completion.completed_late, def: data.definitions.completed }) : t("int.noDueNoRate")} />
              <StatTile label={t("int.overdueNow")} value={data.overdue.count} tone={data.overdue.count ? "warn" : undefined} hint={data.definitions.overdue} />
              <StatTile label={t("int.observations")} value={data.timeline.filter((x) => x.kind === "observation").length} hint={t("int.observationsHint")} />
            </section>

            <Card title={t("int.trend")} description={t("int.trendDesc")}>
              <TrendChart
                points={data.series.points}
                granularity={data.series.granularity}
                title={t("int.trendTitle")}
                description={t("int.trendPer", { unit: t(`int.unit.${data.series.granularity}` as Key) })}
              />
            </Card>

            {data.comparison && (
              <Card title={t("int.comparison")} description={t("int.comparisonDesc")}>
                <ComparisonBars
                  current={data.comparison.current}
                  previous={data.comparison.previous}
                  title={t("int.comparisonTitle")}
                  description={data.definitions.comparison}
                />
                <dl className="mt-3 grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
                  <div><dt className="text-ink-faint">{t("int.observations")}</dt><dd>{t("int.vs", { a: data.comparison.current.observations, b: data.comparison.previous.observations })}</dd></div>
                  <div><dt className="text-ink-faint">{t("int.milestoneEntries")}</dt><dd>{t("int.vs", { a: data.comparison.current.milestone_entries, b: data.comparison.previous.milestone_entries })}</dd></div>
                </dl>
                {data.comparison.small_numbers && <p className="mt-3 text-sm text-warn-fg">{t("int.smallNumbers")}</p>}
                <p className="mt-2 text-xs text-ink-faint">{data.comparison.note}</p>
              </Card>
            )}

            <Card title={t("int.overdueTitle")} description={t("int.overdueDesc", { date: fmtDate(data.overdue.as_of) })}>
              {data.overdue.count === 0 ? (
                <EmptyState title={t("int.nothingOverdue")} hint={t("int.nothingOverdueHint")} />
              ) : (
                <div className="grid gap-6 lg:grid-cols-[18rem_1fr]">
                  <BandBars bands={data.overdue.bands} title={t("int.daysOverdue")} description={t("int.daysOverdueDesc")} />
                  <ul className="divide-y divide-line text-sm">
                    {data.overdue.items.map((o) => (
                      <li key={o.id} className="flex justify-between gap-3 py-2"><span>{o.label}</span><Badge tone="warn">{t("int.daysShort", { n: o.days_overdue })}</Badge></li>
                    ))}
                  </ul>
                </div>
              )}
            </Card>

            <Card title={t("int.goals")} description={t("int.goalsDesc", { days: data.evidence_days, date: fmtDate(data.period.to) })}>
              {data.goals.length === 0 ? (
                <EmptyState title={t("int.noGoals")} hint={t("int.noGoalsHint")} />
              ) : (
                <ul className="divide-y divide-line">
                  {data.goals.map((g) => (
                    <li key={g.id} className="flex flex-wrap items-start justify-between gap-3 py-3">
                      <div>
                        <p className="font-medium">{g.title}</p>
                        <p className="text-sm text-ink-soft">
                          {t("int.goalLine", { status: t(`status.goal.${g.status}` as Key), n: g.recent_evidence, last: g.last_evidence ? fmtDate(g.last_evidence) : t("int.none") })}
                        </p>
                        {g.milestones_in_period.map((m) => (
                          <p key={m.id} className="text-sm text-ink-soft">{t("int.milestoneEntry", { date: fmtDate(m.date), note: m.note })}</p>
                        ))}
                      </div>
                      <div className="flex gap-2">
                        {g.review_reason && <Badge tone="warn">{t("int.reviewReason", { reason: g.review_reason })}</Badge>}
                        {!g.has_recent_evidence && !["milestone_reached", "discontinued"].includes(g.status) && <Badge tone="neutral">{t("int.noRecent")}</Badge>}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card title={t("int.insights")} description={t("int.insightsDesc")}>
              {data.insights.length === 0 ? (
                <EmptyState title={t("int.noInsights")} hint={t("int.noInsightsHint")} />
              ) : (
                <ul className="space-y-3">
                  {data.insights.map((i) => (
                    <li key={i.key} className="rounded-xl border border-line p-4">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <div className="mb-1 flex flex-wrap gap-2">
                            <Badge tone={i.type === "data_gap" ? "warn" : "info"}>{t(`int.type.${i.type}` as Key)}</Badge>
                            {i.review && <Badge tone={i.review.changed_since_review ? "warn" : "ok"}>{i.review.changed_since_review ? t("int.changedSinceReview") : t("int.reviewed")}</Badge>}
                          </div>
                          <p className="font-medium">{i.title}</p>
                          <p className="mt-1 text-sm text-ink-soft">{i.summary}</p>
                          <p className="mt-1 text-xs text-ink-faint">{t("int.recordsPeriod", { n: i.evidence.length, from: fmtDate(i.period.from), to: fmtDate(i.period.to) })}</p>
                        </div>
                        <Button variant="secondary" onClick={() => setOpen(i)} aria-label={t("int.inspectNamed", { title: i.title })}>{t("int.inspect")}</Button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card title={t("int.timeline")} description={t("int.timelineDesc")}>
              {data.timeline.length === 0 ? (
                <EmptyState title={t("int.noTimeline")} hint={t("int.noTimelineHint")} />
              ) : (
                <ol className="space-y-3">
                  {data.timeline.map((x) => (
                    <li key={x.ref} className="grid grid-cols-[6.5rem_1fr] gap-3 text-sm">
                      <span className="text-ink-faint">{fmtDate(x.date)}</span>
                      <span>
                        <Badge tone={x.kind === "milestone" ? "ok" : "neutral"}>{x.kind === "milestone" ? t("int.milestoneEntryBadge") : t("int.observationBadge")}</Badge>{" "}
                        {x.text}
                        {x.follow_up && <span className="mt-1 block text-ink-soft">{t("int.followUpNoted", { text: x.follow_up })}</span>}
                      </span>
                    </li>
                  ))}
                </ol>
              )}
            </Card>

            <DraftsPanel childId={Number(id)} from={applied.from} to={applied.to} ai={data.ai} canWrite={canWrite} />

            {open && <InsightModal childId={Number(id)} insight={open} data={data} canWrite={canWrite} onClose={() => setOpen(null)} onChanged={async () => { await reload(); setOpen(null); }} />}
          </>
        )}
      </AsyncBoundary>
    </div>
  );
}

function InsightModal({ childId, insight, data, canWrite, onClose, onChanged }: { childId: number; insight: Insight; data: Intelligence; canWrite: boolean; onClose: () => void; onChanged: () => void }) {
  const { t } = useI18n();
  const [interpretation, setInterpretation] = useState(insight.review?.interpretation ?? "");
  const [followUp, setFollowUp] = useState("");
  const [due, setDue] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function save() {
    setBusy(true);
    setErr(null);
    try {
      await api(`/children/${childId}/insights/review`, {
        method: "POST",
        body: {
          insight_key: insight.key,
          period_from: data.period.from,
          period_to: data.period.to,
          evidence_days: data.evidence_days,
          interpretation: interpretation.trim() || null,
          follow_up: followUp.trim() || null,
          follow_up_due: followUp.trim() && due ? due : null,
        },
      });
      onChanged();
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  async function done() {
    setBusy(true);
    try {
      await api(`/children/${childId}/insights/reviews/${insight.review!.id}/follow-up-done`, { method: "POST" });
      onChanged();
    } catch (e) {
      setErr(errorMessage(e));
      setBusy(false);
    }
  }

  return (
    <Modal title={insight.title} onClose={onClose} wide>
      <div className="space-y-4">
        <p className="text-sm">{insight.summary}</p>
        <p className="rounded-lg bg-canvas px-3 py-2 text-sm text-ink-soft">{insight.caveat}</p>
        <section aria-label={t("int.supportingAria")}>
          <h3 className="text-sm font-semibold">{t("int.supporting", { n: insight.evidence.length })}</h3>
          <p className="text-xs text-ink-faint">{t("int.periodUsed", { from: fmtDate(insight.period.from), to: fmtDate(insight.period.to) })}</p>
          <ul className="mt-2 max-h-56 space-y-1 overflow-y-auto text-sm">
            {insight.evidence.map((e) => (
              <li key={e.ref} className="rounded border border-line px-3 py-1.5">
                <span className="text-xs uppercase text-ink-faint">{e.kind}{e.date ? ` · ${fmtDate(e.date)}` : ""}</span>
                <br />
                {e.label}
              </li>
            ))}
          </ul>
        </section>
        {insight.review && (
          <section aria-label={t("int.currentReview")} className="rounded-lg border border-line p-3 text-sm">
            <p className="font-medium">{t("int.reviewedBy", { name: insight.review.reviewed_by, date: fmtDate(insight.review.reviewed_at) })}</p>
            {insight.review.changed_since_review && <p className="text-warn-fg">{t("int.changedNote")}</p>}
            {insight.review.interpretation && <p className="mt-1">{t("int.interpretationLine", { text: insight.review.interpretation })}</p>}
            {insight.review.follow_up && (
              <p className="mt-1">
                {t("int.followUpLine", { due: insight.review.follow_up_due ? t("int.dueSuffix", { date: fmtDate(insight.review.follow_up_due) }) : "", text: insight.review.follow_up })}{" "}
                {insight.review.follow_up_done ? <Badge tone="ok">{t("int.done")}</Badge> : canWrite && <Button variant="ghost" loading={busy} onClick={done}>{t("int.markFollowUpDone")}</Button>}
              </p>
            )}
          </section>
        )}
        {canWrite ? (
          <form onSubmit={(e) => { e.preventDefault(); void save(); }} className="space-y-3" aria-label={t("int.reviewThis")}>
            <TextArea label={t("int.yourInterpretation")} rows={3} maxLength={3000} value={interpretation} onChange={(e) => setInterpretation(e.target.value)} hint={t("int.interpretationHint")} />
            <TextArea label={t("int.followUpAction")} rows={2} maxLength={1000} value={followUp} onChange={(e) => setFollowUp(e.target.value)} />
            <TextField label={t("int.followUpDue")} type="date" value={due} onChange={(e) => setDue(e.target.value)} disabled={!followUp.trim()} />
            <p className="text-xs text-ink-faint">{t("int.neverChanges")}</p>
            {err && <Alert>{err}</Alert>}
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={onClose}>{t("ui.close")}</Button>
              <Button type="submit" loading={busy}>{insight.review ? t("int.saveNewReview") : t("int.markReviewed")}</Button>
            </div>
          </form>
        ) : (
          <p className="text-sm text-ink-soft">{t("int.onlySpecialistReview")}</p>
        )}
      </div>
    </Modal>
  );
}

const DRAFTS: Draft["kind"][] = ["summary", "report_section", "review_questions"];

function DraftsPanel({ childId, from, to, ai, canWrite }: { childId: number; from: string; to: string; ai: Intelligence["ai"]; canWrite: boolean }) {
  const { t } = useI18n();
  const [draft, setDraft] = useState<Draft | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function make(kind: Draft["kind"]) {
    setBusy(kind);
    setErr(null);
    setSaved(false);
    try {
      const d = await api<Draft>(`/children/${childId}/drafts`, { method: "POST", body: { kind, period_from: from, period_to: to } });
      setDraft(d);
      setText(d.text);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }
  async function approve() {
    if (!draft) return;
    setBusy("approve");
    setErr(null);
    try {
      await api(`/children/${childId}/drafts/approve`, { method: "POST", body: { kind: draft.kind, content: text, from_draft: true } });
      setSaved(true);
      setDraft(null);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card title={t("int.drafts")} description={t("int.draftsDesc")}>
      <Alert tone={ai.configured ? "info" : "warn"}>{ai.message}</Alert>
      {!canWrite ? (
        <p className="mt-3 text-sm text-ink-soft">{t("int.onlySpecialistDrafts")}</p>
      ) : (
        <div className="mt-3 space-y-4">
          <div className="flex flex-wrap gap-2">
            {DRAFTS.map((k) => (
              <Button key={k} variant="secondary" loading={busy === k} onClick={() => make(k)}>{t(`int.draft.${k}` as Key)}</Button>
            ))}
          </div>
          {err && <Alert>{err}</Alert>}
          {saved && <Alert tone="ok">{t("int.draftSaved")}</Alert>}
          {draft && (
            <section aria-label={t("int.drafts")} className="space-y-3 rounded-xl border border-warn-fg/40 p-4">
              <p className="text-sm font-semibold text-warn-fg">{t("int.draftLabel", { label: draft.label })}</p>
              <p className="text-xs text-ink-faint">{t("int.draftMeta", { title: draft.title, from: fmtDate(draft.period.from), to: fmtDate(draft.period.to), n: draft.evidence.length })}</p>
              <p className="text-xs text-ink-faint">{t("int.draftEnglishNote")}</p>
              <TextArea label={t("int.editBefore")} rows={10} value={text} onChange={(e) => setText(e.target.value)} />
              <div className="flex flex-wrap justify-end gap-2">
                <Button variant="secondary" onClick={() => setDraft(null)}>{t("int.discard")}</Button>
                <Button loading={busy === "approve"} disabled={!text.trim()} onClick={approve}>{t("int.approveSave")}</Button>
              </div>
            </section>
          )}
        </div>
      )}
    </Card>
  );
}
