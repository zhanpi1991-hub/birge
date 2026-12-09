"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { RoleGate } from "@/components/AppShell";
import { Alert, AsyncBoundary, Badge, Button, Card, EmptyState, PageHeader, TextField, useAsync } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtDate, fmtDateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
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
  const { t } = useI18n();
  const { id } = useParams<{ id: string }>();
  const { me } = useAuth();
  const list = useAsync(() => api<ReportMeta[]>(`/children/${id}/reports`), [id]);
  return (
    <div className="space-y-6">
      <Link href={`/cases/${id}`} className="text-sm text-brand-700 hover:underline">{t("int.back")}</Link>
      <PageHeader title={t("rl.title")} subtitle={t("rl.subtitle")} />
      {me?.role === "specialist" && <Creator childId={id} />}
      <Card title={t("rl.cardTitle")}>
        <AsyncBoundary loading={list.loading && !list.data} error={list.error} onRetry={list.reload}>
          {list.data && list.data.length === 0 && <EmptyState title={t("rl.none")} hint={me?.role === "admin" ? t("rl.noneAdmin") : t("rl.noneSpec")} />}
          <ul className="divide-y divide-line">
            {list.data?.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <p className="font-medium">{r.title}</p>
                  <p className="text-sm text-ink-soft">
                    {t("rl.meta", { from: fmtDate(r.period.from), to: fmtDate(r.period.to), who: r.created_by, when: fmtDateTime(r.updated_at) })}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={r.status === "approved" ? "ok" : "warn"}>{r.status === "approved" ? t("rl.approved") : t("rl.draftPrivate")}</Badge>
                  {r.status === "approved" && <Badge tone={r.shared_with_family ? "info" : "neutral"}>{r.shared_with_family ? t("rl.shared") : t("rl.notShared")}</Badge>}
                  <Link href={`/cases/${id}/reports/${r.id}`} className="rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-canvas">{t("rl.open")}</Link>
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
  const { t } = useI18n();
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
    <Card title={t("rl.new")}>
      <div className="space-y-4">
        <div className="flex flex-wrap items-end gap-3">
          <TextField label={t("int.from")} type="date" value={from} max={to} onChange={(e) => { setFrom(e.target.value); setLoaded(null); }} />
          <TextField label={t("int.to")} type="date" value={to} min={from} onChange={(e) => { setTo(e.target.value); setLoaded(null); }} />
          <Button variant="secondary" loading={busy && !loaded} disabled={invalid} onClick={load}>{t("rl.choose")}</Button>
        </div>
        {invalid && <p role="alert" className="text-sm text-bad-fg">{t("int.invalidRange")}</p>}
        {err && <Alert>{err}</Alert>}
        {loaded && (
          <div className="space-y-4">
            <fieldset className="space-y-1">
              <legend className="text-sm font-semibold">{t("rl.goals")}</legend>
              {loaded.goals.length === 0 && <p className="text-sm text-ink-soft">{t("rl.noGoals")}</p>}
              {loaded.goals.map((g) => (
                <label key={g.id} className="flex items-start gap-2 text-sm"><input type="checkbox" checked={goals.includes(g.id)} onChange={() => toggle(goals, setGoals, g.id)} />{g.title}</label>
              ))}
            </fieldset>
            <fieldset className="space-y-1">
              <legend className="text-sm font-semibold">{t("rl.evidence", { n: obs.length + miles.length })}</legend>
              {loaded.timeline.length === 0 && <p className="text-sm text-ink-soft">{t("rl.nothingRecorded")}</p>}
              {loaded.timeline.map((x) => (
                <label key={x.ref} className="flex items-start gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={x.kind === "observation" ? obs.includes(x.id) : miles.includes(x.id)}
                    onChange={() => (x.kind === "observation" ? toggle(obs, setObs, x.id) : toggle(miles, setMiles, x.id))}
                  />
                  <span><span className="text-ink-faint">{fmtDate(x.date)} · {x.kind === "observation" ? t("int.observationBadge") : t("int.milestoneEntryBadge")}</span> — {x.text}</span>
                </label>
              ))}
            </fieldset>
            <fieldset className="space-y-1">
              <legend className="text-sm font-semibold">{t("rl.insightsLegend")}</legend>
              <p className="text-xs text-ink-faint">{t("rl.insightsHint")}</p>
              {loaded.insights.filter((i) => i.review).length === 0 && <p className="text-sm text-ink-soft">{t("rl.noReviewed")}</p>}
              {loaded.insights.filter((i) => i.review).map((i) => (
                <label key={i.key} className="flex items-start gap-2 text-sm"><input type="checkbox" checked={insights.includes(i.key)} onChange={() => toggle(insights, setInsights, i.key)} />{i.title}</label>
              ))}
            </fieldset>
            <TextField label={t("rl.titleOpt")} value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
            <Button loading={busy} onClick={create}>{t("rl.createDraft")}</Button>
          </div>
        )}
      </div>
    </Card>
  );
}
