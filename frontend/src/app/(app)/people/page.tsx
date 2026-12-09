"use client";

import { useState } from "react";
import { RoleGate } from "@/components/AppShell";
import { AsyncBoundary, Badge, Button, ModalForm, PageHeader, SelectField, TextField, useAsync } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { UserOut } from "@/lib/types";

const ROLE_LABEL = { admin: "Administrator", specialist: "Specialist", parent: "Parent",
  child: "Child" };

export default function PeoplePage() {
  return (
    <RoleGate roles={["admin"]}>
      <PeopleInner />
    </RoleGate>
  );
}

function PeopleInner() {
  const { me } = useAuth();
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
      <PageHeader title="People" subtitle="Users in your organization. Link parents and specialists to cases from the case page."
        actions={<Button onClick={() => setCreating(true)}>Add user</Button>} />
      {err && <p role="alert" className="mb-3 text-sm text-bad-fg">{err}</p>}
      <AsyncBoundary loading={loading && !data} error={error} onRetry={reload}>
        <div className="overflow-x-auto rounded-xl border border-line bg-surface">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-canvas text-xs uppercase tracking-wide text-ink-faint">
              <tr>
                <th scope="col" className="px-4 py-3">Name</th>
                <th scope="col" className="px-4 py-3">Email</th>
                <th scope="col" className="px-4 py-3">Role</th>
                <th scope="col" className="px-4 py-3">Status</th>
                <th scope="col" className="px-4 py-3"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data?.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-3 font-medium">{u.full_name}</td>
                  <td className="px-4 py-3 text-ink-soft">{u.email}</td>
                  <td className="px-4 py-3">{ROLE_LABEL[u.role]}</td>
                  <td className="px-4 py-3"><Badge tone={u.is_active ? "ok" : "neutral"}>{u.is_active ? "Active" : "Deactivated"}</Badge></td>
                  <td className="px-4 py-3 text-right">
                    {u.id !== me?.user.id && (
                      <Button variant="ghost" onClick={() => toggle(u)} aria-label={`${u.is_active ? "Deactivate" : "Reactivate"} ${u.full_name}`}>
                        {u.is_active ? "Deactivate" : "Reactivate"}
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
  const [f, setF] = useState({ full_name: "", email: "", role: "parent", password: "" });
  return (
    <ModalForm title="Add user" submitLabel="Create user" onClose={onClose}
      onSubmit={async () => { await api("/users", { method: "POST", body: f }); onDone(); }}>
      <TextField label="Full name" required value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} />
      <TextField label="Email" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
      <SelectField label="Role" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}
        options={[{ value: "parent", label: "Parent" }, { value: "specialist", label: "Specialist" }]} />
      <TextField label="Temporary password" type="password" required minLength={10} autoComplete="new-password" value={f.password}
        onChange={(e) => setF({ ...f, password: e.target.value })} hint="At least 10 characters. Share it securely and ask the user to keep it private." />
    </ModalForm>
  );
}
