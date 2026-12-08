"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import type { Child, Observation, Plan } from "@/lib/types";
import { AsyncBoundary, Button, Card, EmptyState, ModalForm, SelectField, TextArea, TextField, useAsync } from "../ui";

export function ObservationsTab({ child, plans, role }: { child: Child; plans: Plan[]; role: string }) {
  const { data, error, loading, reload } = useAsync(() => api<Observation[]>("/observations", { query: { child_id: child.id } }), [child.id]);
  const [adding, setAdding] = useState(false);
  const plan = plans.find((p) => p.status === "active") ?? plans[0];
  const canAdd = role === "specialist" && !!plan && child.consents.data_processing === "granted";
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="max-w-2xl text-sm text-ink-soft">
          Session observations are educational support notes written by specialists. They are not medical diagnoses and are not shown to parents.
        </p>
        {canAdd && <Button onClick={() => setAdding(true)}>Record observation</Button>}
      </div>
      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        {data?.length === 0 ? (
          <EmptyState title="No session observations yet" hint="Record what happened in a session, linked to a goal." />
        ) : (
          <ul className="space-y-3">
            {data?.map((o) => (
              <li key={o.id}>
                <Card>
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <h3 className="font-medium">Session on {fmtDate(o.session_date)}</h3>
                    <span className="text-xs text-ink-faint">{o.specialist.full_name}{o.goal_title ? ` · Goal: ${o.goal_title}` : ""}</span>
                  </div>
                  {o.activities_performed && <p className="mt-2 text-sm"><span className="text-ink-faint">Activities: </span>{o.activities_performed}</p>}
                  <p className="mt-2 whitespace-pre-line text-sm text-ink-soft">{o.observations}</p>
                  {o.follow_up && <p className="mt-2 text-sm"><span className="font-medium">Follow-up: </span>{o.follow_up}</p>}
                </Card>
              </li>
            ))}
          </ul>
        )}
      </AsyncBoundary>
      {adding && plan && <ObservationForm plan={plan} onClose={() => setAdding(false)} onDone={reload} />}
    </div>
  );
}

function ObservationForm({ plan, onClose, onDone }: { plan: Plan; onClose: () => void; onDone: () => void }) {
  const today = new Date().toISOString().slice(0, 10);
  const [f, setF] = useState({ session_date: today, goal_id: "", activities_performed: "", observations: "", follow_up: "" });
  return (
    <ModalForm title="Record session observation" submitLabel="Save observation" onClose={onClose} wide
      onSubmit={async () => {
        await api(`/plans/${plan.id}/observations`, {
          method: "POST",
          body: { session_date: f.session_date, goal_id: f.goal_id ? Number(f.goal_id) : null, activities_performed: f.activities_performed || null, observations: f.observations, follow_up: f.follow_up || null },
        });
        onDone();
      }}>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Session date" type="date" required max={today} value={f.session_date} onChange={(e) => setF({ ...f, session_date: e.target.value })} />
        <SelectField label="Related goal" value={f.goal_id} onChange={(e) => setF({ ...f, goal_id: e.target.value })}
          options={[{ value: "", label: "No specific goal" }, ...plan.goals.map((g) => ({ value: String(g.id), label: g.title }))]} />
      </div>
      <TextField label="Activities performed" value={f.activities_performed} onChange={(e) => setF({ ...f, activities_performed: e.target.value })} />
      <TextArea label="Observations" required rows={4} value={f.observations} onChange={(e) => setF({ ...f, observations: e.target.value })} hint="Describe what you observed in plain, factual language." />
      <TextArea label="Follow-up notes" value={f.follow_up} onChange={(e) => setF({ ...f, follow_up: e.target.value })} />
    </ModalForm>
  );
}
