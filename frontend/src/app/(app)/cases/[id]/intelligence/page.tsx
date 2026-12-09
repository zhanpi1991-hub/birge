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
import type { Draft, Insight, Intelligence } from "@/lib/types";

const TYPE_LABEL: Record<Insight["type"], string> = {
  repeated_theme: "Recurring wording",
  frequently_incomplete: "Often incomplete",
  activity_change: "Change between periods",
  insufficient_evidence: "Few recent records",
  data_gap: "Missing or inconsistent record",
};
const iso = (d: Date) => d.toISOString().slice(0, 10);
const daysAgo = (n: number) => iso(new Date(Date.now() - n * 86400000));
const pct = (r: number | null) => (r === null ? "n/a" : `${Math.round(r * 100)}%`);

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
      <Link href={`/cases/${id}`} className="text-sm text-brand-700 hover:underline">← Back to case</Link>
      <PageHeader
        title="Specialist intelligence"
        subtitle={data ? `${data.child.case_code} · ${data.child.display_name}` : "Calculated from recorded data"}
      />

      <form
        className="no-print flex flex-wrap items-end gap-3 rounded-xl border border-line bg-surface p-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (!invalid) setApplied({ from, to, evidenceDays, compare });
        }}
        aria-label="Period filters"
      >
        <div className="flex gap-2" role="group" aria-label="Quick periods">
          {[7, 28, 90].map((n) => (
            <Button key={n} variant="secondary" onClick={() => preset(n)}>Last {n} days</Button>
          ))}
        </div>
        <TextField label="From" type="date" value={from} max={to} onChange={(e) => setFrom(e.target.value)} />
        <TextField label="To" type="date" value={to} min={from} onChange={(e) => setTo(e.target.value)} />
        <label className="text-sm">
          <span className="mb-1 block font-medium">Evidence window</span>
          <select value={evidenceDays} onChange={(e) => setEvidenceDays(Number(e.target.value))} className="rounded-lg border border-line bg-surface px-2 py-2 text-sm">
            {[14, 21, 30, 60].map((n) => <option key={n} value={n}>{n} days</option>)}
          </select>
        </label>
        <label className="flex items-center gap-2 pb-2 text-sm">
          <input type="checkbox" checked={compare} onChange={(e) => setCompare(e.target.checked)} />
          Compare with previous period
        </label>
        <Button type="submit" disabled={invalid}>Apply</Button>
        {invalid && <p role="alert" className="w-full text-sm text-bad-fg">The start date must not be after the end date.</p>}
      </form>

      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        {data && (
          <>
            <Alert tone="info">{data.notice}</Alert>
            <p className="text-sm text-ink-soft">
              Period {fmtDate(data.period.from)} – {fmtDate(data.period.to)} ({data.period.days} days). {data.definitions.timezone}
            </p>

            <section aria-label="Key figures" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatTile label="Activities due" value={data.completion.due} hint={data.definitions.due} />
              <StatTile label="Recorded completed" value={data.completion.due ? `${data.completion.completed} (${pct(data.completion.completion_rate)})` : "—"} hint={data.completion.due ? `${data.completion.completed_on_time} on time, ${data.completion.completed_late} late. ${data.definitions.completed}` : "No activities were due, so no rate is shown."} />
              <StatTile label="Overdue now" value={data.overdue.count} tone={data.overdue.count ? "warn" : undefined} hint={data.definitions.overdue} />
              <StatTile label="Observations" value={data.timeline.filter((t) => t.kind === "observation").length} hint="Session observations recorded in the period." />
            </section>

            <Card title="Activity trend" description="Recorded activity over time">
              <TrendChart
                points={data.series.points}
                granularity={data.series.granularity}
                title="Activities due and completed"
                description={`Per ${data.series.granularity}. “Due” is counted on the due date; “completed” on the date completion was recorded (Almaty time). They answer different questions, so bars need not match.`}
              />
            </Card>

            {data.comparison && (
              <Card title="Period comparison" description="This period against the one immediately before it">
                <ComparisonBars
                  current={data.comparison.current}
                  previous={data.comparison.previous}
                  title="Share of due activities recorded as completed"
                  description={data.definitions.comparison}
                />
                <dl className="mt-3 grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
                  <div><dt className="text-ink-faint">Observations</dt><dd>{data.comparison.current.observations} vs {data.comparison.previous.observations}</dd></div>
                  <div><dt className="text-ink-faint">Milestone entries</dt><dd>{data.comparison.current.milestone_entries} vs {data.comparison.previous.milestone_entries}</dd></div>
                </dl>
                {data.comparison.small_numbers && <p className="mt-3 text-sm text-warn-fg">Fewer than 5 activities were due in a period, so this comparison is only indicative.</p>}
                <p className="mt-2 text-xs text-ink-faint">{data.comparison.note}</p>
              </Card>
            )}

            <Card title="Overdue activities" description={`Open activities past their due date, as of ${fmtDate(data.overdue.as_of)}`}>
              {data.overdue.count === 0 ? (
                <EmptyState title="Nothing is overdue" hint="No open activity has a due date in the past." />
              ) : (
                <div className="grid gap-6 lg:grid-cols-[18rem_1fr]">
                  <BandBars bands={data.overdue.bands} title="Days overdue" description="How long open activities have been past due." />
                  <ul className="divide-y divide-line text-sm">
                    {data.overdue.items.map((o) => (
                      <li key={o.id} className="flex justify-between gap-3 py-2"><span>{o.label}</span><Badge tone="warn">{o.days_overdue} d</Badge></li>
                    ))}
                  </ul>
                </div>
              )}
            </Card>

            <Card title="Goals" description={`Goals needing review and how much recent evidence each has (window: ${data.evidence_days} days before ${fmtDate(data.period.to)})`}>
              {data.goals.length === 0 ? (
                <EmptyState title="No goals yet" hint="Goals appear here once a support plan has them." />
              ) : (
                <ul className="divide-y divide-line">
                  {data.goals.map((g) => (
                    <li key={g.id} className="flex flex-wrap items-start justify-between gap-3 py-3">
                      <div>
                        <p className="font-medium">{g.title}</p>
                        <p className="text-sm text-ink-soft">
                          Status: {g.status.replace(/_/g, " ")} · {g.recent_evidence} recent record(s) · last record {g.last_evidence ? fmtDate(g.last_evidence) : "none"}
                        </p>
                        {g.milestones_in_period.map((m) => (
                          <p key={m.id} className="text-sm text-ink-soft">Milestone entry {fmtDate(m.date)}: {m.note}</p>
                        ))}
                      </div>
                      <div className="flex gap-2">
                        {g.review_reason && <Badge tone="warn">Review: {g.review_reason}</Badge>}
                        {!g.has_recent_evidence && !["milestone_reached", "discontinued"].includes(g.status) && <Badge tone="neutral">No recent records</Badge>}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card title="Insights" description="Patterns found by fixed rules. Each lists the records and period it uses.">
              {data.insights.length === 0 ? (
                <EmptyState title="No insights for this period" hint="Nothing met a rule's threshold. That is not a statement that nothing happened." />
              ) : (
                <ul className="space-y-3">
                  {data.insights.map((i) => (
                    <li key={i.key} className="rounded-xl border border-line p-4">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <div className="mb-1 flex flex-wrap gap-2">
                            <Badge tone={i.type === "data_gap" ? "warn" : "info"}>{TYPE_LABEL[i.type]}</Badge>
                            {i.review && <Badge tone={i.review.changed_since_review ? "warn" : "ok"}>{i.review.changed_since_review ? "Records changed since review" : "Reviewed"}</Badge>}
                          </div>
                          <p className="font-medium">{i.title}</p>
                          <p className="mt-1 text-sm text-ink-soft">{i.summary}</p>
                          <p className="mt-1 text-xs text-ink-faint">{i.evidence.length} record(s) · {fmtDate(i.period.from)} – {fmtDate(i.period.to)}</p>
                        </div>
                        <Button variant="secondary" onClick={() => setOpen(i)} aria-label={`Inspect: ${i.title}`}>Inspect</Button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card title="Observation timeline" description="Session observations and documented milestone entries in the period, newest first">
              {data.timeline.length === 0 ? (
                <EmptyState title="No observations or milestone entries" hint="Nothing was recorded between these dates." />
              ) : (
                <ol className="space-y-3">
                  {data.timeline.map((t) => (
                    <li key={t.ref} className="grid grid-cols-[6.5rem_1fr] gap-3 text-sm">
                      <span className="text-ink-faint">{fmtDate(t.date)}</span>
                      <span>
                        <Badge tone={t.kind === "milestone" ? "ok" : "neutral"}>{t.kind === "milestone" ? "Milestone entry" : "Observation"}</Badge>{" "}
                        {t.text}
                        {t.follow_up && <span className="mt-1 block text-ink-soft">Follow-up: {t.follow_up}</span>}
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
        <section aria-label="Supporting records">
          <h3 className="text-sm font-semibold">Supporting records ({insight.evidence.length})</h3>
          <p className="text-xs text-ink-faint">Period used: {fmtDate(insight.period.from)} – {fmtDate(insight.period.to)}</p>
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
          <section aria-label="Current review" className="rounded-lg border border-line p-3 text-sm">
            <p className="font-medium">Reviewed by {insight.review.reviewed_by} on {fmtDate(insight.review.reviewed_at)}</p>
            {insight.review.changed_since_review && <p className="text-warn-fg">The records behind this insight have changed since this review.</p>}
            {insight.review.interpretation && <p className="mt-1">Interpretation: {insight.review.interpretation}</p>}
            {insight.review.follow_up && (
              <p className="mt-1">
                Follow-up{insight.review.follow_up_due ? ` (due ${fmtDate(insight.review.follow_up_due)})` : ""}: {insight.review.follow_up}{" "}
                {insight.review.follow_up_done ? <Badge tone="ok">Done</Badge> : canWrite && <Button variant="ghost" loading={busy} onClick={done}>Mark follow-up done</Button>}
              </p>
            )}
          </section>
        )}
        {canWrite ? (
          <form onSubmit={(e) => { e.preventDefault(); void save(); }} className="space-y-3" aria-label="Review this insight">
            <TextArea label="Your interpretation (optional)" rows={3} maxLength={3000} value={interpretation} onChange={(e) => setInterpretation(e.target.value)} hint="Your own words. This is saved as your review, not as a finding." />
            <TextArea label="Follow-up action (optional)" rows={2} maxLength={1000} value={followUp} onChange={(e) => setFollowUp(e.target.value)} />
            <TextField label="Follow-up due date" type="date" value={due} onChange={(e) => setDue(e.target.value)} disabled={!followUp.trim()} />
            <p className="text-xs text-ink-faint">Reviewing never changes goals, plans or activities.</p>
            {err && <Alert>{err}</Alert>}
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={onClose}>Close</Button>
              <Button type="submit" loading={busy}>{insight.review ? "Save a new review" : "Mark as reviewed"}</Button>
            </div>
          </form>
        ) : (
          <p className="text-sm text-ink-soft">Only the assigned specialist can review an insight.</p>
        )}
      </div>
    </Modal>
  );
}

const DRAFTS: { kind: Draft["kind"]; label: string }[] = [
  { kind: "summary", label: "Summarise observations" },
  { kind: "report_section", label: "Draft a report section" },
  { kind: "review_questions", label: "Suggest review-meeting questions" },
];

function DraftsPanel({ childId, from, to, ai, canWrite }: { childId: number; from: string; to: string; ai: Intelligence["ai"]; canWrite: boolean }) {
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
    <Card title="Drafts" description="Starting points for your own writing. Nothing is saved or shared until you approve it.">
      <Alert tone={ai.configured ? "info" : "warn"}>{ai.message}</Alert>
      {!canWrite ? (
        <p className="mt-3 text-sm text-ink-soft">Only the assigned specialist can generate and approve drafts.</p>
      ) : (
        <div className="mt-3 space-y-4">
          <div className="flex flex-wrap gap-2">
            {DRAFTS.map((d) => (
              <Button key={d.kind} variant="secondary" loading={busy === d.kind} onClick={() => make(d.kind)}>{d.label}</Button>
            ))}
          </div>
          {err && <Alert>{err}</Alert>}
          {saved && <Alert tone="ok">Saved to this case as a private note. It is not shared with the family.</Alert>}
          {draft && (
            <section aria-label="Draft" className="space-y-3 rounded-xl border border-warn-fg/40 p-4">
              <p className="text-sm font-semibold text-warn-fg">DRAFT — {draft.label}</p>
              <p className="text-xs text-ink-faint">{draft.title} · {fmtDate(draft.period.from)} – {fmtDate(draft.period.to)} · based on {draft.evidence.length} record(s)</p>
              <TextArea label="Edit before approving" rows={10} value={text} onChange={(e) => setText(e.target.value)} />
              <div className="flex flex-wrap justify-end gap-2">
                <Button variant="secondary" onClick={() => setDraft(null)}>Discard</Button>
                <Button loading={busy === "approve"} disabled={!text.trim()} onClick={approve}>Approve and save privately</Button>
              </div>
            </section>
          )}
        </div>
      )}
    </Card>
  );
}
