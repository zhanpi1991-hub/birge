"use client";

import Link from "next/link";
import { useState } from "react";
import { AsyncBoundary, Badge, Button, EmptyState, ModalForm, PageHeader, SelectField, TextArea, TextField, planTone, useAsync } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { CASE_STATUS_LABEL, PLAN_STATUS_LABEL, fmtDate } from "@/lib/format";
import type { Child, UserOut } from "@/lib/types";

export default function CasesPage() {
  const { me } = useAuth();
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [creating, setCreating] = useState(false);
  const { data, error, loading, reload } = useAsync(
    () => api<Child[]>("/children", { query: { status, q } }),
    [status, q],
  );
  const parent = me?.role === "parent";

  return (
    <>
      <PageHeader
        title={parent ? "My child" : me?.role === "admin" ? "Cases" : "My cases"}
        subtitle={parent ? "Support plan and activities shared with you." : "Pseudonymous case profiles. Case identifiers are used instead of full names."}
        actions={me?.role === "admin" && <Button onClick={() => setCreating(true)}>New case</Button>}
      />
      {!parent && (
        <div className="mb-4 flex flex-wrap gap-3">
          <div className="w-64">
            <TextField label="Search" placeholder="Case code or name" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <div className="w-44">
            <SelectField
              label="Status"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              options={[{ value: "", label: "All statuses" }, ...Object.entries(CASE_STATUS_LABEL).map(([value, label]) => ({ value, label }))]}
            />
          </div>
        </div>
      )}
      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        {data && data.length === 0 ? (
          <EmptyState
            title={parent ? "No child is linked to your account yet" : "No cases found"}
            hint={parent ? "Ask the administrator of your support center to link your account." : me?.role === "admin" ? "Create the first case to get started." : "Cases assigned to you will appear here."}
            action={me?.role === "admin" ? <Button onClick={() => setCreating(true)}>New case</Button> : undefined}
          />
        ) : (
          <div className="overflow-x-auto rounded-xl border border-line bg-surface">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-ink-faint">
                <tr>
                  <th scope="col" className="px-4 py-3">Case</th>
                  <th scope="col" className="px-4 py-3">Status</th>
                  <th scope="col" className="px-4 py-3">Support plan</th>
                  <th scope="col" className="px-4 py-3">Specialists</th>
                  {!parent && <th scope="col" className="px-4 py-3">Parents</th>}
                  <th scope="col" className="px-4 py-3">Consent</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data?.map((c) => (
                  <tr key={c.id} className="hover:bg-canvas/60">
                    <td className="px-4 py-3">
                      <Link href={`/cases/${c.id}`} className="font-medium text-brand-700 hover:underline">
                        {c.case_code}
                      </Link>
                      <div className="text-xs text-ink-faint">
                        {c.display_name}
                        {c.age_range ? ` · age ${c.age_range}` : ""}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={c.status === "active" ? "ok" : "neutral"}>{CASE_STATUS_LABEL[c.status]}</Badge>
                    </td>
                    <td className="px-4 py-3">
                      {c.active_plan ? (
                        <>
                          <Badge tone={planTone(c.active_plan.status)}>{PLAN_STATUS_LABEL[c.active_plan.status]}</Badge>
                          <div className="mt-0.5 text-xs text-ink-faint">Review {fmtDate(c.active_plan.review_date)}</div>
                        </>
                      ) : (
                        <span className="text-ink-faint">No plan</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-ink-soft">{c.specialists.map((s) => s.full_name).join(", ") || "—"}</td>
                    {!parent && <td className="px-4 py-3 text-ink-soft">{c.parents.map((s) => s.full_name).join(", ") || "—"}</td>}
                    <td className="px-4 py-3">
                      {c.consents.data_processing === "granted" && c.consents.parent_portal_access === "granted" ? (
                        <Badge tone="ok">Granted</Badge>
                      ) : (
                        <Badge tone="warn">Action needed</Badge>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </AsyncBoundary>
      {creating && <NewCase onClose={() => setCreating(false)} onDone={reload} />}
    </>
  );
}

function NewCase({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const { data: users } = useAsync(() => api<UserOut[]>("/users"), []);
  const [f, setF] = useState({ case_code: "", display_name: "", age_range: "", admin_notes: "" });
  const [spec, setSpec] = useState<number[]>([]);
  const [par, setPar] = useState<number[]>([]);
  const toggle = (list: number[], set: (x: number[]) => void, id: number) =>
    set(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  const specialists = users?.filter((u) => u.role === "specialist" && u.is_active) ?? [];
  const parents = users?.filter((u) => u.role === "parent" && u.is_active) ?? [];
  return (
    <ModalForm
      title="New case"
      submitLabel="Create case"
      onClose={onClose}
      wide
      onSubmit={async () => {
        await api("/children", {
          method: "POST",
          body: { ...f, age_range: f.age_range || null, admin_notes: f.admin_notes || null, specialist_ids: spec, parent_ids: par },
        });
        onDone();
      }}
    >
      <p className="rounded-lg bg-info-bg px-3 py-2 text-sm text-info-fg">
        Use a pseudonymous case code and display name. Do not enter diagnoses, national ID numbers or other unnecessary sensitive details.
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Case code" required maxLength={40} value={f.case_code} onChange={(e) => setF({ ...f, case_code: e.target.value })} placeholder="BRG-0006" />
        <TextField label="Display name (pseudonym)" required maxLength={120} value={f.display_name} onChange={(e) => setF({ ...f, display_name: e.target.value })} />
        <TextField label="Age range" maxLength={20} value={f.age_range} onChange={(e) => setF({ ...f, age_range: e.target.value })} placeholder="e.g. 6-8" />
      </div>
      <TextArea label="Administrative notes" maxLength={2000} value={f.admin_notes} onChange={(e) => setF({ ...f, admin_notes: e.target.value })} />
      <fieldset>
        <legend className="mb-1 text-sm font-medium">Assign specialists</legend>
        <div className="flex flex-wrap gap-x-5 gap-y-1">
          {specialists.map((u) => (
            <label key={u.id} className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={spec.includes(u.id)} onChange={() => toggle(spec, setSpec, u.id)} />
              {u.full_name}
            </label>
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend className="mb-1 text-sm font-medium">Associate parent accounts</legend>
        <div className="flex flex-wrap gap-x-5 gap-y-1">
          {parents.length === 0 && <span className="text-sm text-ink-faint">No parent accounts yet. Add them under People.</span>}
          {parents.map((u) => (
            <label key={u.id} className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={par.includes(u.id)} onChange={() => toggle(par, setPar, u.id)} />
              {u.full_name}
            </label>
          ))}
        </div>
      </fieldset>
    </ModalForm>
  );
}
