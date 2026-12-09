import type { Key } from "@/locales/en";
import { fmtDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";

/** Weekly completed-activity counts. Rendered only from real completion timestamps. */
export function WeeklyBars({ data }: { data: { week_start: string; completed: number }[] }) {
  const { t: tr } = useI18n();
  const max = Math.max(1, ...data.map((d) => d.completed));
  const W = 480;
  const H = 140;
  const bw = W / data.length;
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H + 28}`} className="w-full" role="img" aria-label={tr("chart.weeklyAria", { n: data.length })}>
        {[0, 0.5, 1].map((t) => (
          <line key={t} x1="0" x2={W} y1={H - t * (H - 16)} y2={H - t * (H - 16)} stroke="var(--color-line)" strokeWidth="1" />
        ))}
        {data.map((d, i) => {
          const h = (d.completed / max) * (H - 16);
          return (
            <g key={d.week_start}>
              <rect x={i * bw + 10} y={H - h} width={bw - 20} height={h} rx="3" fill="var(--color-brand-600)" />
              {d.completed > 0 && (
                <text x={i * bw + bw / 2} y={H - h - 4} textAnchor="middle" fontSize="11" fill="var(--color-ink-soft)">
                  {d.completed}
                </text>
              )}
              <text x={i * bw + bw / 2} y={H + 16} textAnchor="middle" fontSize="10" fill="var(--color-ink-faint)">
                {fmtDate(d.week_start).replace(/ \d{4}$/, "")}
              </text>
            </g>
          );
        })}
      </svg>
      <figcaption className="sr-only">
        {data.map((d) => tr("chart.weekOf", { date: fmtDate(d.week_start), n: d.completed })).join("; ")}
      </figcaption>
    </figure>
  );
}

const COLORS: Record<string, string> = {
  milestone_reached: "var(--color-ok-fg)",
  in_progress: "var(--color-brand-500)",
  needs_review: "#c27a16",
  not_started: "#b6bcc6",
  discontinued: "#8a919c",
};

/** One horizontal bar per goal status, with text labels (never colour alone). */
export function GoalStatusBars({ byStatus, total }: { byStatus: Record<string, number>; total: number }) {
  const { t } = useI18n();
  const order = ["milestone_reached", "in_progress", "needs_review", "not_started", "discontinued"];
  if (!total) return null;
  return (
    <ul className="space-y-2.5">
      {order
        .filter((k) => byStatus[k])
        .map((k) => (
          <li key={k} className="grid grid-cols-[9.5rem_1fr_2rem] items-center gap-3 text-sm">
            <span className="text-ink-soft">{t(`status.goal.${k}` as Key)}</span>
            <span className="h-2.5 rounded-full bg-canvas">
              <span className="block h-2.5 rounded-full" style={{ width: `${(byStatus[k] / total) * 100}%`, background: COLORS[k] }} />
            </span>
            <span className="text-right tabular-nums">{byStatus[k]}</span>
          </li>
        ))}
    </ul>
  );
}

export function CompletionMeter({ rate, completed, total }: { rate: number | null; completed: number; total: number }) {
  const { t } = useI18n();
  if (rate === null) return <p className="text-sm text-ink-soft">{t("chart.noneAssigned")}</p>;
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between">
        <span className="text-3xl font-semibold tabular-nums">{Math.round(rate * 100)}%</span>
        <span className="text-sm text-ink-soft">
          {t("chart.completedOf", { done: completed, total })}
        </span>
      </div>
      <div className="h-2.5 rounded-full bg-canvas" role="meter" aria-valuenow={Math.round(rate * 100)} aria-valuemin={0} aria-valuemax={100} aria-label={t("chart.meterAria")}>
        <div className="h-2.5 rounded-full bg-brand-600" style={{ width: `${rate * 100}%` }} />
      </div>
    </div>
  );
}
