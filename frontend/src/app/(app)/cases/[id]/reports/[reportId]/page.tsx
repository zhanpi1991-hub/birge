"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { RoleGate } from "@/components/AppShell";
import { Alert, AsyncBoundary, Badge, Button, Logo, Modal, StatTile, TextArea, TextField, useAsync } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { GOAL_STATUS_LABEL, fmtDate, fmtDateTime, pct } from "@/lib/format";
import type { ReportDetail, ReportEdits } from "@/lib/types";

const BASIS = {
  recorded: { label: "Recorded fact", tone: "neutral" },
  calculated: { label: "Calculated", tone: "info" },
  interpretation: { label: "Specialist interpretation", tone: "warn" },
} as const;
function Basis({ kind }: { kind: keyof typeof BASIS }) {
  return <Badge tone={BASIS[kind].tone}>{BASIS[kind].label}</Badge>;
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
  return (
    <div>
      {editable && (
        <div className="no-print">
          <TextArea label={label} hint={hint} rows={rows} maxLength={max} value={value} onChange={(e) => onChange(e.target.value)} />
        </div>
      )}
      <div className={editable ? "hidden print:block" : ""}>
        <p className="text-xs font-medium text-ink-faint">{label}</p>
        {value.trim() ? <p className="whitespace-pre-line text-sm">{value}</p> : <p className="text-sm italic text-ink-faint">Not written.</p>}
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
    const d = await call("save", () => api<ReportDetail>(`/reports/${r.id}`, { method: "PATCH", body: { title, ...edits } }), "Draft saved.");
    if (d) adopt(d);
    return d;
  };
  const refresh = async () => {
    const d = await call("refresh", () => api<ReportDetail>(`/reports/${reportId}/refresh`, { method: "POST" }), "Records re-read. Your own text was kept.");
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
            <Link href={`/cases/${id}/reports`} className="text-sm text-brand-700 hover:underline">← All reports</Link>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={r.status === "approved" ? "ok" : "warn"}>{r.status === "approved" ? `Approved ${fmtDate(r.approved_at)} by ${r.approved_by}` : "Draft — private to you until you approve it"}</Badge>
              {r.status === "approved" && <Badge tone={r.shared_with_family ? "info" : "neutral"}>{r.shared_with_family ? "Shared with family" : "Not shared with family"}</Badge>}
            </div>
            {err && <Alert>{err}</Alert>}
            {note && <Alert tone="ok">{note}</Alert>}
            {r.stale && r.can_edit && (
              <Alert tone="warn">
                The records have changed since this draft was generated. Refresh to re-read them (your own text is kept). You cannot approve a stale draft.{" "}
                <Button variant="secondary" loading={busy === "refresh"} onClick={refresh}>Refresh from records</Button>
              </Alert>
            )}
            <div className="flex flex-wrap gap-2">
              {r.can_edit && <Button loading={busy === "save"} disabled={!dirty} onClick={save}>Save draft</Button>}
              {r.can_edit && <Button variant="secondary" disabled={r.stale} onClick={() => setApproving(true)}>Review and approve…</Button>}
              {r.can_edit && <Button variant="ghost" onClick={async () => { if (window.confirm("Delete this draft? This cannot be undone.")) { await call("delete", () => api(`/reports/${r.id}`, { method: "DELETE" })); router.push(`/cases/${id}/reports`); } }}>Delete draft</Button>}
              {isSpecialist && r.status === "approved" && !r.shared_with_family && (
                <Button variant="secondary" loading={busy === "share"} onClick={async () => { const d = await call("share", () => api<ReportDetail>(`/reports/${r.id}/sharing`, { method: "POST", body: { shared: true } }), "Shared with the family."); if (d) adopt(d); }}>Share with family</Button>
              )}
              {isSpecialist && r.status === "approved" && r.shared_with_family && (
                <Button variant="secondary" loading={busy === "share"} onClick={async () => { const d = await call("share", () => api<ReportDetail>(`/reports/${r.id}/sharing`, { method: "POST", body: { shared: false } }), "No longer shared. The family can no longer open it."); if (d) adopt(d); }}>Stop sharing</Button>
              )}
              <Button variant="secondary" onClick={print}>Print / save as PDF</Button>
            </div>
            <p className="text-xs text-ink-faint">
              Labels show where each statement comes from: <Basis kind="recorded" /> exactly as entered by people, <Basis kind="calculated" /> produced by fixed rules from those records, <Basis kind="interpretation" /> written by a specialist. Nothing here is AI-generated.
            </p>
          </div>

          <article className="print-page space-y-8 rounded-xl border border-line bg-surface p-6 sm:p-8" aria-label={r.title}>
            <header className="border-b border-line pb-4">
              <Logo />
              {r.can_edit ? (
                <div className="no-print mt-3"><TextField label="Report title" value={title} maxLength={200} onChange={(e) => { setTitle(e.target.value); setDirty(true); }} /></div>
              ) : null}
              <h1 className={`mt-3 text-2xl font-semibold tracking-tight ${r.can_edit ? "hidden print:block" : ""}`}>{title}</h1>
              <p className="text-sm text-ink-soft">{r.child.case_code} · {r.child.display_name} · {fmtDate(r.period.from)} – {fmtDate(r.period.to)} ({r.snapshot.period.days} days)</p>
              <p className="text-xs text-ink-faint">
                Records read {fmtDateTime(r.snapshot.generated_at)} · prepared by {r.created_by} ·{" "}
                {r.status === "approved" ? `approved ${fmtDate(r.approved_at)} by ${r.approved_by}` : "DRAFT — not approved"} · all dates are Kazakhstan (UTC+5) calendar dates
              </p>
            </header>

            <Section title="Activity statistics" basis={["calculated", "recorded"]}>
              {r.snapshot.activity.completion.due === 0 ? (
                <p className="text-sm text-ink-soft">No activities were due in this period, so no completion rate is shown.</p>
              ) : (
                <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                  <StatTile label="Due" value={r.snapshot.activity.completion.due} />
                  <StatTile label="Recorded completed" value={`${r.snapshot.activity.completion.completed} (${pct(r.snapshot.activity.completion.completion_rate)})`} hint={`${r.snapshot.activity.completion.completed_on_time} on time, ${r.snapshot.activity.completion.completed_late} late`} />
                  <StatTile label="Not completed" value={r.snapshot.activity.completion.not_completed} />
                  <StatTile label="Overdue now" value={r.snapshot.activity.overdue_count} hint={`as of ${fmtDate(r.snapshot.activity.overdue_as_of)}`} />
                </div>
              )}
              {r.snapshot.activity.incomplete_in_period.length > 0 && (
                <div>
                  <p className="text-xs font-medium text-ink-faint">Due in the period and still open (recorded status)</p>
                  <ul className="list-disc pl-5 text-sm">{r.snapshot.activity.incomplete_in_period.map((e) => <li key={e.ref}>{e.label}</li>)}</ul>
                </div>
              )}
              <p className="text-xs text-ink-faint">Counts of recorded activities. Completing tasks is not developmental achievement.</p>
            </Section>

            <Section title="Goals and progress summaries" basis={["recorded", "calculated", "interpretation"]}>
              {r.snapshot.goals.length === 0 && <p className="text-sm text-ink-soft">No goals are included.</p>}
              {r.snapshot.goals.map((g) => {
                const gid = String(g.id);
                const familyOk = r.family_preview.goals.some((x) => x.id === g.id);
                const mine = r.snapshot.milestones.filter((m) => m.goal_id === g.id);
                return (
                  <div key={g.id} className="space-y-2 rounded-lg border border-line p-3 break-inside-avoid-page">
                    <div className="flex flex-wrap items-center justify-between gap-2"><p className="font-medium">{g.title}</p><span className="text-sm text-ink-soft">Status (recorded): {GOAL_STATUS_LABEL[g.status] ?? g.status}</span></div>
                    <p className="text-sm text-ink-soft">Baseline: {g.baseline ?? <em>not recorded</em>} · Target: {g.target ?? <em>not recorded</em>}</p>
                    <p className="text-sm">
                      <Basis kind="calculated" /> {g.activities_completed} of {g.activities_due} linked activities completed in the period · {g.recent_evidence} record(s) in the last {r.snapshot.evidence_days} days · last record {g.last_evidence ? fmtDate(g.last_evidence) : "none"}
                    </p>
                    {mine.map((m) => (
                      <p key={m.id} className="text-sm"><Basis kind="recorded" /> Milestone entry {fmtDate(m.date)} ({GOAL_STATUS_LABEL[m.status] ?? m.status}): {m.note}</p>
                    ))}
                    <Written label="Progress summary (your interpretation, internal)" editable={r.can_edit} value={edits.goal_texts[gid]?.specialist ?? ""} onChange={(v) => patch({ goal_texts: { ...edits.goal_texts, [gid]: { ...edits.goal_texts[gid], specialist: v } } })} rows={3} />
                    {familyOk ? (
                      <Written label="Sentence for the family (shown to parents if you share)" editable={r.can_edit} value={edits.goal_texts[gid]?.family ?? ""} onChange={(v) => patch({ goal_texts: { ...edits.goal_texts, [gid]: { ...edits.goal_texts[gid], family: v } } })} rows={2} max={1000} />
                    ) : (
                      <p className="no-print text-xs text-ink-faint">This goal is not approved for family sharing, so it does not appear in the family version.</p>
                    )}
                  </div>
                );
              })}
            </Section>

            <Section title="Observations" basis={["recorded"]}>
              {r.snapshot.observations.length === 0 ? <p className="text-sm text-ink-soft">No observations are included.</p> : (
                <ol className="space-y-2">
                  {r.snapshot.observations.map((o) => (
                    <li key={o.ref} className="grid grid-cols-[6.5rem_1fr] gap-3 text-sm"><span className="text-ink-faint">{fmtDate(o.date)}</span><span>{o.text}{o.follow_up && <span className="block text-ink-soft">Follow-up noted: {o.follow_up}</span>}</span></li>
                  ))}
                </ol>
              )}
            </Section>

            <Section title="Reviewed insights" basis={["calculated", "interpretation"]}>
              {r.snapshot.insights.length === 0 ? <p className="text-sm text-ink-soft">No reviewed insight is included.</p> : r.snapshot.insights.map((i) => (
                <div key={i.key} className="space-y-1 rounded-lg border border-line p-3 text-sm break-inside-avoid-page">
                  <p className="font-medium">{i.title}</p>
                  <p><Basis kind="calculated" /> {i.summary}</p>
                  <p className="text-xs text-ink-faint">{i.evidence.length} supporting record(s). {i.caveat}</p>
                  {i.review.interpretation && <p><Basis kind="interpretation" /> {i.review.interpretation} <span className="text-ink-faint">({i.review.reviewed_by}, {fmtDate(i.review.reviewed_at)})</span></p>}
                  {i.review.changed_since_review && <p className="text-warn-fg">Records behind this insight changed after the review.</p>}
                </div>
              ))}
              {r.snapshot.unreviewed_insight_count > 0 && <p className="text-xs text-ink-faint">{r.snapshot.unreviewed_insight_count} calculated insight(s) have not been reviewed and are not shown.</p>}
            </Section>

            <Section title="Missing evidence" basis={["calculated"]}>
              {r.snapshot.missing.length === 0 ? <p className="text-sm text-ink-soft">No gaps were detected by the rules.</p> : (
                <ul className="space-y-2 text-sm">{r.snapshot.missing.map((m, i) => <li key={m.code + i}><span className="font-medium">{m.title}.</span> {m.summary}</li>)}</ul>
              )}
            </Section>

            <Section title="Specialist interpretation" basis={["interpretation"]}>
              <Written label="Your overall interpretation (internal)" editable={r.can_edit} value={edits.interpretation ?? ""} onChange={(v) => patch({ interpretation: v })} rows={6} max={4000} hint="Describe what the records show and what you make of them. Do not enter diagnoses or treatment recommendations." />
            </Section>

            <Section title="Limitations" basis={["calculated", "interpretation"]}>
              <ul className="list-disc pl-5 text-sm text-ink-soft">{r.snapshot.limitations.map((l) => <li key={l.code}>{l.text}</li>)}</ul>
              <Written label="Additional limitations (your words)" editable={r.can_edit} value={edits.limitations_note ?? ""} onChange={(v) => patch({ limitations_note: v })} rows={3} />
            </Section>

            <Section title="Recommended follow-up actions" basis={["interpretation"]}>
              <FollowUps edits={edits} editable={r.can_edit} onChange={(f) => patch({ follow_ups: f })} />
            </Section>

            <Section title="Family version" basis={["interpretation"]}>
              <Written label="Summary for the family" editable={r.can_edit} value={edits.family_summary ?? ""} onChange={(v) => patch({ family_summary: v })} rows={5} hint="Plain language. Parents see this, the goals approved for them, activity counts and follow-ups you tick as family-visible. They never see observations, insights or your interpretations." />
              <FamilyPreview r={r} dirty={dirty} />
            </Section>
          </article>

          {approving && edits && <ApproveModal r={r} saved={!dirty} onSave={save} onClose={() => setApproving(false)} onDone={(d) => { adopt(d); setApproving(false); setNote("Approved."); }} />}
        </div>
      )}
    </AsyncBoundary>
  );
}

function FollowUps({ edits, editable, onChange }: { edits: ReportEdits; editable: boolean; onChange: (f: ReportEdits["follow_ups"]) => void }) {
  const rows = edits.follow_ups;
  if (!editable)
    return rows.length === 0 ? <p className="text-sm text-ink-soft">No follow-up actions were recorded.</p> : (
      <ul className="list-disc pl-5 text-sm">{rows.map((f, i) => <li key={i}>{f.text}{f.due ? ` (by ${fmtDate(f.due)})` : ""}{f.family_visible ? " — shared with family" : ""}</li>)}</ul>
    );
  return (
    <div className="space-y-2">
      <p className="text-xs text-ink-faint">Actions about recording, review and communication. Not diagnoses or treatment. Tick “Family can see” only for steps meant for the family.</p>
      {rows.map((f, i) => (
        <div key={i} className="no-print flex flex-wrap items-end gap-2 rounded-lg border border-line p-2">
          <TextField label={`Action ${i + 1}`} value={f.text} maxLength={500} onChange={(e) => onChange(rows.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)))} />
          <TextField label="Due" type="date" value={f.due ?? ""} onChange={(e) => onChange(rows.map((x, j) => (j === i ? { ...x, due: e.target.value || null } : x)))} />
          <label className="flex items-center gap-2 pb-2 text-sm"><input type="checkbox" checked={f.family_visible} onChange={(e) => onChange(rows.map((x, j) => (j === i ? { ...x, family_visible: e.target.checked } : x)))} />Family can see</label>
          <Button variant="ghost" onClick={() => onChange(rows.filter((_, j) => j !== i))} aria-label={`Remove action ${i + 1}`}>Remove</Button>
        </div>
      ))}
      <ul className="hidden list-disc pl-5 text-sm print:block">{rows.map((f, i) => <li key={i}>{f.text}{f.due ? ` (by ${fmtDate(f.due)})` : ""}</li>)}</ul>
      <Button variant="secondary" className="no-print" onClick={() => onChange([...rows, { text: "", due: null, family_visible: false }])}>Add an action</Button>
    </div>
  );
}

function FamilyPreview({ r, dirty }: { r: ReportDetail; dirty: boolean }) {
  const f = r.family_preview;
  return (
    <div className="no-print rounded-lg border border-dashed border-line bg-canvas p-3 text-sm" aria-label="What the family will see">
      <p className="mb-1 font-medium">What the family sees{r.status === "draft" ? " (preview of the saved draft)" : ""}</p>
      {dirty && <p className="text-xs text-warn-fg">You have unsaved changes; save to update this preview.</p>}
      <p>{f.summary ?? <em className="text-ink-faint">No summary written yet.</em>}</p>
      <p className="mt-1 text-ink-soft">Activities: {f.activity.due ? `${f.activity.completed} of ${f.activity.due} recorded as completed` : "none were due"} · Goals shown: {f.goals.length} · Follow-ups shown: {f.follow_ups.length}</p>
    </div>
  );
}

function ApproveModal({ r, saved, onSave, onClose, onDone }: { r: ReportDetail; saved: boolean; onSave: () => Promise<ReportDetail | undefined>; onClose: () => void; onDone: (d: ReportDetail) => void }) {
  const [confirm, setConfirm] = useState(false);
  const [share, setShare] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const hasSummary = Boolean(r.edits.family_summary?.trim());
  async function go() {
    setBusy(true);
    setErr(null);
    try {
      if (!saved && !(await onSave())) throw new Error("Save the draft first.");
      onDone(await api<ReportDetail>(`/reports/${r.id}/approve`, { method: "POST", body: { confirm: true, share_with_family: share } }));
    } catch (e) {
      setErr(errorMessage(e));
      setBusy(false);
    }
  }
  return (
    <Modal title="Approve this report" onClose={onClose}>
      <div className="space-y-3 text-sm">
        <p>Approval freezes the report: it can no longer be edited, and other staff assigned to this case can read it. It is not visible to the family unless you share it.</p>
        <label className="flex items-start gap-2"><input type="checkbox" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />I have read the whole report and approve it as my own.</label>
        <label className="flex items-start gap-2"><input type="checkbox" checked={share} disabled={!hasSummary} onChange={(e) => setShare(e.target.checked)} />Also share the family version with the parents</label>
        {!hasSummary && <p className="text-xs text-ink-faint">Write a summary for the family to enable sharing. You can also share later.</p>}
        {!saved && <p className="text-xs text-ink-faint">Your unsaved changes will be saved first.</p>}
        {err && <Alert>{err}</Alert>}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button loading={busy} disabled={!confirm} onClick={go}>Approve</Button>
        </div>
      </div>
    </Modal>
  );
}
