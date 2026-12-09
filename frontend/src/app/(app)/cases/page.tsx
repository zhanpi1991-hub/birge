"use client";

import Link from "next/link";
import { useState } from "react";
import { AsyncBoundary, Badge, Button, EmptyState, ModalForm, PageHeader, SelectField, TextArea, TextField, planTone, useAsync } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Child, UserOut } from "@/lib/types";

export default function CasesPage() {
  const { me } = useAuth();
  const { t } = useI18n();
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
        title={parent ? t("cases.titleParent") : me?.role === "admin" ? t("cases.titleAdmin") : t("cases.titleMine")}
        subtitle={parent ? t("cases.subtitleParent") : t("cases.subtitleStaff")}
        actions={me?.role === "admin" && <Button onClick={() => setCreating(true)}>{t("cases.new")}</Button>}
      />
      {!parent && (
        <div className="mb-4 flex flex-wrap gap-3">
          <div className="w-64">
            <TextField label={t("cases.search")} placeholder={t("cases.searchPh")} value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <div className="w-44">
            <SelectField
              label={t("cases.status")}
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              options={[{ value: "", label: t("cases.allStatuses") }, ...(["active", "paused", "closed"] as const).map((value) => ({ value, label: t(`status.case.${value}`) }))]}
            />
          </div>
        </div>
      )}
      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        {data && data.length === 0 ? (
          <EmptyState
            title={parent ? t("cases.emptyParent") : t("cases.empty")}
            hint={parent ? t("cases.emptyParentHint") : me?.role === "admin" ? t("cases.emptyAdminHint") : t("cases.emptyStaffHint")}
            action={me?.role === "admin" ? <Button onClick={() => setCreating(true)}>{t("cases.new")}</Button> : undefined}
          />
        ) : (
          <div className="relative overflow-x-auto rounded-xl border border-line bg-surface">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-ink-faint">
                <tr>
                  <th scope="col" className="px-4 py-3">{t("cases.colCase")}</th>
                  <th scope="col" className="px-4 py-3">{t("cases.colStatus")}</th>
                  <th scope="col" className="px-4 py-3">{t("cases.colPlan")}</th>
                  <th scope="col" className="px-4 py-3">{t("cases.colSpecialists")}</th>
                  {!parent && <th scope="col" className="px-4 py-3">{t("cases.colParents")}</th>}
                  <th scope="col" className="px-4 py-3">{t("cases.colConsent")}</th>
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
                        {c.age_range ? ` · ${t("cases.age", { range: c.age_range })}` : ""}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={c.status === "active" ? "ok" : "neutral"}>{t(`status.case.${c.status}`)}</Badge>
                    </td>
                    <td className="px-4 py-3">
                      {c.active_plan ? (
                        <>
                          <Badge tone={planTone(c.active_plan.status)}>{t(`status.plan.${c.active_plan.status}`)}</Badge>
                          <div className="mt-0.5 text-xs text-ink-faint">{t("cases.review", { date: fmtDate(c.active_plan.review_date) })}</div>
                        </>
                      ) : (
                        <span className="text-ink-faint">{t("cases.noPlan")}</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-ink-soft">{c.specialists.map((s) => s.full_name).join(", ") || "—"}</td>
                    {!parent && <td className="px-4 py-3 text-ink-soft">{c.parents.map((s) => s.full_name).join(", ") || "—"}</td>}
                    <td className="px-4 py-3">
                      {c.consents.data_processing === "granted" && c.consents.parent_portal_access === "granted" ? (
                        <Badge tone="ok">{t("cases.consentGranted")}</Badge>
                      ) : (
                        <Badge tone="warn">{t("cases.consentNeeded")}</Badge>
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
  const { t } = useI18n();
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
      title={t("cases.newTitle")}
      submitLabel={t("cases.create")}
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
        {t("cases.pseudoNote")}
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label={t("cases.caseCode")} required maxLength={40} value={f.case_code} onChange={(e) => setF({ ...f, case_code: e.target.value })} placeholder="BRG-0006" />
        <TextField label={t("cases.displayName")} required maxLength={120} value={f.display_name} onChange={(e) => setF({ ...f, display_name: e.target.value })} />
        <TextField label={t("cases.ageRange")} maxLength={20} value={f.age_range} onChange={(e) => setF({ ...f, age_range: e.target.value })} placeholder={t("cases.ageRangePh")} />
      </div>
      <TextArea label={t("cases.adminNotes")} maxLength={2000} value={f.admin_notes} onChange={(e) => setF({ ...f, admin_notes: e.target.value })} />
      <fieldset>
        <legend className="mb-1 text-sm font-medium">{t("cases.assignSpecialists")}</legend>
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
        <legend className="mb-1 text-sm font-medium">{t("cases.associateParents")}</legend>
        <div className="flex flex-wrap gap-x-5 gap-y-1">
          {parents.length === 0 && <span className="text-sm text-ink-faint">{t("cases.noParentsYet")}</span>}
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
