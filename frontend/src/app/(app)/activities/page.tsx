"use client";

import { useMemo, useState } from "react";
import { ActivityList } from "@/components/ActivityList";
import { AsyncBoundary, PageHeader, SelectField, useAsync } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import type { Activity } from "@/lib/types";

export default function ActivitiesPage() {
  const { me } = useAuth();
  const { t } = useI18n();
  const [status, setStatus] = useState("");
  const [assignee, setAssignee] = useState("");
  const [overdue, setOverdue] = useState("");
  const all = useAsync(() => api<Activity[]>("/activities"), []);
  const { data, error, loading, reload } = useAsync(
    () => api<Activity[]>("/activities", { query: { status, assignee_id: assignee, overdue } }),
    [status, assignee, overdue],
  );
  const people = useMemo(() => {
    const m = new Map<number, string>();
    all.data?.forEach((a) => a.assignee && m.set(a.assignee.id, a.assignee.full_name));
    return [...m.entries()];
  }, [all.data]);
  const refresh = () => {
    void reload();
    void all.reload();
  };
  const parent = me?.role === "parent";
  return (
    <>
      <PageHeader
        title={parent ? t("acts.titleParent") : t("acts.titleStaff")}
        subtitle={parent ? t("acts.subtitleParent") : t("acts.subtitleStaff")}
      />
      <div className="mb-4 flex flex-wrap gap-3">
        <div className="w-44">
          <SelectField label={t("cases.status")} value={status} onChange={(e) => setStatus(e.target.value)}
            options={[{ value: "", label: t("acts.allStatuses") }, ...(["pending", "in_progress", "completed", "cancelled"] as const).map((value) => ({ value, label: t(`status.activity.${value}`) }))]} />
        </div>
        <div className="w-52">
          <SelectField label={t("acts.responsible")} value={assignee} onChange={(e) => setAssignee(e.target.value)}
            options={[{ value: "", label: t("acts.anyone") }, ...people.map(([id, name]) => ({ value: String(id), label: name }))]} />
        </div>
        <div className="w-44">
          <SelectField label={t("acts.timing")} value={overdue} onChange={(e) => setOverdue(e.target.value)}
            options={[{ value: "", label: t("acts.all") }, { value: "true", label: t("acts.overdueOnly") }]} />
        </div>
      </div>
      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        <ActivityList activities={data ?? []} onChange={refresh} showCase={!parent} />
      </AsyncBoundary>
    </>
  );
}
