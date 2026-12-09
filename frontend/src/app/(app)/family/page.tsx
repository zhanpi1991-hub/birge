"use client";

import Link from "next/link";
import { useState } from "react";
import { RoleGate } from "@/components/AppShell";
import { Alert, AsyncBoundary, Badge, Button, Card, EmptyState, PageHeader, SelectField, StatTile, Tabs, TextArea, useAsync } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import { fmtDate, fmtDateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Key } from "@/locales/en";
import type { ConsentKind, FamilyChild, FamilyHub, FamilyMessage } from "@/lib/types";

const CONSENTS: ConsentKind[] = ["data_processing", "parent_portal_access", "child_space_access", "ai_companion"];
const TABS = ["overview", "plan", "activities", "reports", "help", "permissions", "message"] as const;
type TabId = (typeof TABS)[number];

export default function FamilyPage() {
  return (
    <RoleGate roles={["parent"]}>
      <Inner />
    </RoleGate>
  );
}

function Inner() {
  const { t, lang } = useI18n();
  const kids = useAsync(() => api<FamilyChild[]>("/family/children"), []);
  const [picked, setPicked] = useState<number | null>(null);
  const child = kids.data?.find((c) => c.id === picked) ?? kids.data?.[0];
  return (
    <AsyncBoundary loading={kids.loading && !kids.data} error={kids.error} onRetry={kids.reload}>
      {kids.data && kids.data.length === 0 && <EmptyState title={t("hub.noChild")} />}
      {child && (
        <div className="space-y-5">
          <PageHeader title={t("hub.title")} subtitle={t("hub.subtitle", { name: child.display_name })} />
          {kids.data!.length > 1 && (
            <SelectField
              label={t("hub.title")}
              value={child.id}
              onChange={(e) => setPicked(Number(e.target.value))}
              options={kids.data!.map((c) => ({ value: String(c.id), label: c.display_name }))}
            />
          )}
          {lang !== "en" && <p className="text-xs text-ink-faint">{t("hub.draftNotice")}</p>}
          <HubBody key={child.id} child={child} reloadChildren={kids.reload} />
        </div>
      )}
    </AsyncBoundary>
  );
}

function HubBody({ child, reloadChildren }: { child: FamilyChild; reloadChildren: () => void }) {
  const { t } = useI18n();
  const [tab, setTab] = useState<TabId>("overview");
  const hub = useAsync(() => api<FamilyHub>(`/family/children/${child.id}/hub`), [child.id, child.consents.parent_portal_access]);
  const portalOff = hub.error && /consent/i.test(hub.error) ? true : child.consents.parent_portal_access !== "granted";
  const tabs = TABS.map((id) => ({ id, label: t(`hub.tab.${id}` as Key) }));
  const refresh = () => {
    reloadChildren();
    hub.reload();
  };
  return (
    <>
      <Tabs tabs={tabs} active={tab} onChange={(id) => setTab(id as TabId)} label={t("hub.tabs")} />
      {hub.data?.last_updated && !portalOff && <p className="text-sm text-ink-soft">{t("hub.updated", { when: fmtDateTime(hub.data.last_updated) })}</p>}
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`} className="space-y-5">
        {tab === "permissions" ? (
          <Permissions child={child} onChanged={refresh} />
        ) : portalOff ? (
          <Alert tone="warn">{t("hub.portalOff")}</Alert>
        ) : (
          <AsyncBoundary loading={hub.loading && !hub.data} error={hub.error} onRetry={hub.reload}>
            {hub.data && <Panels tab={tab} hub={hub.data} child={child} onSent={hub.reload} />}
          </AsyncBoundary>
        )}
      </div>
    </>
  );
}

function Panels({ tab, hub, child, onSent }: { tab: TabId; hub: FamilyHub; child: FamilyChild; onSent: () => void }) {
  const { t } = useI18n();
  const goalLabel = (s: string) => t(`hub.goal.${s}` as Key);
  const actLabel = (s: string) => t(`hub.activity.${s}` as Key);
  if (tab === "overview")
    return (
      <>
        <section aria-label={t("hub.last28")} className="grid gap-4 sm:grid-cols-3">
          <StatTile label={t("hub.due")} value={hub.activity_summary.due_28} hint={t("hub.last28")} />
          <StatTile label={t("hub.completed")} value={hub.activity_summary.completed_28} hint={t("hub.last28")} />
          <StatTile label={t("hub.overdue")} value={hub.activity_summary.overdue} tone={hub.activity_summary.overdue ? "warn" : undefined} />
        </section>
        <p className="text-xs text-ink-faint">{t("hub.statsNote")}</p>
        <Card title={hub.plan?.title ?? t("hub.tab.plan")}>
          {hub.plan ? (
            <div className="space-y-1 text-sm">
              {hub.plan.description && <p>{hub.plan.description}</p>}
              {hub.plan.review_date && <p className="text-ink-soft">{t("hub.planReview", { date: fmtDate(hub.plan.review_date) })}</p>}
            </div>
          ) : (
            <EmptyState title={t("hub.noPlan")} />
          )}
        </Card>
        <Card title={t("hub.team")}>
          {hub.specialists.length ? <ul className="text-sm">{hub.specialists.map((s) => <li key={s}>{s}</li>)}</ul> : <p className="text-sm text-ink-soft">{t("hub.teamNone")}</p>}
        </Card>
      </>
    );
  if (tab === "plan")
    return (
      <Card title={t("hub.goals")}>
        {!hub.plan && <EmptyState title={t("hub.noPlan")} />}
        {hub.plan && hub.goals.length === 0 && <EmptyState title={t("hub.noGoals")} />}
        <ul className="divide-y divide-line">
          {hub.goals.map((g) => (
            <li key={g.id} className="space-y-1 py-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-medium">{g.title}</p>
                <Badge tone={g.status === "milestone_reached" ? "ok" : "neutral"}>{goalLabel(g.status)}</Badge>
              </div>
              {g.description && <p className="text-sm text-ink-soft">{g.description}</p>}
              <p className="text-sm">{g.activities_total ? t("hub.goalProgress", { done: g.activities_completed, total: g.activities_total }) : t("hub.goalNoActivities")}</p>
              {g.activities_total > 0 && (
                <progress className="h-2 w-full max-w-xs" max={g.activities_total} value={g.activities_completed} aria-label={g.title} />
              )}
            </li>
          ))}
        </ul>
      </Card>
    );
  if (tab === "activities")
    return (
      <>
        <Card title={t("hub.activities")}>
          {hub.activities.length === 0 ? (
            <EmptyState title={t("hub.noActivities")} />
          ) : (
            <ul className="divide-y divide-line text-sm">
              {hub.activities.map((a) => (
                <li key={a.id} className="flex flex-wrap items-start justify-between gap-2 py-2.5">
                  <div>
                    <p className="font-medium">{a.title}</p>
                    <p className="text-ink-soft">{a.due_date ? t("hub.dueOn", { date: fmtDate(a.due_date) }) : t("hub.noDue")}{a.goal_title ? ` · ${a.goal_title}` : ""}</p>
                  </div>
                  <Badge tone={a.status === "completed" ? "ok" : "neutral"}>{actLabel(a.status)}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title={t("hub.history")}>
          {hub.completion_history.length === 0 ? (
            <EmptyState title={t("hub.noHistory")} />
          ) : (
            <ul className="divide-y divide-line text-sm">
              {hub.completion_history.map((a) => (
                <li key={a.id} className="flex justify-between gap-2 py-2"><span>{a.title}</span><span className="text-ink-soft">{t("hub.completedOn", { date: fmtDate(a.completed_at) })}</span></li>
              ))}
            </ul>
          )}
        </Card>
      </>
    );
  if (tab === "reports")
    return (
      <Card title={t("hub.reports")}>
        <p className="mb-3 text-sm text-ink-soft">{t("hub.reportsNote")}</p>
        {hub.reports.length === 0 ? (
          <EmptyState title={t("hub.noReports")} />
        ) : (
          <ul className="divide-y divide-line">
            {hub.reports.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <p className="font-medium">{r.title}</p>
                  <p className="text-sm text-ink-soft">{t("hub.reportPeriod", { from: fmtDate(r.period.from), to: fmtDate(r.period.to) })}</p>
                  <p className="text-xs text-ink-faint">{t("hub.reportApproved", { date: fmtDate(r.approved_at), name: r.approved_by ?? "" })}</p>
                </div>
                <Link href={`/family/reports/${r.id}?child=${hub.child.id}`} className="rounded-lg border border-line px-3.5 py-2 text-sm font-medium hover:bg-canvas">
                  {t("hub.openReport")}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>
    );
  if (tab === "help")
    return (
      <Card title={t("hub.help")}>
        <p className="mb-3 text-sm text-ink-soft">{t("hub.helpNote")}</p>
        {hub.help_requests.length === 0 ? (
          <EmptyState title={t("hub.noHelp")} />
        ) : (
          <ul className="divide-y divide-line text-sm">
            {hub.help_requests.map((h) => (
              <li key={h.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                <div>
                  <p>{t("help.sentAt", { when: fmtDateTime(h.created_at) })}</p>
                  {h.activity_title && <p className="text-ink-soft">{t("hub.helpAfterTask", { title: h.activity_title })}</p>}
                </div>
                <Badge tone={h.status === "resolved" ? "ok" : h.status === "open" ? "warn" : "info"}>{t(`help.status.${h.status}` as Key)}</Badge>
              </li>
            ))}
          </ul>
        )}
      </Card>
    );
  return <MessageForm hub={hub} child={child} onSent={onSent} />;
}

function Permissions({ child, onChanged }: { child: FamilyChild; onChanged: () => void }) {
  const { t } = useI18n();
  const [confirm, setConfirm] = useState<ConsentKind | null>(null);
  const [busy, setBusy] = useState<ConsentKind | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function set(type: ConsentKind, status: "granted" | "withdrawn") {
    setBusy(type);
    setErr(null);
    setSaved(false);
    try {
      await api(`/children/${child.id}/consents`, { method: "POST", body: { consent_type: type, status } });
      setConfirm(null);
      setSaved(true);
      onChanged();
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }
  return (
    <>
      <p className="text-sm text-ink-soft">{t("hub.permIntro")}</p>
      {err && <Alert>{err}</Alert>}
      {saved && <Alert tone="ok">{t("hub.perm.saved")}</Alert>}
      <ul className="space-y-4">
        {CONSENTS.map((c) => {
          const state = child.consents[c];
          return (
            <li key={c}>
              <Card title={t(`hub.perm.${c}` as Key)} action={<Badge tone={state === "granted" ? "ok" : state === "withdrawn" ? "warn" : "neutral"}>{t(`hub.perm.status.${state}` as Key)}</Badge>}>
                <p className="text-sm">{t(`hub.perm.${c}.on` as Key)}</p>
                <p className="mt-1 text-sm text-ink-soft">{t(`hub.perm.${c}.off` as Key)}</p>
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  {state !== "granted" && (
                    <Button loading={busy === c} onClick={() => set(c, "granted")} aria-label={`${t("hub.perm.allow")}: ${t(`hub.perm.${c}` as Key)}`}>{t("hub.perm.allow")}</Button>
                  )}
                  {state === "granted" && confirm !== c && (
                    <Button variant="secondary" onClick={() => setConfirm(c)} aria-label={`${t("hub.perm.withdraw")}: ${t(`hub.perm.${c}` as Key)}`}>{t("hub.perm.withdraw")}</Button>
                  )}
                  {confirm === c && (
                    <div role="alertdialog" aria-label={t("hub.perm.confirm")} className="flex flex-wrap items-center gap-2 rounded-lg border border-line bg-canvas p-2 text-sm">
                      <span>{t("hub.perm.confirm")}</span>
                      <Button variant="danger" loading={busy === c} onClick={() => set(c, "withdrawn")}>{t("hub.perm.withdraw")}</Button>
                      <Button variant="secondary" onClick={() => setConfirm(null)}>{t("common.cancel")}</Button>
                    </div>
                  )}
                </div>
              </Card>
            </li>
          );
        })}
      </ul>
      {child.consent_history.length > 0 && (
        <Card title={t("hub.perm.history")}>
          <ul className="space-y-1 text-sm">
            {child.consent_history.slice(0, 8).map((h, i) => (
              <li key={i}>{fmtDateTime(h.at)} · {t(`hub.perm.${h.type}` as Key)} · {t(`hub.perm.status.${h.status}` as Key)}</li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}

function MessageForm({ hub, child, onSent }: { hub: FamilyHub; child: FamilyChild; onSent: () => void }) {
  const { t } = useI18n();
  const [kind, setKind] = useState<FamilyMessage["kind"]>("observation");
  const [activity, setActivity] = useState("");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const paused = !hub.data_processing_granted;

  async function send() {
    setBusy(true);
    setErr(null);
    setSent(false);
    try {
      await api(`/family/children/${child.id}/messages`, {
        method: "POST",
        body: { kind, content: text.trim(), activity_id: activity ? Number(activity) : null },
      });
      setText("");
      setSent(true);
      onSent();
    } catch (e) {
      setErr(e instanceof ApiError && e.status === 409 ? t("hub.msg.needsConsent") : errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Card title={t("hub.msg")}>
        <p className="mb-3 text-sm text-ink-soft">{t("hub.msgIntro")}</p>
        {paused && <Alert tone="warn">{t("hub.msg.needsConsent")}</Alert>}
        <form onSubmit={(e) => { e.preventDefault(); if (text.trim() && !paused) void send(); }} className="mt-3 space-y-3">
          <SelectField
            label={t("hub.msg.kind")}
            value={kind}
            onChange={(e) => setKind(e.target.value as FamilyMessage["kind"])}
            options={(["observation", "feedback", "question"] as const).map((k) => ({ value: k, label: t(`hub.msg.${k}` as Key) }))}
          />
          <SelectField
            label={t("hub.msg.activity")}
            value={activity}
            onChange={(e) => setActivity(e.target.value)}
            options={[{ value: "", label: t("hub.msg.none") }, ...hub.activities.map((a) => ({ value: String(a.id), label: a.title }))]}
          />
          <TextArea label={t("hub.msg.text")} rows={5} maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} />
          {err && <Alert>{err}</Alert>}
          {sent && <Alert tone="ok">{t("hub.msg.sent")}</Alert>}
          <Button type="submit" loading={busy} disabled={paused || !text.trim()}>{t("hub.msg.send")}</Button>
        </form>
      </Card>
      <Card title={t("hub.msg.history")}>
        {hub.messages.length === 0 ? (
          <EmptyState title={t("hub.msg.noHistory")} />
        ) : (
          <ul className="divide-y divide-line text-sm">
            {hub.messages.map((m) => (
              <li key={m.id} className="space-y-1 py-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-ink-faint">{fmtDateTime(m.created_at)} · {t(`hub.msg.${m.kind}` as Key)}</span>
                  <Badge tone={m.seen_by_team ? "ok" : "neutral"}>{m.seen_by_team ? t("hub.msg.seen") : t("hub.msg.unseen")}</Badge>
                </div>
                <p>{m.content}</p>
                {m.activity_title && <p className="text-ink-soft">{m.activity_title}</p>}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
