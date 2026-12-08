"use client";

import { useState } from "react";
import { RoleGate } from "@/components/AppShell";
import { AsyncBoundary, Badge, EmptyState, PageHeader, SelectField, useAsync } from "@/components/ui";
import { api } from "@/lib/api";
import { ACTION_LABEL, fmtDateTime } from "@/lib/format";
import type { AuditEvent } from "@/lib/types";

const GROUPS = [
  { value: "", label: "All events" },
  { value: "auth", label: "Sign-ins" },
  { value: "access", label: "Access denied" },
  { value: "consent", label: "Consent" },
  { value: "plan", label: "Plans" },
  { value: "goal", label: "Goals" },
  { value: "activity", label: "Activities" },
  { value: "report", label: "Reports" },
];

export default function AuditPage() {
  return (
    <RoleGate roles={["admin"]}>
      <AuditInner />
    </RoleGate>
  );
}

function AuditInner() {
  const [action, setAction] = useState("");
  const { data, error, loading, reload } = useAsync(() => api<AuditEvent[]>("/audit", { query: { action, limit: 200 } }), [action]);
  return (
    <>
      <PageHeader title="Audit log" subtitle="Sensitive operations are recorded with who, what and when. Entries store identifiers only, never case notes." />
      <div className="mb-4 w-52">
        <SelectField label="Event type" value={action} onChange={(e) => setAction(e.target.value)} options={GROUPS} />
      </div>
      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        {data?.length === 0 ? (
          <EmptyState title="No audit events" />
        ) : (
          <div className="overflow-x-auto rounded-xl border border-line bg-surface">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-ink-faint">
                <tr>
                  <th scope="col" className="px-4 py-3">When</th>
                  <th scope="col" className="px-4 py-3">Event</th>
                  <th scope="col" className="px-4 py-3">Actor</th>
                  <th scope="col" className="px-4 py-3">Case</th>
                  <th scope="col" className="px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data?.map((e) => (
                  <tr key={e.id}>
                    <td className="whitespace-nowrap px-4 py-2.5 text-ink-soft">{fmtDateTime(e.created_at)}</td>
                    <td className="px-4 py-2.5">
                      <Badge tone={e.action.startsWith("access") || e.action.endsWith("failed") ? "bad" : e.action.startsWith("consent") ? "warn" : "neutral"}>
                        {ACTION_LABEL[e.action] ?? e.action}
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
