"use client";

import { useMemo, useState } from "react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Activity, Child, Plan, UserBrief } from "@/lib/types";
import { ActivityForm, ActivityList } from "../ActivityList";
import { AsyncBoundary, Button, EmptyState, SelectField, useAsync } from "../ui";

export function ActivitiesTab({ child, plans, role }: { child: Child; plans: Plan[]; role: string }) {
  const { t } = useI18n();
  const [status, setStatus] = useState("");
  const [assignee, setAssignee] = useState("");
  const [creating, setCreating] = useState(false);
  const plan = plans.find((p) => p.status === "active") ?? plans[0];
  const { data, error, loading, reload } = useAsync(
    () => api<Activity[]>("/activities", { query: { child_id: child.id, status, assignee_id: assignee } }),
    [child.id, status, assignee],
  );
  const people: UserBrief[] = useMemo(() => {
    const m = new Map<number, UserBrief>();
    [...child.specialists, ...child.parents].forEach((u) => m.set(u.id, u));
    return [...m.values()];
  }, [child]);
  const canCreate = role === "specialist" && !!plan && child.consents.data_processing === "granted";

  if (!plan) return <EmptyState title={t("act.noneYet")} hint={t("act.noneYetHint")} />;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-wrap gap-3">
          <div className="w-44">
            <SelectField label={t("cases.status")} value={status} onChange={(e) => setStatus(e.target.value)}
              options={[{ value: "", label: t("acts.allStatuses") }, ...(["pending", "in_progress", "completed", "cancelled"] as const).map((value) => ({ value, label: t(`status.activity.${value}`) }))]} />
          </div>
          {role !== "parent" && (
            <div className="w-52">
              <SelectField label={t("acts.responsible")} value={assignee} onChange={(e) => setAssignee(e.target.value)}
                options={[{ value: "", label: t("acts.anyone") }, ...people.map((p) => ({ value: String(p.id), label: p.full_name }))]} />
            </div>
          )}
        </div>
        {canCreate && <Button onClick={() => setCreating(true)}>{t("act.new")}</Button>}
      </div>
      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        <ActivityList activities={data ?? []} onChange={reload} editContext={role === "specialist" ? { people, goals: plan.goals } : undefined} />
      </AsyncBoundary>
      {creating && <ActivityForm planId={plan.id} people={people} goals={plan.goals} onClose={() => setCreating(false)} onDone={reload} />}
    </div>
  );
}
