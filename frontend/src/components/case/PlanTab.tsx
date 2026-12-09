"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { fmtDate, fmtDateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { TFn } from "@/lib/i18n";
import type { Key } from "@/locales/en";
import type { Child, Goal, GoalStatus, Plan, PlanStatus } from "@/lib/types";
import { Badge, Button, Card, EmptyState, ModalForm, SelectField, TextArea, TextField, goalTone, planTone } from "../ui";

function emptyPlanHint(t: TFn, role: string, consentOk: boolean): string {
  if (role === "specialist") return consentOk ? t("plan.hint.specConsent") : t("plan.hint.specNoConsent");
  if (role === "admin") return consentOk ? t("plan.hint.adminConsent") : t("plan.hint.adminNoConsent");
  return t("plan.hint.parent");
}

export function PlanTab({
  child,
  plans,
  role,
  reload,
}: {
  child: Child;
  plans: Plan[];
  role: string;
  reload: () => void;
}) {
  const { t } = useI18n();
  const specialist = role === "specialist";
  const [selected, setSelected] = useState<number | null>(null);
  const [modal, setModal] = useState<null | "plan" | "editPlan" | "goal">(null);
  const plan = plans.find((p) => p.id === selected) ?? plans.find((p) => p.status === "active") ?? plans[0];
  const consentOk = child.consents.data_processing === "granted";

  if (!plan)
    return (
      <>
        <EmptyState
          title={t("plan.none")}
          hint={emptyPlanHint(t, role, consentOk)}
          action={specialist && consentOk ? <Button onClick={() => setModal("plan")}>{t("plan.create")}</Button> : undefined}
        />
        {modal === "plan" && <PlanForm child={child} onClose={() => setModal(null)} onDone={reload} />}
      </>
    );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {plans.length > 1 ? (
          <div className="w-72">
            <SelectField label={t("plan.plan")} value={plan.id} onChange={(e) => setSelected(Number(e.target.value))}
              options={plans.map((p) => ({ value: String(p.id), label: `${p.title} (${t(`status.plan.${p.status}`)})` }))} />
          </div>
        ) : <span />}
        {specialist && (
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => setModal("plan")} disabled={!consentOk}>{t("plan.new")}</Button>
            <Button variant="secondary" onClick={() => setModal("editPlan")}>{t("plan.edit")}</Button>
          </div>
        )}
      </div>

      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold tracking-tight">{plan.title}</h2>
            <p className="mt-1 text-sm text-ink-soft">{plan.description || t("plan.noDescription")}</p>
          </div>
          <Badge tone={planTone(plan.status)}>{t(`status.plan.${plan.status}`)}</Badge>
        </div>
        <dl className="mt-4 grid gap-4 border-t border-line pt-4 text-sm sm:grid-cols-3">
          <div><dt className="text-xs uppercase tracking-wide text-ink-faint">{t("plan.created")}</dt><dd>{fmtDate(plan.created_at)}</dd></div>
          <div><dt className="text-xs uppercase tracking-wide text-ink-faint">{t("plan.reviewDate")}</dt><dd>{fmtDate(plan.review_date)}</dd></div>
          <div><dt className="text-xs uppercase tracking-wide text-ink-faint">{t("plan.specialists")}</dt><dd>{plan.specialists.map((s) => s.full_name).join(", ") || "—"}</dd></div>
        </dl>
      </Card>

      <div className="flex items-center justify-between">
        <h2 className="text-base font-semibold">{t("plan.goals")}</h2>
        {specialist && <Button onClick={() => setModal("goal")} disabled={!consentOk}>{t("plan.addGoal")}</Button>}
      </div>
      {plan.goals.length === 0 ? (
        <EmptyState title={t("plan.noGoals")} hint={t("plan.noGoalsHint")} />
      ) : (
        <ul className="space-y-4">
          {plan.goals.map((g) => (
            <GoalCard key={g.id} goal={g} canEdit={specialist && consentOk} role={role} reload={reload} />
          ))}
        </ul>
      )}
      {modal === "plan" && <PlanForm child={child} onClose={() => setModal(null)} onDone={reload} />}
      {modal === "editPlan" && <PlanForm child={child} plan={plan} onClose={() => setModal(null)} onDone={reload} />}
      {modal === "goal" && <GoalForm planId={plan.id} onClose={() => setModal(null)} onDone={reload} />}
    </div>
  );
}

function GoalCard({ goal: g, canEdit, role, reload }: { goal: Goal; canEdit: boolean; role: string; reload: () => void }) {
  const { t } = useI18n();
  const [modal, setModal] = useState<null | "milestone" | "edit">(null);
  return (
    <li className="rounded-xl border border-line bg-surface p-5" data-testid={`goal-${g.id}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="font-semibold">{g.title}</h3>
          {g.description && <p className="mt-0.5 text-sm text-ink-soft">{g.description}</p>}
        </div>
        <div className="flex items-center gap-2">
          {role !== "parent" && !g.approved_for_parent && <Badge>{t("plan.notShared")}</Badge>}
          <Badge tone={goalTone(g.status)}>{t(`status.goal.${g.status}`)}</Badge>
        </div>
      </div>
      <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
        <Field label={t("plan.expectedOutcome")} value={g.expected_outcome} />
        <Field label={t("plan.baseline")} value={g.baseline} />
        <Field label={t("plan.targetMilestone")} value={g.target_milestone} />
        <Field label={t("plan.reviewDate")} value={g.review_date ? fmtDate(g.review_date) : null} />
      </dl>
      {g.activity_counts && (
        <p className="mt-4 text-xs text-ink-faint">
          {t("plan.relatedActivities", { done: g.activity_counts.completed, total: g.activity_counts.total })}
        </p>
      )}
      <div className="mt-4 border-t border-line pt-4">
        <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-faint">{t("plan.milestones")}</h4>
        {g.milestones.length === 0 ? (
          <p className="text-sm text-ink-faint">{t("plan.noMilestones")}</p>
        ) : (
          <ol className="space-y-2.5 border-l-2 border-brand-100 pl-4">
            {[...g.milestones].reverse().map((m) => (
              <li key={m.id} className="text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={goalTone(m.status)}>{t(`status.goal.${m.status}`)}</Badge>
                  <span className="text-xs text-ink-faint">{fmtDateTime(m.recorded_at)} · {m.recorded_by.full_name}</span>
                </div>
                <p className="mt-1 text-ink-soft">{m.note}</p>
              </li>
            ))}
          </ol>
        )}
      </div>
      {canEdit && (
        <div className="mt-4 flex gap-2">
          <Button onClick={() => setModal("milestone")} aria-label={t("plan.documentMilestoneFor", { title: g.title })}>{t("plan.documentMilestone")}</Button>
          <Button variant="secondary" onClick={() => setModal("edit")} aria-label={t("plan.editGoalNamed", { title: g.title })}>{t("plan.editGoal")}</Button>
        </div>
      )}
      {modal === "milestone" && <MilestoneForm goal={g} onClose={() => setModal(null)} onDone={reload} />}
      {modal === "edit" && <GoalForm goal={g} planId={g.plan_id} onClose={() => setModal(null)} onDone={reload} />}
    </li>
  );
}

function Field({ label, value }: { label: string; value: string | null }) {
  const { t } = useI18n();
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-ink-faint">{label}</dt>
      <dd className="text-ink">{value || <span className="text-ink-faint">{t("plan.notRecorded")}</span>}</dd>
    </div>
  );
}

function PlanForm({ child, plan, onClose, onDone }: { child: Child; plan?: Plan; onClose: () => void; onDone: () => void }) {
  const { t } = useI18n();
  const [f, setF] = useState({
    title: plan?.title ?? "",
    description: plan?.description ?? "",
    review_date: plan?.review_date ?? "",
    status: (plan?.status ?? "draft") as PlanStatus,
  });
  const [spec, setSpec] = useState<number[]>(plan ? plan.specialists.map((s) => s.id) : child.specialists.map((s) => s.id));
  return (
    <ModalForm title={plan ? t("plan.form.editTitle") : t("plan.form.newTitle")} submitLabel={plan ? t("plan.form.save") : t("plan.form.createBtn")} onClose={onClose} wide
      onSubmit={async () => {
        const body = { title: f.title, description: f.description || null, review_date: f.review_date || null, specialist_ids: spec };
        if (plan) await api(`/plans/${plan.id}`, { method: "PATCH", body: { ...body, status: f.status } });
        else await api(`/children/${child.id}/plans`, { method: "POST", body: { ...body, status: f.status === "active" ? "active" : "draft" } });
        onDone();
      }}>
      <TextField label={t("plan.form.title")} required maxLength={200} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
      <TextArea label={t("plan.form.description")} maxLength={4000} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label={t("plan.reviewDate")} type="date" value={f.review_date} onChange={(e) => setF({ ...f, review_date: e.target.value })} />
        <SelectField label={t("plan.form.status")} value={f.status} onChange={(e) => setF({ ...f, status: e.target.value as PlanStatus })}
          options={(plan ? ["draft", "active", "on_hold", "completed", "archived"] : ["draft", "active"]).map((s) => ({ value: s, label: t(`status.plan.${s}` as Key) }))}
          hint={t("plan.form.statusHint")} />
      </div>
      <fieldset>
        <legend className="mb-1 text-sm font-medium">{t("plan.form.specialistsOn")}</legend>
        <div className="flex flex-wrap gap-x-5 gap-y-1">
          {child.specialists.map((u) => (
            <label key={u.id} className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={spec.includes(u.id)} onChange={() => setSpec(spec.includes(u.id) ? spec.filter((x) => x !== u.id) : [...spec, u.id])} />
              {u.full_name}
            </label>
          ))}
        </div>
      </fieldset>
    </ModalForm>
  );
}

function GoalForm({ goal, planId, onClose, onDone }: { goal?: Goal; planId: number; onClose: () => void; onDone: () => void }) {
  const { t } = useI18n();
  const [f, setF] = useState({
    title: goal?.title ?? "", description: goal?.description ?? "", expected_outcome: goal?.expected_outcome ?? "",
    baseline: goal?.baseline ?? "", target_milestone: goal?.target_milestone ?? "", review_date: goal?.review_date ?? "",
    approved_for_parent: goal?.approved_for_parent ?? false,
  });
  return (
    <ModalForm title={goal ? t("goal.form.editTitle") : t("goal.form.newTitle")} submitLabel={goal ? t("goal.form.save") : t("goal.form.add")} onClose={onClose} wide
      onSubmit={async () => {
        const body = {
          title: f.title, description: f.description || null, expected_outcome: f.expected_outcome || null,
          baseline: f.baseline || null, target_milestone: f.target_milestone || null,
          review_date: f.review_date || null, approved_for_parent: f.approved_for_parent,
        };
        if (goal) await api(`/goals/${goal.id}`, { method: "PATCH", body });
        else await api(`/plans/${planId}/goals`, { method: "POST", body });
        onDone();
      }}>
      <TextField label={t("goal.form.title")} required maxLength={200} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
      <TextArea label={t("plan.form.description")} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />
      <TextArea label={t("plan.expectedOutcome")} value={f.expected_outcome} onChange={(e) => setF({ ...f, expected_outcome: e.target.value })} />
      <TextArea label={t("goal.form.baseline")} value={f.baseline} onChange={(e) => setF({ ...f, baseline: e.target.value })} hint={t("goal.form.baselineHint")} />
      <TextArea label={t("plan.targetMilestone")} value={f.target_milestone} onChange={(e) => setF({ ...f, target_milestone: e.target.value })} />
      <TextField label={t("plan.reviewDate")} type="date" value={f.review_date} onChange={(e) => setF({ ...f, review_date: e.target.value })} />
      <label className="flex items-start gap-2 text-sm">
        <input type="checkbox" className="mt-1" checked={f.approved_for_parent} onChange={(e) => setF({ ...f, approved_for_parent: e.target.checked })} />
        <span><span className="font-medium">{t("goal.form.share")}</span><br /><span className="text-ink-faint">{t("goal.form.shareHint")}</span></span>
      </label>
    </ModalForm>
  );
}

function MilestoneForm({ goal, onClose, onDone }: { goal: Goal; onClose: () => void; onDone: () => void }) {
  const { t } = useI18n();
  const [status, setStatus] = useState<GoalStatus>(goal.status === "not_started" ? "in_progress" : goal.status);
  const [note, setNote] = useState("");
  const [next, setNext] = useState("");
  return (
    <ModalForm title={t("ms.title", { title: goal.title })} submitLabel={t("ms.save")} onClose={onClose}
      onSubmit={async () => {
        await api(`/goals/${goal.id}/milestones`, { method: "POST", body: { status, note, next_review_date: next || null } });
        onDone();
      }}>
      <SelectField label={t("ms.status")} value={status} onChange={(e) => setStatus(e.target.value as GoalStatus)}
        options={(["not_started", "in_progress", "milestone_reached", "needs_review", "discontinued"] as const).map((value) => ({ value, label: t(`status.goal.${value}`) }))} />
      <TextArea label={t("ms.observed")} required maxLength={4000} value={note} onChange={(e) => setNote(e.target.value)}
        hint={t("ms.observedHint")} />
      <TextField label={t("ms.nextReview")} type="date" value={next} onChange={(e) => setNext(e.target.value)} />
    </ModalForm>
  );
}
