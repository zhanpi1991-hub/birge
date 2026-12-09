"use client";

import { Alert, AsyncBoundary, Badge, Button, Card, EmptyState, useAsync } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useState } from "react";
import type { StaffFamilyMessage } from "@/lib/types";

/** Messages parents sent to the assigned specialists. Kept apart from the clinical record, analytics and reports. */
export function FamilyMessagesCard({ childId, canMark }: { childId: number; canMark: boolean }) {
  const { t } = useI18n();
  const q = useAsync(() => api<StaffFamilyMessage[]>(`/children/${childId}/family-messages`), [childId]);
  const [err, setErr] = useState<string | null>(null);
  async function seen(id: number) {
    setErr(null);
    try {
      await api(`/children/${childId}/family-messages/${id}/read`, { method: "POST" });
      q.reload();
    } catch (e) {
      setErr(errorMessage(e));
    }
  }
  const unseen = q.data?.filter((m) => !m.read_at).length ?? 0;
  return (
    <Card title={t("fm.title")} action={unseen ? <Badge tone="warn">{t("fm.new", { n: unseen })}</Badge> : undefined} description={t("fm.desc")}>
      <AsyncBoundary loading={q.loading && !q.data} error={q.error} onRetry={q.reload}>
        {err && <Alert>{err}</Alert>}
        {q.data && q.data.length === 0 && <EmptyState title={t("fm.none")} hint={t("fm.noneHint")} />}
        <ul className="divide-y divide-line text-sm">
          {q.data?.map((m) => (
            <li key={m.id} className="space-y-1 py-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-ink-faint">{fmtDateTime(m.created_at)} · {m.from} · {t(`fm.kind.${m.kind}`)}</span>
                {m.read_at ? <Badge tone="ok">{t("fm.seen")}</Badge> : canMark ? <Button variant="secondary" onClick={() => seen(m.id)}>{t("fm.markSeen")}</Button> : <Badge tone="warn">{t("fm.newBadge")}</Badge>}
              </div>
              <p className="whitespace-pre-line">{m.content}</p>
              {m.activity_title && <p className="text-ink-soft">{t("fm.about", { title: m.activity_title })}</p>}
            </li>
          ))}
        </ul>
      </AsyncBoundary>
    </Card>
  );
}
