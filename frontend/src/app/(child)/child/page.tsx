"use client";

import Link from "next/link";
import { useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { iconFor, FEELING_ICON } from "@/components/child/icons";
import { Alert, Loading } from "@/components/ui";
import { useI18n } from "@/lib/i18n";
import type { ChildHome, ChildTask, Feeling } from "@/lib/types";
import { useAsync } from "@/components/ui";

const SLOTS = ["morning", "afternoon", "evening", "anytime"] as const;
const FEELINGS: Feeling[] = ["happy", "calm", "tired", "worried", "upset"];

export default function ChildHomePage() {
  const { t } = useI18n();
  const { data, error, loading, reload } = useAsync(() => api<ChildHome>("/child/home"), []);
  const [thanks, setThanks] = useState(false);
  const [feelError, setFeelError] = useState<string | null>(null);

  if (loading && !data) return <Loading label={t("common.loadingWorkspace")} />;
  if (error || !data) {
    const notReady = /not switched on|not set up/i.test(error ?? "");
    return (
      <div className="space-y-3">
        <Alert tone={notReady ? "info" : "bad"}>{notReady ? t("child.notReady") : t("child.loadError")}</Alert>
        {!notReady && error && <p className="text-sm text-ink-soft">{error}</p>}
      </div>
    );
  }

  async function checkin(f: Feeling) {
    setFeelError(null);
    try {
      await api("/child/checkin", { method: "POST", body: { feeling: f } });
      setThanks(true);
      void reload();
    } catch (e) {
      setFeelError(errorMessage(e));
    }
  }

  const bySlot = (slot: string) =>
    data.schedule.filter((x) => (x.time_of_day ?? "anytime") === slot);

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-extrabold text-brand-900">{t("child.today")}</h1>

      {data.reminders.length > 0 && (
        <ul className="space-y-2" aria-label={t("child.reminders")}>
          {data.reminders.map((r) => (
            <li key={r.task_id}>
              <Link
                href={`/child/tasks/${r.task_id}`}
                className="flex min-h-14 items-center gap-3 rounded-2xl bg-[#fde9c8] px-4 py-3 text-lg font-semibold text-[#6b3a00]"
              >
                <span aria-hidden>⏰</span>
                {t(`child.reminder.${r.kind}` as "child.reminder.now", { title: r.title })}
              </Link>
            </li>
          ))}
        </ul>
      )}

      {data.schedule.length === 0 && <p className="rounded-2xl bg-white p-6 text-center text-xl font-semibold">🎉 {t("child.nothing")}</p>}

      {SLOTS.map((slot) => {
        const items = bySlot(slot);
        if (items.length === 0) return null;
        return (
          <section key={slot} aria-labelledby={`slot-${slot}`} className="space-y-3">
            <h2 id={`slot-${slot}`} className="text-xl font-bold text-brand-800">
              {t(`child.slot.${slot}` as "child.slot.morning")}
            </h2>
            <ul className="space-y-3">
              {items.map((task) => (
                <TaskCard key={task.id} task={task} />
              ))}
            </ul>
          </section>
        );
      })}
      {data.later_count > 0 && <p className="text-center text-ink-soft">{t("child.later", { n: data.later_count })}</p>}

      <section aria-labelledby="feel" className="rounded-2xl bg-white p-5">
        <h2 id="feel" className="text-xl font-bold text-brand-800">
          {t("child.feel.title")}
        </h2>
        <div className="mt-3 grid grid-cols-5 gap-2" role="group" aria-labelledby="feel">
          {FEELINGS.map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => checkin(f)}
              aria-pressed={data.checkin_today === f}
              className={`flex min-h-20 flex-col items-center justify-center rounded-2xl border-2 text-sm font-semibold ${
                data.checkin_today === f ? "border-brand-700 bg-brand-50" : "border-transparent bg-canvas hover:bg-brand-50"
              }`}
            >
              <span aria-hidden className="text-3xl">{FEELING_ICON[f]}</span>
              {t(`child.feel.${f}` as "child.feel.happy")}
            </button>
          ))}
        </div>
        {thanks && <p role="status" className="mt-3 font-semibold text-ok-fg">{t("child.feel.thanks")}</p>}
        {feelError && <p className="mt-2"><Alert>{feelError}</Alert></p>}
      </section>

      {data.open_help.length > 0 && (
        <div role="status" className="space-y-1 rounded-2xl bg-info-bg p-4 font-semibold text-info-fg">
          <p>
            🙋 {t("child.help.waiting", { who: data.open_help.map((h) => t(h.target === "parent" ? "child.help.parent" : "child.help.specialist")).join(", ") })}
          </p>
          {data.open_help.some((h) => h.status === "acknowledged") && <p>👀 {t("child.help.seen")}</p>}
        </div>
      )}
    </div>
  );
}

function TaskCard({ task }: { task: ChildTask }) {
  const { t } = useI18n();
  return (
    <li>
      <Link
        href={`/child/tasks/${task.id}`}
        className={`flex min-h-20 items-center gap-4 rounded-2xl border-2 p-4 ${
          task.done ? "border-ok-fg/30 bg-ok-bg" : "border-brand-200 bg-white hover:bg-brand-50"
        }`}
      >
        <span aria-hidden className="text-4xl">{task.done ? "✅" : iconFor(task.icon)}</span>
        <span className="flex-1">
          <span className="block text-xl font-bold">{task.title}</span>
          <span className="block text-sm text-ink-soft">
            {task.done ? t("child.done") : task.carried_over ? t("child.waiting") : task.step_count > 0 ? t("child.stepsCount", { n: task.step_count }) : t("child.openTask")}
          </span>
        </span>
        <span aria-hidden className="text-2xl text-brand-700">›</span>
      </Link>
    </li>
  );
}
