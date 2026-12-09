"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ActivitiesTab } from "@/components/case/ActivitiesTab";
import { ConsentTab } from "@/components/case/ConsentTab";
import { FamilyMessagesCard } from "@/components/case/FamilyMessagesCard";
import { ObservationsTab } from "@/components/case/ObservationsTab";
import { PlanTab } from "@/components/case/PlanTab";
import { ProgressTab } from "@/components/case/ProgressTab";
import { Alert, AsyncBoundary, Badge, Button, Card, ModalForm, PageHeader, SelectField, Tabs, TextArea, useAsync } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { CONSENT_NAME, label } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Child, Plan, UserOut } from "@/lib/types";

export default function CasePage() {
  const { id } = useParams<{ id: string }>();
  const { me } = useAuth();
  const { t } = useI18n();
  const [tab, setTab] = useState<string | null>(null);
  const [version, setVersion] = useState(0);
  const child = useAsync(() => api<Child>(`/children/${id}`), [id, version]);
  const plans = useAsync(() => api<Plan[]>("/plans", { query: { child_id: id } }), [id, version]);
  const role = me?.role ?? "parent";
  const refresh = () => setVersion((v) => v + 1);

  const c = child.data;
  const portalOk = role !== "parent" || c?.consents.parent_portal_access === "granted";
  const tabs = !c
    ? []
    : role === "parent"
      ? portalOk
        ? [{ id: "plan", label: t("case.tab.plan") }, { id: "activities", label: t("case.tab.activities") }, { id: "progress", label: t("case.tab.progress") }, { id: "consent", label: t("case.tab.consent") }]
        : [{ id: "consent", label: t("case.tab.consent") }]
      : [
          { id: "overview", label: t("case.tab.overview") }, { id: "plan", label: t("case.tab.planGoals") }, { id: "activities", label: t("case.tab.activities") },
          { id: "observations", label: t("case.tab.observations") }, { id: "progress", label: t("case.tab.progress") },
          ...(role === "admin" ? [{ id: "consent", label: t("case.tab.consent") }] : []),
        ];
  const active = tab && tabs.some((x) => x.id === tab) ? tab : tabs[0]?.id;

  return (
    <AsyncBoundary loading={(child.loading && !c) || (plans.loading && !plans.data)} error={child.error ?? plans.error} onRetry={refresh}>
      {c && (
        <>
          <p className="mb-2 text-sm"><Link href="/cases" className="text-brand-700 hover:underline">{t("case.back", { where: role === "parent" ? t("cases.titleParent") : t("cases.titleAdmin") })}</Link></p>
          <PageHeader
            title={`${c.case_code} · ${c.display_name}`}
            subtitle={<>{c.age_range ? t("case.agePrefix", { range: c.age_range }) : ""}<Badge tone={c.status === "active" ? "ok" : "neutral"}>{t(`status.case.${c.status}`)}</Badge></>}
            actions={role !== "parent" && (<div className="flex gap-2"><Link href={`/cases/${c.id}/reports`} className="inline-flex items-center rounded-lg border border-line bg-white px-3.5 py-2 text-sm font-medium hover:bg-canvas">{t("case.reports")}</Link><Link href={`/cases/${c.id}/intelligence`} className="inline-flex items-center rounded-lg border border-line bg-white px-3.5 py-2 text-sm font-medium hover:bg-canvas">{t("case.intelligence")}</Link><Link href={`/cases/${c.id}/report`} className="inline-flex items-center rounded-lg border border-line bg-white px-3.5 py-2 text-sm font-medium hover:bg-canvas">{t("case.generateReport")}</Link></div>)}
          />
          {role === "parent" && !portalOk && (
            <div className="mb-5"><Alert tone="warn">{t("case.portalHidden")}</Alert></div>
          )}
          {role !== "parent" && c.consents.data_processing !== "granted" && (
            <div className="mb-5"><Alert tone="warn">{t("case.dpNotice", { state: label(t, (x) => `consent.state.${x}`, c.consents.data_processing ?? "pending") })}</Alert></div>
          )}
          <Tabs tabs={tabs} active={active ?? ""} onChange={setTab} />
          <div role="tabpanel" id={`panel-${active}`} aria-labelledby={`tab-${active}`}>
            {active === "overview" && <Overview child={c} role={role} onChange={refresh} />}
            {active === "plan" && <PlanTab child={c} plans={plans.data ?? []} role={role} reload={refresh} />}
            {active === "activities" && <ActivitiesTab key={version} child={c} plans={plans.data ?? []} role={role} />}
            {active === "observations" && <ObservationsTab key={version} child={c} plans={plans.data ?? []} role={role} />}
            {active === "progress" && <ProgressTab child={c} version={version} />}
            {active === "consent" && <ConsentTab child={c} role={role} onChange={refresh} />}
          </div>
        </>
      )}
    </AsyncBoundary>
  );
}

function Overview({ child, role, onChange }: { child: Child; role: string; onChange: () => void }) {
  const { t } = useI18n();
  const [modal, setModal] = useState<null | "edit" | "people">(null);
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <Card title={t("case.profile")} action={role === "admin" && <Button variant="secondary" onClick={() => setModal("edit")}>{t("ui.edit")}</Button>}>
        <dl className="space-y-3 text-sm">
          <div><dt className="text-xs uppercase tracking-wide text-ink-faint">{t("case.activePlan")}</dt><dd>{child.active_plan ? `${child.active_plan.title} (${t(`status.plan.${child.active_plan.status}`)})` : t("case.noActivePlan")}</dd></div>
          {role === "admin" && <div><dt className="text-xs uppercase tracking-wide text-ink-faint">{t("case.adminNotes")}</dt><dd className="whitespace-pre-line">{child.admin_notes || t("ui.none")}</dd></div>}
          <div>
            <dt className="text-xs uppercase tracking-wide text-ink-faint">{t("case.tab.consent")}</dt>
            <dd className="mt-1 flex flex-wrap gap-2">
              {Object.entries(child.consents).map(([k, v]) => <Badge key={k} tone={v === "granted" ? "ok" : v === "withdrawn" ? "bad" : "warn"}>{label(t, CONSENT_NAME, k)}: {label(t, (x) => `consent.state.${x}`, v)}</Badge>)}
            </dd>
          </div>
        </dl>
      </Card>
      <Card title={t("case.supportTeam")} action={role === "admin" && <Button variant="secondary" onClick={() => setModal("people")}>{t("ui.manage")}</Button>}>
        <h3 className="text-xs uppercase tracking-wide text-ink-faint">{t("plan.specialists")}</h3>
        <ul className="mb-4 mt-1 text-sm">{child.specialists.length ? child.specialists.map((s) => <li key={s.id}>{s.full_name}</li>) : <li className="text-ink-faint">{t("case.noneAssigned")}</li>}</ul>
        <h3 className="text-xs uppercase tracking-wide text-ink-faint">{t("case.parentAccounts")}</h3>
        <ul className="mt-1 text-sm">{child.parents.length ? child.parents.map((s) => <li key={s.id}>{s.full_name}</li>) : <li className="text-ink-faint">{t("case.noneAssociated")}</li>}</ul>
      </Card>
      {role !== "parent" && (
        <div className="lg:col-span-2">
          <FamilyMessagesCard childId={child.id} canMark={role === "specialist"} />
        </div>
      )}
      {modal === "edit" && <EditCase child={child} onClose={() => setModal(null)} onDone={onChange} />}
      {modal === "people" && <ManagePeople child={child} onClose={() => setModal(null)} onDone={onChange} />}
    </div>
  );
}

function EditCase({ child, onClose, onDone }: { child: Child; onClose: () => void; onDone: () => void }) {
  const { t } = useI18n();
  const [status, setStatus] = useState(child.status);
  const [notes, setNotes] = useState(child.admin_notes ?? "");
  return (
    <ModalForm title={t("case.editTitle")} submitLabel={t("ui.save")} onClose={onClose}
      onSubmit={async () => { await api(`/children/${child.id}`, { method: "PATCH", body: { status, admin_notes: notes || null } }); onDone(); }}>
      <SelectField label={t("case.caseStatus")} value={status} onChange={(e) => setStatus(e.target.value as Child["status"])}
        options={(["active", "paused", "closed"] as const).map((value) => ({ value, label: t(`status.case.${value}`) }))} />
      <TextArea label={t("case.adminNotes")} maxLength={2000} value={notes} onChange={(e) => setNotes(e.target.value)} />
    </ModalForm>
  );
}

function ManagePeople({ child, onClose, onDone }: { child: Child; onClose: () => void; onDone: () => void }) {
  const { t } = useI18n();
  const { data: users } = useAsync(() => api<UserOut[]>("/users"), []);
  const [spec, setSpec] = useState(child.specialists.map((s) => s.id));
  const [par, setPar] = useState(child.parents.map((s) => s.id));
  const tog = (l: number[], s: (x: number[]) => void, id: number) => s(l.includes(id) ? l.filter((x) => x !== id) : [...l, id]);
  return (
    <ModalForm title={t("case.manageTitle")} submitLabel={t("case.saveTeam")} onClose={onClose}
      onSubmit={async () => {
        await api(`/children/${child.id}/specialists`, { method: "PUT", body: { ids: spec } });
        await api(`/children/${child.id}/parents`, { method: "PUT", body: { ids: par } });
        onDone();
      }}>
      <fieldset>
        <legend className="mb-1 text-sm font-medium">{t("plan.specialists")}</legend>
        {users?.filter((u) => u.role === "specialist" && u.is_active).map((u) => (
          <label key={u.id} className="mr-5 inline-flex items-center gap-2 text-sm"><input type="checkbox" checked={spec.includes(u.id)} onChange={() => tog(spec, setSpec, u.id)} />{u.full_name}</label>
        ))}
      </fieldset>
      <fieldset>
        <legend className="mb-1 text-sm font-medium">{t("case.parentAccounts")}</legend>
        {users?.filter((u) => u.role === "parent" && u.is_active).map((u) => (
          <label key={u.id} className="mr-5 inline-flex items-center gap-2 text-sm"><input type="checkbox" checked={par.includes(u.id)} onChange={() => tog(par, setPar, u.id)} />{u.full_name}</label>
        ))}
      </fieldset>
    </ModalForm>
  );
}
