"use client";

import { useState } from "react";
import { RoleGate } from "@/components/AppShell";
import { Alert, AsyncBoundary, Badge, Button, EmptyState, PageHeader, Tabs, useAsync } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { HelpRequestItem } from "@/lib/types";

export default function HelpInboxPage() {
  return (
    <RoleGate roles={["admin", "specialist", "parent"]}>
      <Inbox />
    </RoleGate>
  );
}

function Inbox() {
  const { t } = useI18n();
  const [tab, setTab] = useState<"active" | "resolved">("active");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState<number | null>(null);
  const { data, error, loading, reload } = useAsync(() => api<HelpRequestItem[]>(`/help-requests?status=${tab}`), [tab]);

  async function act(h: HelpRequestItem, action: "acknowledge" | "resolve") {
    setBusy(h.id);
    setErr(null);
    try {
      await api(`/help-requests/${h.id}/${action}`, { method: "POST" });
      await reload();
    } catch (e) {
      setErr(errorMessage(e) || t("help.error"));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader title={t("help.title")} subtitle={t("help.intro")} />
      <Tabs
        tabs={[
          { id: "active", label: t("help.tab.active") },
          { id: "resolved", label: t("help.tab.resolved") },
        ]}
        active={tab}
        onChange={(id) => setTab(id as "active" | "resolved")}
      />
      {err && <Alert>{err}</Alert>}
      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        {data && data.length === 0 && <EmptyState title={t("help.empty")} />}
        <ul className="space-y-3">
          {data?.map((h) => (
            <li key={h.id} className="rounded-xl border border-line bg-surface p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-medium">
                    {h.activity_title ? t("help.messageTask", { name: h.child_name, task: h.activity_title }) : t("help.message", { name: h.child_name })}
                  </p>
                  <p className="mt-1 text-sm text-ink-soft">
                    {h.child_code} · {t(h.target === "parent" ? "help.to.parent" : "help.to.specialist")} · {t("help.sentAt", { when: fmtDateTime(h.created_at) })}
                  </p>
                </div>
                <Badge tone={h.status === "open" ? "warn" : h.status === "acknowledged" ? "info" : "ok"}>{t(`help.status.${h.status}` as "help.status.open")}</Badge>
              </div>
              {h.status !== "resolved" && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {h.status === "open" && (
                    <Button variant="secondary" loading={busy === h.id} onClick={() => act(h, "acknowledge")}>
                      {t("help.ack")}
                    </Button>
                  )}
                  <Button loading={busy === h.id} onClick={() => act(h, "resolve")}>
                    {t("help.resolve")}
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ul>
        {tab === "active" && data && data.length > 0 && <p className="text-xs text-ink-faint">{t("help.noteAck")}</p>}
      </AsyncBoundary>
    </div>
  );
}
