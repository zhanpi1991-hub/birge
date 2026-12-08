"use client";

import { useMemo, useState } from "react";
import { ActivityList } from "@/components/ActivityList";
import { AsyncBoundary, PageHeader, SelectField, useAsync } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ACTIVITY_STATUS_LABEL } from "@/lib/format";
import type { Activity } from "@/lib/types";

export default function ActivitiesPage() {
  const { me } = useAuth();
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
        title={parent ? "Activities" : "Activities across cases"}
        subtitle={parent ? "Activities shared with you. Mark them completed and tell the team how they went." : "Filter by status or responsible person."}
      />
      <div className="mb-4 flex flex-wrap gap-3">
        <div className="w-44">
          <SelectField label="Status" value={status} onChange={(e) => setStatus(e.target.value)}
            options={[{ value: "", label: "All statuses" }, ...Object.entries(ACTIVITY_STATUS_LABEL).map(([value, label]) => ({ value, label }))]} />
        </div>
        <div className="w-52">
          <SelectField label="Responsible person" value={assignee} onChange={(e) => setAssignee(e.target.value)}
            options={[{ value: "", label: "Anyone" }, ...people.map(([id, name]) => ({ value: String(id), label: name }))]} />
        </div>
        <div className="w-44">
          <SelectField label="Timing" value={overdue} onChange={(e) => setOverdue(e.target.value)}
            options={[{ value: "", label: "All" }, { value: "true", label: "Overdue only" }]} />
        </div>
      </div>
      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        <ActivityList activities={data ?? []} onChange={refresh} showCase={!parent} />
      </AsyncBoundary>
    </>
  );
}
