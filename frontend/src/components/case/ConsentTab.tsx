"use client";

import { useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { CONSENT_NAME, fmtDateTime, label } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Child, Consent } from "@/lib/types";
import { AsyncBoundary, Alert, Badge, Button, Card, useAsync } from "../ui";

const TYPES = ["data_processing", "parent_portal_access"] as const;

export function ConsentTab({ child, role, onChange }: { child: Child; role: string; onChange: () => void }) {
  const { t } = useI18n();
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
        {t("consentTab.intro")}
      </p>
      {err && <Alert>{err}</Alert>}
      {TYPES.map((ty) => {
        const st = child.consents[ty] ?? "pending";
        const canAct = role === "admin" || role === "parent";
        return (
          <Card key={ty} title={label(t, CONSENT_NAME, ty)} action={<Badge tone={st === "granted" ? "ok" : st === "withdrawn" ? "bad" : "warn"}>{st === "granted" ? t("consent.state.Granted") : st === "withdrawn" ? t("consent.state.Withdrawn") : t("consent.state.Pending")}</Badge>}>
            {canAct && (
              <div className="flex gap-2">
                <Button onClick={() => record(ty, "granted")} disabled={st === "granted"} loading={busy === ty + "granted"} aria-label={t("consentTab.grantNamed", { name: label(t, CONSENT_NAME, ty) })}>{t("consentTab.record")}</Button>
                <Button variant="danger" onClick={() => record(ty, "withdrawn")} disabled={st !== "granted"} loading={busy === ty + "withdrawn"} aria-label={t("consentTab.withdrawNamed", { name: label(t, CONSENT_NAME, ty) })}>{t("consentTab.withdraw")}</Button>
              </div>
            )}
            <ul className="mt-3 space-y-1 text-sm text-ink-soft">
              {data?.filter((c) => c.consent_type === ty).map((c) => (
                <li key={c.id}>
                  <span className="font-medium">{label(t, (x) => `consent.state.${x}`, c.status)}</span> · {fmtDateTime(c.granted_at ?? c.withdrawn_at ?? c.created_at)}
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
