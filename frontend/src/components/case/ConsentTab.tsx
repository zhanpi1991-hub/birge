"use client";

import { useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { CONSENT_LABEL, fmtDateTime } from "@/lib/format";
import type { Child, Consent } from "@/lib/types";
import { AsyncBoundary, Alert, Badge, Button, Card, useAsync } from "../ui";

const TYPES = ["data_processing", "parent_portal_access"] as const;

export function ConsentTab({ child, role, onChange }: { child: Child; role: string; onChange: () => void }) {
  const { data, error, loading, reload } = useAsync(() => api<Consent[]>(`/children/${child.id}/consents`), [child.id, child.consents]);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  async function record(type: string, status: "granted" | "withdrawn") {
    setBusy(type + status);
    setErr(null);
    try {
      await api(`/children/${child.id}/consents`, { method: "POST", body: { consent_type: type, status } });
      onChange();
      await reload();
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-4">
      <p className="max-w-2xl text-sm text-ink-soft">
        Consent decisions are recorded as an append-only history. Without granted data-processing consent, specialists cannot add plan content. Without granted portal consent, parents cannot view the plan.
      </p>
      {err && <Alert>{err}</Alert>}
      {TYPES.map((t) => {
        const st = child.consents[t] ?? "pending";
        const canAct = role === "admin" || role === "parent";
        return (
          <Card key={t} title={CONSENT_LABEL[t]} action={<Badge tone={st === "granted" ? "ok" : st === "withdrawn" ? "bad" : "warn"}>{st === "granted" ? "Granted" : st === "withdrawn" ? "Withdrawn" : "Pending"}</Badge>}>
            {canAct && (
              <div className="flex gap-2">
                <Button onClick={() => record(t, "granted")} disabled={st === "granted"} loading={busy === t + "granted"} aria-label={`Grant consent: ${CONSENT_LABEL[t]}`}>Record consent granted</Button>
                <Button variant="danger" onClick={() => record(t, "withdrawn")} disabled={st !== "granted"} loading={busy === t + "withdrawn"} aria-label={`Withdraw consent: ${CONSENT_LABEL[t]}`}>Withdraw consent</Button>
              </div>
            )}
            <ul className="mt-3 space-y-1 text-sm text-ink-soft">
              {data?.filter((c) => c.consent_type === t).map((c) => (
                <li key={c.id}>
                  <span className="font-medium capitalize">{c.status}</span> · {fmtDateTime(c.granted_at ?? c.withdrawn_at ?? c.created_at)}
                  {c.note ? ` · ${c.note}` : ""}
                </li>
              ))}
            </ul>
          </Card>
        );
      })}
      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        <></>
      </AsyncBoundary>
    </div>
  );
}
