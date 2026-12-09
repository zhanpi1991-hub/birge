"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { RoleGate } from "@/components/AppShell";
import { Alert, AsyncBoundary, Badge, Button, Card, EmptyState, PageHeader, TextField, useAsync } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtDate, fmtDateTime } from "@/lib/format";
import type { Intelligence, ReportDetail, ReportMeta } from "@/lib/types";

const iso = (d: Date) => d.toISOString().slice(0, 10);
const daysAgo = (n: number) => iso(new Date(Date.now() - n * 86400000));

export default function ReportsPage() {
  return (
    <RoleGate roles={["admin", "specialist"]}>
      <Inner />
    </RoleGate>
  );
}

function Inner() {
  const { id } = useParams<{ id: string }>();
  const { me } = useAuth();
  const list = useAsync(() => api<ReportMeta[]>(`/children/${id}/reports`), [id]);
  return (
    <div className="space-y-6">
      <Link href={`/cases/${id}`} className="text-sm text-brand-700 hover:underline">← Back to case</Link>
      <PageHeader title="Reports" subtitle="Drafts are private to their author. Only approved reports can be read by other staff, and only reports you choose to share reach the family." />
      {me?.role === "specialist" && <Creator childId={id} />}
      <Card title="Reports for this case">
        <AsyncBoundary loading={list.loading && !list.data} error={list.error} onRetry={list.reload}>
          {list.data && list.data.length === 0 && <EmptyState title="No reports yet" hint={me?.role === "admin" ? "Approved reports appear here." : "Create a draft above."} />}
          <ul className="divide-y divide-line">
            {list.data?.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <p className="font-medium">{r.title}</p>
                  <p className="text-sm text-ink-soft">
                    {fmtDate(r.period.from)} – {fmtDate(r.period.to)} · by {r.created_by} · updated {fmtDateTime(r.updated_at)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={r.status === "approved" ? "ok" : "warn"}>{r.status === "approved" ? "Approved" : "Draft (private)"}</Badge>
                  {r.status === "approved" && <Badge tone={r.shared_with_family ? "info" : "neutral"}>{r.shared_with_family ? "Shared with family" : "Not shared"}</Badge>}
                  <Link href={`/cases/${id}/reports/${r.id}`} className="rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-canvas">Open</Link>
                </div>
              </li>
            ))}
          </ul>
        </AsyncBoundary>
      </Card>
    </div>
  );
}

function Creator({ childId }: { childId: string }) {
  const router = useRouter();
  const [from, setFrom] = useState(daysAgo(27));
  const [to, setTo] = useState(iso(new Date()));
  const [title, setTitle] = useState("");
  const [loaded, setLoaded] = useState<Intelligence | null>(null);
  const [goals, setGoals] = useState<number[]>([]);
  const [obs, setObs] = useState<number[]>([]);
  const [miles, setMiles] = useState<number[]>([]);
  const [insights, setInsights] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const invalid = from > to;

  async function load() {
    setBusy(true);
    setErr(null);
    try {
      const d = await api<Intelligence>(`/children/${childId}/intelligence?from=${from}&to=${to}`);
      setLoaded(d);
      setGoals(d.goals.map((g) => g.id));
      setObs(d.timeline.filter((x) => x.kind === "observation").map((x) => x.id));
      setMiles(d.timeline.filter((x) => x.kind === "milestone").map((x) => x.id));
      setInsights(d.insights.filter((i) => i.review).map((i) => i.key));
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  async function create() {
    if (!loaded) return;
    const allObs = loaded.timeline.filter((x) => x.kind === "observation").length;
    const allMiles = loaded.timeline.filter((x) => x.kind === "milestone").length;
    setBusy(true);
    setErr(null);
    try {
      const r = await api<ReportDetail>(`/children/${childId}/reports`, {
        method: "POST",
        body: {
          title: title.trim() || null,
          period_from: from,
          period_to: to,
          goal_ids: goals,
          observation_ids: obs.length === allObs ? null : obs, // untouched selections follow new records on refresh
          milestone_ids: miles.length === allMiles ? null : miles,
          insight_keys: insights,
        },
      });
      router.push(`/cases/${childId}/reports/${r.id}`);
    } catch (e) {
      setErr(errorMessage(e));
      setBusy(false);
    }
  }
  const toggle = <T,>(arr: T[], set: (v: T[]) => void, v: T) => set(arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v]);

  return (
    <Card title="New report draft">
      <div className="space-y-4">
        <div className="flex flex-wrap items-end gap-3">
          <TextField label="From" type="date" value={from} max={to} onChange={(e) => { setFrom(e.target.value); setLoaded(null); }} />
          <TextField label="To" type="date" value={to} min={from} onChange={(e) => { setTo(e.target.value); setLoaded(null); }} />
          <Button variant="secondary" loading={busy && !loaded} disabled={invalid} onClick={load}>Choose what to include</Button>
        </div>
        {invalid && <p role="alert" className="text-sm text-bad-fg">The start date must not be after the end date.</p>}
        {err && <Alert>{err}</Alert>}
        {loaded && (
          <div className="space-y-4">
            <fieldset className="space-y-1">
              <legend className="text-sm font-semibold">Goals</legend>
              {loaded.goals.length === 0 && <p className="text-sm text-ink-soft">This case has no goals.</p>}
              {loaded.goals.map((g) => (
                <label key={g.id} className="flex items-start gap-2 text-sm"><input type="checkbox" checked={goals.includes(g.id)} onChange={() => toggle(goals, setGoals, g.id)} />{g.title}</label>
              ))}
            </fieldset>
            <fieldset className="space-y-1">
              <legend className="text-sm font-semibold">Evidence: observations and milestone entries ({obs.length + miles.length} selected)</legend>
              {loaded.timeline.length === 0 && <p className="text-sm text-ink-soft">Nothing was recorded in this period. The report will say so.</p>}
              {loaded.timeline.map((x) => (
                <label key={x.ref} className="flex items-start gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={x.kind === "observation" ? obs.includes(x.id) : miles.includes(x.id)}
                    onChange={() => (x.kind === "observation" ? toggle(obs, setObs, x.id) : toggle(miles, setMiles, x.id))}
                  />
                  <span><span className="text-ink-faint">{fmtDate(x.date)} · {x.kind === "observation" ? "Observation" : "Milestone entry"}</span> — {x.text}</span>
                </label>
              ))}
            </fieldset>
            <fieldset className="space-y-1">
              <legend className="text-sm font-semibold">Reviewed insights</legend>
              <p className="text-xs text-ink-faint">Only insights you have reviewed can be included. Unreviewed ones are counted in the report but not shown.</p>
              {loaded.insights.filter((i) => i.review).length === 0 && <p className="text-sm text-ink-soft">No insight has been reviewed yet.</p>}
              {loaded.insights.filter((i) => i.review).map((i) => (
                <label key={i.key} className="flex items-start gap-2 text-sm"><input type="checkbox" checked={insights.includes(i.key)} onChange={() => toggle(insights, setInsights, i.key)} />{i.title}</label>
              ))}
            </fieldset>
            <TextField label="Title (optional)" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
            <Button loading={busy} onClick={create}>Create private draft</Button>
          </div>
        )}
      </div>
    </Card>
  );
}
