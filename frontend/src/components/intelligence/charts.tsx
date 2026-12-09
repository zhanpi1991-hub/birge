"use client";

import { useState } from "react";
import type { PeriodSummary, SeriesPoint } from "@/lib/types";
import { fmtDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { en, type Key } from "@/locales/en";

// Colour-blind-safe pair that is also distinguishable without colour: "due" is an outlined bar, "completed" is filled.
const DUE = "#4a5568"; // slate, 7.5:1 on white
const DONE = "#1a5651"; // brand teal, 8.6:1 on white
const GRID = "#e4e7ec";

const label = (p: SeriesPoint, g: "day" | "week") =>
  g === "day" || p.start === p.end ? fmtDate(p.start).replace(/ \d{4}$/, "") : `${fmtDate(p.start).replace(/ \d{4}$/, "")}–${fmtDate(p.end).replace(/ \d{4}$/, "")}`;

function niceMax(v: number) {
  if (v <= 4) return 4;
  const step = Math.pow(10, Math.floor(Math.log10(v)));
  return Math.ceil(v / step) * step;
}

/** Activities due vs completed per day/week. Every bar is focusable and has a text equivalent in the table below. */
export function TrendChart({ points, granularity, title, description }: { points: SeriesPoint[]; granularity: "day" | "week"; title: string; description: string }) {
  const { t: tr } = useI18n();
  const [active, setActive] = useState<number | null>(null);
  const W = 640;
  const H = 220;
  const L = 34;
  const B = 34;
  const T = 12;
  const max = niceMax(Math.max(0, ...points.flatMap((p) => [p.due, p.completed])));
  const slot = (W - L - 8) / Math.max(1, points.length);
  const bw = Math.max(3, Math.min(22, slot / 2 - 2));
  const y = (v: number) => T + (H - T - B) * (1 - v / max);
  const every = Math.ceil(points.length / 10);
  const total = points.reduce((a, p) => a + p.due + p.completed, 0);
  const a = active !== null ? points[active] : null;
  return (
    <figure className="space-y-3">
      <figcaption>
        <p className="font-medium">{title}</p>
        <p className="text-sm text-ink-soft">{description}</p>
      </figcaption>
      {total === 0 ? (
        <p className="rounded-lg border border-dashed border-line px-4 py-8 text-center text-sm text-ink-soft">{tr("chart.noData")}</p>
      ) : (
        <div className="relative">
          {/* min-width keeps axis text readable on phones; the area scrolls sideways (and by keyboard) instead of shrinking */}
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={tr("chart.scrollable", { title })}>
          <svg viewBox={`0 0 ${W} ${H}`} className="w-full min-w-[560px]" role="img" aria-label={tr("chart.useTable", { title })}>
            {[0, 0.25, 0.5, 0.75, 1].map((t) => (
              <g key={t}>
                <line x1={L} x2={W} y1={y(max * t)} y2={y(max * t)} stroke={GRID} />
                <text x={L - 6} y={y(max * t) + 4} textAnchor="end" fontSize="11" fill="#475467">{Math.round(max * t)}</text>
              </g>
            ))}
            {points.map((p, i) => {
              const cx = L + slot * i + slot / 2;
              return (
                <g
                  key={p.start}
                  tabIndex={0}
                  role="group"
                  aria-label={`${label(p, granularity)}: ${tr("chart.dueLabel", { n: p.due })}, ${tr("chart.completedLabel", { n: p.completed })}`}
                  onMouseEnter={() => setActive(i)}
                  onMouseLeave={() => setActive(null)}
                  onFocus={() => setActive(i)}
                  onBlur={() => setActive(null)}
                  className="outline-none focus-visible:[&>rect:first-child]:stroke-[#1a5651]"
                >
                  <rect x={cx - slot / 2} y={T} width={slot} height={H - T - B} fill={active === i ? "#eef7f6" : "transparent"} stroke="none" />
                  <rect x={cx - bw - 1} y={y(p.due)} width={bw} height={H - B - y(p.due)} fill="#fff" stroke={DUE} strokeWidth="1.5" />
                  <rect x={cx + 1} y={y(p.completed)} width={bw} height={H - B - y(p.completed)} fill={DONE} />
                  {i % every === 0 && (
                    <text x={cx} y={H - B + 16} textAnchor="middle" fontSize="10.5" fill="#475467">{label(p, granularity)}</text>
                  )}
                </g>
              );
            })}
            <line x1={L} x2={W} y1={H - B} y2={H - B} stroke="#98a2b3" />
          </svg>
          </div>
          {a && (
            <div role="status" className="pointer-events-none absolute right-2 top-2 rounded-lg border border-line bg-white px-3 py-2 text-xs shadow-sm">
              <p className="font-medium">{label(a, granularity)}</p>
              <p>{tr("chart.dueLabel", { n: a.due })}</p>
              <p>{tr("chart.completedLabel", { n: a.completed })}</p>
            </div>
          )}
          <ul className="mt-2 flex flex-wrap gap-4 text-xs text-ink-soft" aria-label={tr("chart.legend")}>
            <li className="flex items-center gap-1.5"><span className="inline-block size-3 border-[1.5px] bg-white" style={{ borderColor: DUE }} />{tr("chart.legendDue")}</li>
            <li className="flex items-center gap-1.5"><span className="inline-block size-3" style={{ background: DONE }} />{tr("chart.legendDone")}</li>
          </ul>
        </div>
      )}
      <details className="text-sm">
        <summary className="cursor-pointer text-brand-700">{tr("chart.viewTable")}</summary>
        <table className="mt-2 w-full text-left text-xs">
          <thead><tr><th scope="col" className="py-1 pr-3">{granularity === "day" ? tr("chart.day") : tr("chart.week")}</th><th scope="col" className="pr-3">{tr("chart.colDue")}</th><th scope="col">{tr("chart.colCompleted")}</th></tr></thead>
          <tbody>
            {points.map((p) => (
              <tr key={p.start} className="border-t border-line"><th scope="row" className="py-1 pr-3 font-normal">{label(p, granularity)}</th><td className="pr-3">{p.due}</td><td>{p.completed}</td></tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}

const pctOf = (r: number | null, na: string) => (r === null ? na : `${Math.round(r * 100)}%`);

/** Two horizontal bars: share of due activities recorded as completed, this period vs the one before. */
export function ComparisonBars({ current, previous, title, description }: { current: PeriodSummary; previous: PeriodSummary; title: string; description: string }) {
  const { t: tr } = useI18n();
  const pct = (r: number | null) => pctOf(r, tr("chart.na"));
  const rows = [
    { name: tr("chart.thisPeriod"), p: current, fill: DONE },
    { name: tr("chart.prevPeriod"), p: previous, fill: "#7a8699" },
  ];
  return (
    <figure className="space-y-3">
      <figcaption>
        <p className="font-medium">{title}</p>
        <p className="text-sm text-ink-soft">{description}</p>
      </figcaption>
      <ul className="space-y-3">
        {rows.map(({ name, p, fill }) => (
          <li key={name} className="text-sm">
            <div className="flex flex-wrap justify-between gap-2">
              <span className="font-medium">{name} <span className="font-normal text-ink-faint">({fmtDate(p.from)} – {fmtDate(p.to)})</span></span>
              <span className="tabular-nums">{p.due === 0 ? tr("chart.noDue") : tr("chart.ofDue", { done: p.completed, due: p.due, rate: pct(p.completion_rate) })}</span>
            </div>
            <div className="mt-1 h-3 rounded-full bg-canvas" role="img" aria-label={`${name}: ${p.due === 0 ? tr("chart.noDueLower") : tr("chart.doneOfDue", { done: p.completed, due: p.due, rate: pct(p.completion_rate) })}`}>
              <div className="h-3 rounded-full" style={{ width: `${(p.completion_rate ?? 0) * 100}%`, background: fill }} />
            </div>
          </li>
        ))}
      </ul>
    </figure>
  );
}

/** Overdue activities by how long they have been overdue. Values are printed, never colour-only. */
export function BandBars({ bands, title, description }: { bands: Record<string, number>; title: string; description: string }) {
  const { t: tr } = useI18n();
  const max = Math.max(1, ...Object.values(bands));
  return (
    <figure className="space-y-3">
      <figcaption>
        <p className="font-medium">{title}</p>
        <p className="text-sm text-ink-soft">{description}</p>
      </figcaption>
      <ul className="space-y-2">
        {Object.entries(bands).map(([k, v]) => (
          <li key={k} className="grid grid-cols-[5.5rem_1fr_2rem] items-center gap-3 text-sm">
            <span className="text-ink-soft">{`band.${k}` in en ? tr(`band.${k}` as Key) : k}</span>
            <span className="h-2.5 rounded-full bg-canvas"><span className="block h-2.5 rounded-full" style={{ width: `${(v / max) * 100}%`, background: "#8a4b00" }} /></span>
            <span className="tabular-nums">{v}</span>
          </li>
        ))}
      </ul>
    </figure>
  );
}
