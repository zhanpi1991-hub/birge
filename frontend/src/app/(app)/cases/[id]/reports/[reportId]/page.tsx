"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { RoleGate } from "@/components/AppShell";
import { Alert, AsyncBoundary, Badge, Button, Logo, Modal, StatTile, TextArea, TextField, useAsync } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtDate, fmtDateTime, pct } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { en, type Key } from "@/locales/en";
import type { ReportDetail, ReportEdits } from "@/lib/types";

const BASIS = {
  recorded: { tone: "neutral" },
  calculated: { tone: "info" },
  interpretation: { tone: "warn" },
} as const;
function Basis({ kind }: { kind: keyof typeof BASIS }) {
  const { t } = useI18n();
  return <Badge tone={BASIS[kind].tone}>{t(`rb.basis.${kind}`)}</Badge>;
}

function Section({ title, basis, children }: { title: string; basis: (keyof typeof BASIS)[]; children: React.ReactNode }) {
  return (
    <section className="space-y-3 break-inside-avoid-page">
      <div className="flex flex-wrap items-center gap-2 border-b border-line pb-1">
        <h2 className="text-base font-semibold">{title}</h2>
        {basis.map((b) => <Basis key={b} kind={b} />)}
      </div>
      {children}
    </section>
  );
}

/** A text box on screen and plain text on paper; read-only reports show text only. */
function Written({ label, value, onChange, editable, hint, rows = 4, max = 2000 }: { label: string; value: string; onChange: (v: string) => void; editable: boolean; hint?: string; rows?: number; max?: number }) {
  const { t } = useI18n();
  return (
    <div>
      {editable && (
        <div className="no-print">
          <TextArea label={label} hint={hint} rows={rows} maxLength={max} value={value} onChange={(e) => onChange(e.target.value)} />
        </div>
      )}
      <div className={editable ? "hidden print:block" : ""}>
        <p className="text-xs font-medium text-ink-faint">{label}</p>
        {value.trim() ? <p className="whitespace-pre-line text-sm">{value}</p> : <p className="text-sm italic text-ink-faint">{t("rb.notWritten")}</p>}
      </div>
    </div>
  );
}

export default function ReportBuilderPage() {
  return (
    <RoleGate roles={["admin", "specialist"]}>
      <Inner />
    </RoleGate>
  );
}

function Inner() {
  const { t } = useI18n();
  const { id, reportId } = useParams<{ id: string; reportId: string }>();
  const router = useRouter();
  const { me } = useAuth();
  const isSpecialist = me?.role === "specialist";
  const q = useAsync(() => api<ReportDetail>(`/reports/${reportId}`), [reportId]);
  const [r, setR] = useState<ReportDetail | null>(null);
  const [edits, setEdits] = useState<ReportEdits | null>(null);
  const [title, setTitle] = useState("");
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [approving, setApproving] = useState(false);

  const adopt = (d: ReportDetail) => {
    setR(d);
    setEdits(d.edits);
    setTitle(d.title);
    setDirty(false);
  };
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (q.data) adopt(q.data);
  }, [q.data]);

  async function call<T>(label: string, fn: () => Promise<T>, done?: string) {
    setBusy(label);
    setErr(null);
    setNote(null);
    try {
      const out = await fn();
      if (done) setNote(done);
      return out;
    } catch (e) {
      setErr(errorMessage(e));
      return undefined;
    } finally {
      setBusy(null);
    }
  }
  const save = async () => {
    if (!edits || !r) return undefined;
    const d = await call("save", () => api<ReportDetail>(`/reports/${r.id}`, { method: "PATCH", body: { title, ...edits } }), t("rb.saved"));
    if (d) adopt(d);
    return d;
  };
  const refresh = async () => {
    const d = await call("refresh", () => api<ReportDetail>(`/reports/${reportId}/refresh`, { method: "POST" }), t("rb.refreshed"));
    if (d) adopt(d);
  };
  const print = async () => {
    await api(`/reports/${reportId}/print-log`, { method: "POST" }).catch(() => {});
    window.print();
  };
  const patch = (p: Partial<ReportEdits>) => {
    setEdits((e) => (e ? { ...e, ...p } : e));
    setDirty(true);
  };

  return (
    <AsyncBoundary loading={q.loading && !r} error={q.error} onRetry={q.reload}>
      {r && edits && (
        <div className="space-y-5">
          <div className="no-print space-y-3">
            <Link href={`/cases/${id}/reports`} className="text-sm text-brand-700 hover:underline">{t("rb.allReports")}</Link>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={r.status === "approved" ? "ok" : "warn"}>{r.status === "approved" ? t("rb.approvedBadge", { date: fmtDate(r.approved_at), who: r.approved_by ?? "" }) : t("rb.draftBadge")}</Badge>
              {r.status === "approved" && <Badge tone={r.shared_with_family ? "info" : "neutral"}>{r.shared_with_family ? t("rb.sharedBadge") : t("rb.notSharedBadge")}</Badge>}
            </div>
            {err && <Alert>{err}</Alert>}
            {note && <Alert tone="ok">{note}</Alert>}
            {r.stale && r.can_edit && (
              <Alert tone="warn">
                {t("rb.staleAlert")}{" "}
                <Button variant="secondary" loading={busy === "refresh"} onClick={refresh}>{t("rb.refresh")}</Button>
              </Alert>
            )}
            <div className="flex flex-wrap gap-2">
              {r.can_edit && <Button loading={busy === "save"} disabled={!dirty} onClick={save}>{t("rb.saveDraft")}</Button>}
              {r.can_edit && <Button variant="secondary" disabled={r.stale} onClick={() => setApproving(true)}>{t("rb.reviewApprove")}</Button>}
              {r.can_edit && <Button variant="ghost" onClick={async () => { if (window.confirm(t("rb.deleteConfirm"))) { await call("delete", () => api(`/reports/${r.id}`, { method: "DELETE" })); router.push(`/cases/${id}/reports`); } }}>{t("rb.deleteDraft")}</Button>}
              {isSpecialist && r.status === "approved" && !r.shared_with_family && (
                <Button variant="secondary" loading={busy === "share"} onClick={async () => { const d = await call("share", () => api<ReportDetail>(`/reports/${r.id}/sharing`, { method: "POST", body: { shared: true } }), t("rb.sharedDone")); if (d) adopt(d); }}>{t("rb.share")}</Button>
              )}
              {isSpecialist && r.status === "approved" && r.shared_with_family && (
                <Button variant="secondary" loading={busy === "share"} onClick={async () => { const d = await call("share", () => api<ReportDetail>(`/reports/${r.id}/sharing`, { method: "POST", body: { shared: false } }), t("rb.stoppedDone")); if (d) adopt(d); }}>{t("rb.stopShare")}</Button>
              )}
              <Button variant="secondary" onClick={print}>{t("rep.print")}</Button>
            </div>
            <p className="text-xs text-ink-faint">
              {t("rb.legend")} <Basis kind="recorded" /> {t("rb.legendRecorded")} <Basis kind="calculated" /> {t("rb.legendCalculated")} <Basis kind="interpretation" /> {t("rb.legendInterp")}
            </p>
          </div>

          <article className="print-page space-y-8 rounded-xl border border-line bg-surface p-6 sm:p-8" aria-label={r.title}>
            <header className="border-b border-line pb-4">
              <Logo />
              {r.can_edit ? (
                <div className="no-print mt-3"><TextField label={t("rb.reportTitle")} value={title} maxLength={200} onChange={(e) => { setTitle(e.target.value); setDirty(true); }} /></div>
              ) : null}
              <h1 className={`mt-3 text-2xl font-semibold tracking-tight ${r.can_edit ? "hidden print:block" : ""}`}>{title}</h1>
              <p className="text-sm text-ink-soft">{r.child.case_code} · {r.child.display_name} · {fmtDate(r.period.from)} – {fmtDate(r.period.to)} {t("rb.periodDays", { n: r.snapshot.period.days })}</p>
              <p className="text-xs text-ink-faint">
                {t("rb.recordsRead", { when: fmtDateTime(r.snapshot.generated_at), who: r.created_by, state: r.status === "approved" ? t("rb.stateApproved", { date: fmtDate(r.approved_at), who: r.approved_by ?? "" }) : t("rb.stateDraft") })}
              </p>
            </header>

            <Section title={t("rb.sec.activity")} basis={["calculated", "recorded"]}>
              {r.snapshot.activity.completion.due === 0 ? (
                <p className="text-sm text-ink-soft">{t("rb.noDue")}</p>
              ) : (
                <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                  <StatTile label={t("rb.due")} value={r.snapshot.activity.completion.due} />
                  <StatTile label={t("rb.recordedCompleted")} value={`${r.snapshot.activity.completion.completed} (${pct(r.snapshot.activity.completion.completion_rate)})`} hint={t("rb.onTimeLate", { a: r.snapshot.activity.completion.completed_on_time, b: r.snapshot.activity.completion.completed_late })} />
                  <StatTile label={t("rb.notCompleted")} value={r.snapshot.activity.completion.not_completed} />
                  <StatTile label={t("rb.overdueNow")} value={r.snapshot.activity.overdue_count} hint={t("rb.asOf", { date: fmtDate(r.snapshot.activity.overdue_as_of) })} />
                </div>
              )}
              {r.snapshot.activity.incomplete_in_period.length > 0 && (
                <div>
                  <p className="text-xs font-medium text-ink-faint">{t("rb.stillOpen")}</p>
                  <ul className="list-disc pl-5 text-sm">{r.snapshot.activity.incomplete_in_period.map((e) => <li key={e.ref}>{e.label}</li>)}</ul>
                </div>
              )}
              <p className="text-xs text-ink-faint">{t("rb.countsNote")}</p>
            </Section>

            <Section title={t("rb.sec.goals")} basis={["recorded", "calculated", "interpretation"]}>
              {r.snapshot.goals.length === 0 && <p className="text-sm text-ink-soft">{t("rb.noGoalsIncluded")}</p>}
              {r.snapshot.goals.map((g) => {
                const gid = String(g.id);
                const familyOk = r.family_preview.goals.some((x) => x.id === g.id);
                const mine = r.snapshot.milestones.filter((m) => m.goal_id === g.id);
                return (
                  <div key={g.id} className="space-y-2 rounded-lg border border-line p-3 break-inside-avoid-page">
                    <div className="flex flex-wrap items-center justify-between gap-2"><p className="font-medium">{g.title}</p><span className="text-sm text-ink-soft">{t("rb.statusRecorded", { status: `status.goal.${g.status}` in en ? t(`status.goal.${g.status}` as Key) : g.status })}</span></div>
                    <p className="text-sm text-ink-soft">{t("rb.baselineTarget", { b: g.baseline ?? t("rb.notRecordedEm"), t: g.target ?? t("rb.notRecordedEm") })}</p>
                    <p className="text-sm">
                      <Basis kind="calculated" /> {t("rb.goalCalc", { done: g.activities_completed, due: g.activities_due, recent: g.recent_evidence, days: r.snapshot.evidence_days, last: g.last_evidence ? fmtDate(g.last_evidence) : t("int.none") })}
                    </p>
                    {mine.map((m) => (
                      <p key={m.id} className="text-sm"><Basis kind="recorded" /> {t("rb.milestoneLine", { date: fmtDate(m.date), status: `status.goal.${m.status}` in en ? t(`status.goal.${m.status}` as Key) : m.status, note: m.note })}</p>
                    ))}
                    <Written label={t("rb.goalInternal")} editable={r.can_edit} value={edits.goal_texts[gid]?.specialist ?? ""} onChange={(v) => patch({ goal_texts: { ...edits.goal_texts, [gid]: { ...edits.goal_texts[gid], specialist: v } } })} rows={3} />
                    {familyOk ? (
                      <Written label={t("rb.goalFamily")} editable={r.can_edit} value={edits.goal_texts[gid]?.family ?? ""} onChange={(v) => patch({ goal_texts: { ...edits.goal_texts, [gid]: { ...edits.goal_texts[gid], family: v } } })} rows={2} max={1000} />
                    ) : (
                      <p className="no-print text-xs text-ink-faint">{t("rb.goalNotFamily")}</p>
                    )}
                  </div>
                );
              })}
            </Section>

            <Section title={t("rb.sec.observations")} basis={["recorded"]}>
              {r.snapshot.observations.length === 0 ? <p className="text-sm text-ink-soft">{t("rb.noObs")}</p> : (
                <ol className="space-y-2">
                  {r.snapshot.observations.map((o) => (
                    <li key={o.ref} className="grid grid-cols-[6.5rem_1fr] gap-3 text-sm"><span className="text-ink-faint">{fmtDate(o.date)}</span><span>{o.text}{o.follow_up && <span className="block text-ink-soft">{t("rb.followUpNoted", { text: o.follow_up })}</span>}</span></li>
                  ))}
                </ol>
              )}
            </Section>

            <Section title={t("rb.sec.insights")} basis={["calculated", "interpretation"]}>
              {r.snapshot.insights.length === 0 ? <p className="text-sm text-ink-soft">{t("rb.noInsights")}</p> : r.snapshot.insights.map((i) => (
                <div key={i.key} className="space-y-1 rounded-lg border border-line p-3 text-sm break-inside-avoid-page">
                  <p className="font-medium">{i.title}</p>
                  <p><Basis kind="calculated" /> {i.summary}</p>
                  <p className="text-xs text-ink-faint">{t("rb.supportCount", { n: i.evidence.length, caveat: i.caveat })}</p>
                  {i.review.interpretation && <p><Basis kind="interpretation" /> {i.review.interpretation} <span className="text-ink-faint">({i.review.reviewed_by}, {fmtDate(i.review.reviewed_at)})</span></p>}
                  {i.review.changed_since_review && <p className="text-warn-fg">{t("rb.changedAfter")}</p>}
                </div>
              ))}
              {r.snapshot.unreviewed_insight_count > 0 && <p className="text-xs text-ink-faint">{t("rb.unreviewed", { n: r.snapshot.unreviewed_insight_count })}</p>}
            </Section>

            <Section title={t("rb.sec.missing")} basis={["calculated"]}>
              {r.snapshot.missing.length === 0 ? <p className="text-sm text-ink-soft">{t("rb.noGaps")}</p> : (
                <ul className="space-y-2 text-sm">{r.snapshot.missing.map((m, i) => <li key={m.code + i}>{`rb.missing.${m.code}` in en ? t(`rb.missing.${m.code}` as Key) : <><span className="font-medium">{m.title}.</span> {m.summary}</>}</li>)}</ul>
              )}
            </Section>

            <Section title={t("rb.sec.interp")} basis={["interpretation"]}>
              <Written label={t("rb.interpLabel")} editable={r.can_edit} value={edits.interpretation ?? ""} onChange={(v) => patch({ interpretation: v })} rows={6} max={4000} hint={t("rb.interpHint")} />
            </Section>

            <Section title={t("rb.sec.limits")} basis={["calculated", "interpretation"]}>
              <ul className="list-disc pl-5 text-sm text-ink-soft">{r.snapshot.limitations.map((l) => <li key={l.code}>{`rb.limit.${l.code}` in en ? t(`rb.limit.${l.code}` as Key) : l.text}</li>)}</ul>
              <Written label={t("rb.limitsExtra")} editable={r.can_edit} value={edits.limitations_note ?? ""} onChange={(v) => patch({ limitations_note: v })} rows={3} />
            </Section>

            <Section title={t("rb.sec.followups")} basis={["interpretation"]}>
              <FollowUps edits={edits} editable={r.can_edit} onChange={(f) => patch({ follow_ups: f })} />
            </Section>

            <Section title={t("rb.sec.family")} basis={["interpretation"]}>
              <Written label={t("rb.familySummary")} editable={r.can_edit} value={edits.family_summary ?? ""} onChange={(v) => patch({ family_summary: v })} rows={5} hint={t("rb.familySummaryHint")} />
              <FamilyPreview r={r} dirty={dirty} />
            </Section>
          </article>

          {approving && edits && <ApproveModal r={r} saved={!dirty} onSave={save} onClose={() => setApproving(false)} onDone={(d) => { adopt(d); setApproving(false); setNote(t("rb.approvedDone")); }} />}
        </div>
      )}
    </AsyncBoundary>
  );
}

function FollowUps({ edits, editable, onChange }: { edits: ReportEdits; editable: boolean; onChange: (f: ReportEdits["follow_ups"]) => void }) {
  const { t } = useI18n();
  const rows = edits.follow_ups;
  if (!editable)
    return rows.length === 0 ? <p className="text-sm text-ink-soft">{t("rb.fu.none")}</p> : (
      <ul className="list-disc pl-5 text-sm">{rows.map((f, i) => <li key={i}>{f.text}{f.due ? t("rb.fu.by", { date: fmtDate(f.due) }) : ""}{f.family_visible ? t("rb.fu.shared") : ""}</li>)}</ul>
    );
  return (
    <div className="space-y-2">
      <p className="text-xs text-ink-faint">{t("rb.fu.hint")}</p>
      {rows.map((f, i) => (
        <div key={i} className="no-print flex flex-wrap items-end gap-2 rounded-lg border border-line p-2">
          <TextField label={t("rb.fu.action", { n: i + 1 })} value={f.text} maxLength={500} onChange={(e) => onChange(rows.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)))} />
          <TextField label={t("rb.fu.due")} type="date" value={f.due ?? ""} onChange={(e) => onChange(rows.map((x, j) => (j === i ? { ...x, due: e.target.value || null } : x)))} />
          <label className="flex items-center gap-2 pb-2 text-sm"><input type="checkbox" checked={f.family_visible} onChange={(e) => onChange(rows.map((x, j) => (j === i ? { ...x, family_visible: e.target.checked } : x)))} />{t("rb.fu.family")}</label>
          <Button variant="ghost" onClick={() => onChange(rows.filter((_, j) => j !== i))} aria-label={t("rb.fu.remove", { n: i + 1 })}>{t("ui.remove")}</Button>
        </div>
      ))}
      <ul className="hidden list-disc pl-5 text-sm print:block">{rows.map((f, i) => <li key={i}>{f.text}{f.due ? t("rb.fu.by", { date: fmtDate(f.due) }) : ""}</li>)}</ul>
      <Button variant="secondary" className="no-print" onClick={() => onChange([...rows, { text: "", due: null, family_visible: false }])}>{t("rb.fu.add")}</Button>
    </div>
  );
}

function FamilyPreview({ r, dirty }: { r: ReportDetail; dirty: boolean }) {
  const { t } = useI18n();
  const f = r.family_preview;
  return (
    <div className="no-print rounded-lg border border-dashed border-line bg-canvas p-3 text-sm" aria-label={t("rb.fp.aria")}>
      <p className="mb-1 font-medium">{t("rb.fp.title")}{r.status === "draft" ? t("rb.fp.draftSuffix") : ""}</p>
      {dirty && <p className="text-xs text-warn-fg">{t("rb.fp.unsaved")}</p>}
      <p>{f.summary ?? <em className="text-ink-faint">{t("rb.fp.noSummary")}</em>}</p>
      <p className="mt-1 text-ink-soft">{t("rb.fp.line", { acts: f.activity.due ? t("rb.fp.acts", { done: f.activity.completed, due: f.activity.due }) : t("rb.fp.actsNone"), g: f.goals.length, f: f.follow_ups.length })}</p>
    </div>
  );
}

function ApproveModal({ r, saved, onSave, onClose, onDone }: { r: ReportDetail; saved: boolean; onSave: () => Promise<ReportDetail | undefined>; onClose: () => void; onDone: (d: ReportDetail) => void }) {
  const { t } = useI18n();
  const [confirm, setConfirm] = useState(false);
  const [share, setShare] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const hasSummary = Boolean(r.edits.family_summary?.trim());
  async function go() {
    setBusy(true);
    setErr(null);
    try {
      if (!saved && !(await onSave())) throw new Error(t("rb.ap.saveFirst"));
      onDone(await api<ReportDetail>(`/reports/${r.id}/approve`, { method: "POST", body: { confirm: true, share_with_family: share } }));
    } catch (e) {
      setErr(errorMessage(e));
      setBusy(false);
    }
  }
  return (
    <Modal title={t("rb.ap.title")} onClose={onClose}>
      <div className="space-y-3 text-sm">
        <p>{t("rb.ap.text")}</p>
        <label className="flex items-start gap-2"><input type="checkbox" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />{t("rb.ap.confirm")}</label>
        <label className="flex items-start gap-2"><input type="checkbox" checked={share} disabled={!hasSummary} onChange={(e) => setShare(e.target.checked)} />{t("rb.ap.share")}</label>
        {!hasSummary && <p className="text-xs text-ink-faint">{t("rb.ap.needSummary")}</p>}
        {!saved && <p className="text-xs text-ink-faint">{t("rb.ap.willSave")}</p>}
        {err && <Alert>{err}</Alert>}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>{t("common.cancel")}</Button>
          <Button loading={busy} disabled={!confirm} onClick={go}>{t("rb.ap.approve")}</Button>
        </div>
      </div>
    </Modal>
  );
}
