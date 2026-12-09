"use client";

import Link from "next/link";
import { RoleGate } from "@/components/AppShell";
import { AsyncBoundary, Badge, Card, EmptyState, PageHeader, StatTile, useAsync } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { en, type Key } from "@/locales/en";
import { fmtDate, fmtDateTime, pct } from "@/lib/format";
import type { Dashboard } from "@/lib/types";

export default function DashboardPage() {
  return (
    <RoleGate roles={["admin", "specialist"]}>
      <DashboardInner />
    </RoleGate>
  );
}

function DashboardInner() {
  const { me } = useAuth();
  const { t } = useI18n();
  const { data, error, loading, reload } = useAsync(() => api<Dashboard>("/dashboard"), []);
  const org = data?.scope === "organization";
  return (
    <>
      <PageHeader
        title={org ? t("dash.titleOrg") : t("dash.titleMine")}
        subtitle={data ? t("dash.asOf", { date: fmtDate(data.as_of) }) : undefined}
      />
      <AsyncBoundary loading={loading} error={error} onRetry={reload}>
        {data && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-3 xl:grid-cols-6">
              <StatTile label={t("dash.activeCases")} value={data.active_cases} />
              <StatTile label={org ? t("dash.activeSpecialists") : t("dash.specialistsMine")} value={data.active_specialists} />
              <StatTile label={t("dash.activePlans")} value={data.active_plans} />
              <StatTile label={t("dash.pending")} value={data.pending_activities} />
              <StatTile label={t("dash.overdue")} value={data.overdue_activities} tone={data.overdue_activities ? "bad" : undefined} />
              <StatTile label={t("dash.completionRate")} value={pct(data.completion_rate)} hint={t("dash.activePlansHint")} />
            </div>
            <div className="grid gap-6 lg:grid-cols-2">
              <Card title={t("dash.review")} action={<Badge tone={data.cases_requiring_review.length ? "warn" : "ok"}>{data.cases_requiring_review.length}</Badge>}>
                {data.cases_requiring_review.length === 0 ? (
                  <EmptyState title={t("dash.reviewEmpty")} hint={t("dash.reviewEmptyHint")} />
                ) : (
                  <ul className="divide-y divide-line">
                    {data.cases_requiring_review.map((c) => (
                      <li key={c.child_id} className="py-3 first:pt-0 last:pb-0">
                        <Link href={`/cases/${c.child_id}`} className="font-medium text-brand-700 hover:underline">
                          {c.case_code} · {c.display_name}
                        </Link>
                        <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-ink-soft">
                          {c.reasons.map((r, i) => (
                            <li key={i}>{r}</li>
                          ))}
                        </ul>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
              <Card title={t("dash.recent")}>
                {data.recent_activity.length === 0 ? (
                  <EmptyState title={t("dash.recentEmpty")} />
                ) : (
                  <ul className="divide-y divide-line">
                    {data.recent_activity.map((e, i) => (
                      <li key={i} className="flex items-start justify-between gap-3 py-2.5 first:pt-0 last:pb-0">
                        <div>
                          <p className="text-sm">{e.text}</p>
                          <p className="text-xs text-ink-faint">
                            {e.case_code} · {fmtDateTime(e.at)}
                          </p>
                        </div>
                        <Badge>{`dash.type.${e.type}` in en ? t(`dash.type.${e.type}` as Key) : e.type}</Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </div>
            <p className="text-xs text-ink-faint">
              {me?.role === "specialist" ? t("dash.scopeMine") : t("dash.scopeOrg")} {t("dash.rateNote")}
            </p>
          </div>
        )}
      </AsyncBoundary>
    </>
  );
}
