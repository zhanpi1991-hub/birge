"use client";

import { useState } from "react";
import { RoleGate } from "@/components/AppShell";
import { AsyncBoundary, Badge, EmptyState, PageHeader, SelectField, useAsync } from "@/components/ui";
import { api } from "@/lib/api";
import { AUDIT_ACTION, fmtDateTime, label } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Key } from "@/locales/en";
import type { AuditEvent } from "@/lib/types";

const GROUPS = ["", "auth", "access", "consent", "plan", "goal", "activity", "report"];

export default function AuditPage() {
  return (
    <RoleGate roles={["admin"]}>
      <AuditInner />
    </RoleGate>
  );
}

function AuditInner() {
  const { t } = useI18n();
  const [action, setAction] = useState("");
  const { data, error, loading, reload } = useAsync(() => api<AuditEvent[]>("/audit", { query: { action, limit: 200 } }), [action]);
  return (
    <>
      <PageHeader title={t("audit.title")} subtitle={t("audit.subtitle")} />
      <div className="mb-4 w-52">
        <SelectField label={t("audit.eventType")} value={action} onChange={(e) => setAction(e.target.value)} options={GROUPS.map((g) => ({ value: g, label: t(`audit.g.${g || "all"}` as Key) }))} />
      </div>
      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        {data?.length === 0 ? (
          <EmptyState title={t("audit.empty")} />
        ) : (
          <div className="relative overflow-x-auto rounded-xl border border-line bg-surface">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-ink-faint">
                <tr>
                  <th scope="col" className="px-4 py-3">{t("audit.when")}</th>
                  <th scope="col" className="px-4 py-3">{t("audit.event")}</th>
                  <th scope="col" className="px-4 py-3">{t("audit.actor")}</th>
                  <th scope="col" className="px-4 py-3">{t("audit.case")}</th>
                  <th scope="col" className="px-4 py-3">{t("audit.details")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data?.map((e) => (
                  <tr key={e.id}>
                    <td className="whitespace-nowrap px-4 py-2.5 text-ink-soft">{fmtDateTime(e.created_at)}</td>
                    <td className="px-4 py-2.5">
                      <Badge tone={e.action.startsWith("access") || e.action.endsWith("failed") ? "bad" : e.action.startsWith("consent") ? "warn" : "neutral"}>
                        {label(t, AUDIT_ACTION, e.action)}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5">{e.actor?.full_name ?? "—"}</td>
                    <td className="px-4 py-2.5">{e.child_code ?? "—"}</td>
                    <td className="px-4 py-2.5 text-xs text-ink-faint">{e.detail ? Object.entries(e.detail).map(([k, v]) => `${k}: ${JSON.stringify(v)}`).join(", ") : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </AsyncBoundary>
    </>
  );
}
