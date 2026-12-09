"use client";

import { Alert, AsyncBoundary, Badge, Button, Card, EmptyState, useAsync } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { useState } from "react";
import type { StaffFamilyMessage } from "@/lib/types";

const KIND = { observation: "Observation from home", feedback: "Feedback", question: "Question" } as const;

/** Messages parents sent to the assigned specialists. Kept apart from the clinical record, analytics and reports. */
export function FamilyMessagesCard({ childId, canMark }: { childId: number; canMark: boolean }) {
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
    <Card title="Messages from the family" action={unseen ? <Badge tone="warn">{unseen} new</Badge> : undefined} description="Written by parents. They are not part of the observations, analytics or reports, and they never change the plan on their own.">
      <AsyncBoundary loading={q.loading && !q.data} error={q.error} onRetry={q.reload}>
        {err && <Alert>{err}</Alert>}
        {q.data && q.data.length === 0 && <EmptyState title="No messages" hint="Parents can send an observation, feedback or a question from their Family hub." />}
        <ul className="divide-y divide-line text-sm">
          {q.data?.map((m) => (
            <li key={m.id} className="space-y-1 py-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-ink-faint">{fmtDateTime(m.created_at)} · {m.from} · {KIND[m.kind]}</span>
                {m.read_at ? <Badge tone="ok">Seen</Badge> : canMark ? <Button variant="secondary" onClick={() => seen(m.id)}>Mark as seen</Button> : <Badge tone="warn">New</Badge>}
              </div>
              <p className="whitespace-pre-line">{m.content}</p>
              {m.activity_title && <p className="text-ink-soft">About: {m.activity_title}</p>}
            </li>
          ))}
        </ul>
      </AsyncBoundary>
    </Card>
  );
}
