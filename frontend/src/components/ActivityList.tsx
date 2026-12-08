"use client";

import { useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ACTIVITY_STATUS_LABEL, fmtDate, fmtDateTime } from "@/lib/format";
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
    return <EmptyState title="No activities match" hint="Activities assigned to families and specialists appear here." />;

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
                    {a.assignee ? `Assigned to ${a.assignee.full_name}` : "Unassigned"} · Due {fmtDate(a.due_date)}
                    {a.goal_title && <> · Goal: {a.goal_title}</>}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {a.is_overdue && <Badge tone="bad">Overdue</Badge>}
                  <Badge tone={activityTone(a.status)}>{ACTIVITY_STATUS_LABEL[a.status]}</Badge>
                </div>
              </div>
              {a.instructions && <p className="mt-2 whitespace-pre-line text-sm text-ink-soft">{a.instructions}</p>}
              {a.completed_at && <p className="mt-2 text-xs text-ok-fg">Completed {fmtDateTime(a.completed_at)}</p>}
              {a.feedback.length > 0 && (
                <ul className="mt-3 space-y-2 border-t border-line pt-3" aria-label="Feedback">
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
                  <Button onClick={() => act(a, "complete")} aria-label={`Mark "${a.title}" as completed`}>
                    Mark completed
                  </Button>
                )}
                {mine && a.status === "completed" && (
                  <Button variant="secondary" onClick={() => act(a, "reopen")} aria-label={`Reopen "${a.title}"`}>
                    Reopen
                  </Button>
                )}
                {me?.role !== "admin" && a.status !== "cancelled" && (
                  <Button variant="secondary" onClick={() => setFeedbackFor(a)} aria-label={`Add feedback to "${a.title}"`}>
                    Add feedback
                  </Button>
                )}
                {me?.role === "specialist" && editContext && (
                  <Button variant="ghost" onClick={() => setEditing(a)} aria-label={`Edit "${a.title}"`}>
                    Edit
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
  const [content, setContent] = useState("");
  return (
    <ModalForm
      title={`Feedback: ${activity.title}`}
      submitLabel="Submit feedback"
      onClose={onClose}
      onSubmit={async () => {
        await api(`/activities/${activity.id}/feedback`, { method: "POST", body: { content } });
        onDone();
      }}
    >
      <TextArea label="How did it go?" required maxLength={2000} value={content} onChange={(e) => setContent(e.target.value)} hint="Describe what you observed. This is shared with the support team." />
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
      title={editing ? "Edit activity" : "New activity"}
      submitLabel={editing ? "Save changes" : "Create activity"}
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
      <TextField label="Title" required maxLength={200} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
      <TextArea label="Instructions" maxLength={4000} value={f.instructions} onChange={(e) => setF({ ...f, instructions: e.target.value })} hint="Clear, practical steps for the person responsible." />
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField label="Related goal" value={f.goal_id} onChange={(e) => setF({ ...f, goal_id: e.target.value })}
          options={[{ value: "", label: "No specific goal" }, ...goals.map((g) => ({ value: String(g.id), label: g.title }))]} />
        <SelectField label="Assigned to" value={f.assignee_id} onChange={(e) => setF({ ...f, assignee_id: e.target.value })}
          options={[{ value: "", label: "Unassigned" }, ...people_.map((p) => ({ value: String(p.id), label: p.full_name }))]} />
        <TextField label="Due date" type="date" value={f.due_date} onChange={(e) => setF({ ...f, due_date: e.target.value })} />
        {editing && activity!.status !== "completed" && (
          <SelectField label="Status" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value as typeof f.status })}
            options={["pending", "in_progress", "cancelled"].map((s) => ({ value: s, label: ACTIVITY_STATUS_LABEL[s] }))} />
        )}
      </div>
    </ModalForm>
  );
}
