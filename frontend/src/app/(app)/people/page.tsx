"use client";

import { useState } from "react";
import { RoleGate } from "@/components/AppShell";
import { AsyncBoundary, Badge, Button, ModalForm, PageHeader, SelectField, TextField, useAsync } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import type { Key } from "@/locales/en";
import type { UserOut } from "@/lib/types";

export default function PeoplePage() {
  return (
    <RoleGate roles={["admin"]}>
      <PeopleInner />
    </RoleGate>
  );
}

function PeopleInner() {
  const { me } = useAuth();
  const { t } = useI18n();
  const { data, error, loading, reload } = useAsync(() => api<UserOut[]>("/users"), []);
  const [creating, setCreating] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function toggle(u: UserOut) {
    setErr(null);
    try {
      await api(`/users/${u.id}`, { method: "PATCH", body: { is_active: !u.is_active } });
      void reload();
    } catch (e) {
      setErr(errorMessage(e));
    }
  }

  return (
    <>
      <PageHeader title={t("people.title")} subtitle={t("people.subtitle")}
        actions={<Button onClick={() => setCreating(true)}>{t("people.add")}</Button>} />
      {err && <p role="alert" className="mb-3 text-sm text-bad-fg">{err}</p>}
      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        <div className="relative overflow-x-auto rounded-xl border border-line bg-surface">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-ink-faint">
              <tr>
                <th scope="col" className="px-4 py-3">{t("people.name")}</th>
                <th scope="col" className="px-4 py-3">{t("people.email")}</th>
                <th scope="col" className="px-4 py-3">{t("people.role")}</th>
                <th scope="col" className="px-4 py-3">{t("people.status")}</th>
                <th scope="col" className="px-4 py-3"><span className="sr-only">{t("people.actions")}</span></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data?.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-3 font-medium">{u.full_name}</td>
                  <td className="px-4 py-3 text-ink-soft">{u.email}</td>
                  <td className="px-4 py-3">{t(`role.${u.role}` as Key)}</td>
                  <td className="px-4 py-3"><Badge tone={u.is_active ? "ok" : "neutral"}>{u.is_active ? t("people.active") : t("people.deactivated")}</Badge></td>
                  <td className="px-4 py-3 text-right">
                    {u.id !== me?.user.id && (
                      <Button variant="ghost" onClick={() => toggle(u)} aria-label={t(u.is_active ? "people.deactivateName" : "people.reactivateName", { name: u.full_name })}>
                        {u.is_active ? t("people.deactivate") : t("people.reactivate")}
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </AsyncBoundary>
      {creating && <NewUser onClose={() => setCreating(false)} onDone={reload} />}
    </>
  );
}

function NewUser({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const { t } = useI18n();
  const [f, setF] = useState({ full_name: "", email: "", role: "parent", password: "" });
  return (
    <ModalForm title={t("people.newTitle")} submitLabel={t("people.create")} onClose={onClose}
      onSubmit={async () => { await api("/users", { method: "POST", body: f }); onDone(); }}>
      <TextField label={t("people.fullName")} required value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} />
      <TextField label={t("people.email")} type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
      <SelectField label={t("people.role")} value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}
        options={[{ value: "parent", label: t("role.parent") }, { value: "specialist", label: t("role.specialist") }]} />
      <TextField label={t("people.tempPassword")} type="password" required minLength={10} autoComplete="new-password" value={f.password}
        onChange={(e) => setF({ ...f, password: e.target.value })} hint={t("people.passwordHint")} />
    </ModalForm>
  );
}
