"use client";

import { api } from "@/lib/api";
import { Alert, Loading, useAsync } from "@/components/ui";
import { useI18n } from "@/lib/i18n";
import type { ChildAchievements } from "@/lib/types";

export default function StarsPage() {
  const { t } = useI18n();
  const { data, error, loading } = useAsync(() => api<ChildAchievements>("/child/achievements"), []);
  if (loading && !data) return <Loading />;
  if (error || !data) return <Alert>{t("child.loadError")}</Alert>;
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-extrabold text-brand-900">⭐ {t("child.stars.title")}</h1>
      <div className="grid grid-cols-3 gap-3 text-center">
        {[
          [data.completed_total, t("child.stars.total", { n: data.completed_total })],
          [data.completed_today, t("child.stars.today", { n: data.completed_today })],
          [data.streak_days, t("child.stars.streak", { n: data.streak_days })],
        ].map(([n, label]) => (
          <div key={String(label)} className="rounded-2xl bg-white p-4">
            <p className="text-4xl font-extrabold text-brand-800">{n}</p>
            <p className="text-sm font-semibold text-ink-soft">{label}</p>
          </div>
        ))}
      </div>
      <ul className="grid gap-3 sm:grid-cols-2">
        {data.badges.map((b) => (
          <li key={b.key} className={`flex min-h-20 items-center gap-4 rounded-2xl border-2 p-4 ${b.earned ? "border-[#e7b100] bg-[#fff4cc]" : "border-line bg-white opacity-80"}`}>
            <span aria-hidden className="text-4xl">{b.earned ? "🏅" : "🔒"}</span>
            <span>
              <span className="block text-lg font-bold">{t(`child.badge.${b.key}` as "child.badge.first_task")}</span>
              <span className="block text-sm text-ink-soft">{b.earned ? t("child.badge.earned") : t("child.badge.progress", { value: b.value, threshold: b.threshold })}</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
