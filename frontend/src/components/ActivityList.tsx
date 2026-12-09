"use client";

import { useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtDate, fmtDateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Key } from "@/locales/en";
import type { Activity, Goal, UserBrief } from "@/lib/types";
import { Alert, Badge, Button, EmptyState, ModalForm, SelectField, TextArea, TextField, activityTone } from "./ui";

export function ActivityList({
  activities,
  onChange,
  showCase,
  editContext,
}: {
  activities: Activity[];
  onChange: () => void;
  showCase?: boolean;
  /** When provided, specialists can edit activities (people/goals offered in the form). */
  editContext?: { people: UserBrief[]; goals: Goal[] };
}) {
  const { me } = useAuth();
  const { t } = useI18n();
  const [feedbackFor, setFeedbackFor] = useState<Activity | null>(null);
  const [editing, setEditing] = useState<Activity | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function act(a: Activity, action: "complete" | "reopen") {
    setError(null);
    try {
      await api(`/activities/${a.id}/${action}`, { method: "POST" });
      onChange();
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  if (!activities.length)
    return <EmptyState title={t("act.noMatch")} hint={t("act.noMatchHint")} />;

  return (
    <div className="space-y-3">
      {error && <Alert>{error}</Alert>}
      <ul className="space-y-3">
        {activities.map((a) => {
          const mine = me?.role === "specialist" || (me?.role === "parent" && a.assignee?.id === me.user.id);
          const open = a.status === "pending" || a.status === "in_progress";
          return (
            <li key={a.id} className="rounded-xl border border-line bg-surface p-4" data-testid={`activity-${a.id}`}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <h3 className="font-medium">{a.title}</h3>
                  <p className="mt-0.5 text-xs text-ink-faint">
                    {showCase && <>{a.child_code} · </>}
                    {a.assignee ? t("act.assignedTo", { name: a.assignee.full_name }) : t("act.unassigned")} · {t("act.due", { date: fmtDate(a.due_date) })}
                    {a.goal_title && <> · {t("act.goal", { title: a.goal_title })}</>}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {a.is_overdue && <Badge tone="bad">{t("act.overdue")}</Badge>}
                  <Badge tone={activityTone(a.status)}>{t(`status.activity.${a.status}`)}</Badge>
                </div>
              </div>
              {a.instructions && <p className="mt-2 whitespace-pre-line text-sm text-ink-soft">{a.instructions}</p>}
              {a.completed_at && <p className="mt-2 text-xs text-ok-fg">{t("act.completedAt", { when: fmtDateTime(a.completed_at) })}</p>}
              {a.feedback.length > 0 && (
                <ul className="mt-3 space-y-2 border-t border-line pt-3" aria-label={t("act.feedback")}>
                  {a.feedback.map((f) => (
                    <li key={f.id} className="text-sm">
                      <span className="font-medium">{f.author.full_name}</span>
                      <span className="text-xs text-ink-faint"> · {fmtDateTime(f.created_at)}</span>
                      <p className="text-ink-soft">{f.content}</p>
                    </li>
                  ))}
                </ul>
              )}
              <div className="mt-3 flex flex-wrap gap-2">
                {mine && open && (
                  <Button onClick={() => act(a, "complete")} aria-label={t("act.markDoneNamed", { title: a.title })}>
                    {t("act.markDone")}
                  </Button>
                )}
                {mine && a.status === "completed" && (
                  <Button variant="secondary" onClick={() => act(a, "reopen")} aria-label={t("act.reopenNamed", { title: a.title })}>
                    {t("act.reopen")}
                  </Button>
                )}
                {me?.role !== "admin" && a.status !== "cancelled" && (
                  <Button variant="secondary" onClick={() => setFeedbackFor(a)} aria-label={t("act.addFeedbackNamed", { title: a.title })}>
                    {t("act.addFeedback")}
                  </Button>
                )}
                {me?.role === "specialist" && editContext && (
                  <Button variant="ghost" onClick={() => setEditing(a)} aria-label={t("act.editNamed", { title: a.title })}>
                    {t("ui.edit")}
                  </Button>
                )}
              </div>
            </li>
          );
        })}
      </ul>
      {feedbackFor && <FeedbackForm activity={feedbackFor} onClose={() => setFeedbackFor(null)} onDone={onChange} />}
      {editing && editContext && <ActivityForm activity={editing} planId={editing.plan_id} onClose={() => setEditing(null)} onDone={onChange} people={editContext.people} goals={editContext.goals} />}
    </div>
  );
}

function FeedbackForm({ activity, onClose, onDone }: { activity: Activity; onClose: () => void; onDone: () => void }) {
  const { t } = useI18n();
  const [content, setContent] = useState("");
  return (
    <ModalForm
      title={t("act.fb.title", { title: activity.title })}
      submitLabel={t("act.fb.submit")}
      onClose={onClose}
      onSubmit={async () => {
        await api(`/activities/${activity.id}/feedback`, { method: "POST", body: { content } });
        onDone();
      }}
    >
      <TextArea label={t("act.fb.how")} required maxLength={2000} value={content} onChange={(e) => setContent(e.target.value)} hint={t("act.fb.hint")} />
    </ModalForm>
  );
}

/** Create (activity undefined) or edit an activity. */
export function ActivityForm({
  activity,
  planId,
  people,
  goals,
  onClose,
  onDone,
}: {
  activity?: Activity;
  planId: number;
  people: UserBrief[];
  goals: Goal[];
  onClose: () => void;
  onDone: () => void;
}) {
  const { t } = useI18n();
  const editing = !!activity;
  const [f, setF] = useState({
    title: activity?.title ?? "",
    instructions: activity?.instructions ?? "",
    goal_id: activity?.goal_id ? String(activity.goal_id) : "",
    assignee_id: activity?.assignee ? String(activity.assignee.id) : "",
    due_date: activity?.due_date ?? "",
    status: activity?.status ?? "pending",
  });
  const people_ = activity?.assignee && !people.some((p) => p.id === activity.assignee!.id) ? [...people, activity.assignee] : people;
  return (
    <ModalForm
      title={editing ? t("act.form.edit") : t("act.form.new")}
      submitLabel={editing ? t("act.form.save") : t("act.form.create")}
      onClose={onClose}
      wide
      onSubmit={async () => {
        const body = {
          title: f.title,
          instructions: f.instructions || null,
          goal_id: f.goal_id ? Number(f.goal_id) : null,
          assignee_id: f.assignee_id ? Number(f.assignee_id) : null,
          due_date: f.due_date || null,
          ...(editing && f.status !== "completed" ? { status: f.status } : {}),
        };
        if (editing) await api(`/activities/${activity!.id}`, { method: "PATCH", body });
        else await api(`/plans/${planId}/activities`, { method: "POST", body });
        onDone();
      }}
    >
      <TextField label={t("act.form.title")} required maxLength={200} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
      <TextArea label={t("act.form.instructions")} maxLength={4000} value={f.instructions} onChange={(e) => setF({ ...f, instructions: e.target.value })} hint={t("act.form.instructionsHint")} />
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField label={t("act.form.goal")} value={f.goal_id} onChange={(e) => setF({ ...f, goal_id: e.target.value })}
          options={[{ value: "", label: t("act.form.noGoal") }, ...goals.map((g) => ({ value: String(g.id), label: g.title }))]} />
        <SelectField label={t("act.form.assignee")} value={f.assignee_id} onChange={(e) => setF({ ...f, assignee_id: e.target.value })}
          options={[{ value: "", label: t("act.unassigned") }, ...people_.map((p) => ({ value: String(p.id), label: p.full_name }))]} />
        <TextField label={t("act.form.dueDate")} type="date" value={f.due_date} onChange={(e) => setF({ ...f, due_date: e.target.value })} />
        {editing && activity!.status !== "completed" && (
          <SelectField label={t("act.form.status")} value={f.status} onChange={(e) => setF({ ...f, status: e.target.value as typeof f.status })}
            options={["pending", "in_progress", "cancelled"].map((s) => ({ value: s, label: t(`status.activity.${s}` as Key) }))} />
        )}
      </div>
    </ModalForm>
  );
}
