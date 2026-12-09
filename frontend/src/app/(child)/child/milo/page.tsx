"use client";

import Link from "next/link";
import { useState } from "react";
import { ApiError, api, errorMessage } from "@/lib/api";
import { Alert, Loading, useAsync } from "@/components/ui";
import { useI18n } from "@/lib/i18n";
import type { MiloReply } from "@/lib/types";

type Msg = { from: "milo" | "me"; text: string; action?: MiloReply["action"]; taskId?: number | null };
const CHIPS = [
  ["what_now", "milo.whatNow"],
  ["schedule", "milo.schedule"],
  ["steps", "milo.explain"],
  ["choose", "milo.choose"],
  ["encourage", "milo.encourage"],
  ["help", "milo.adult"],
] as const;

export default function MiloPage() {
  const { t } = useI18n();
  const info = useAsync(() => api<{ enabled: boolean; disclosure: string }>("/child/milo"), []);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  if (info.loading && !info.data) return <Loading />;
  if (info.error || !info.data) return <Alert>{t("child.loadError")}</Alert>;
  if (!info.data.enabled) return <Alert tone="info">{t("milo.off")}</Alert>;

  async function say(body: { intent?: string; message?: string }, shown: string) {
    setBusy(true);
    setErr(null);
    // The child's own words are shown on screen only; they are not stored by the app (see docs/AI_SAFETY.md).
    setMsgs((m) => [...m, { from: "me", text: shown }]);
    try {
      const r = await api<MiloReply>("/child/milo", { method: "POST", body });
      setMsgs((m) => [...m, { from: "milo", text: r.text, action: r.action, taskId: r.task_id }]);
    } catch (e) {
      setErr(e instanceof ApiError && e.status === 403 ? t("milo.off") : t("milo.error") + " " + errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-extrabold text-brand-900">💬 {t("milo.title")}</h1>
      <p className="rounded-2xl bg-info-bg p-4 text-sm font-medium text-info-fg">{info.data.disclosure}</p>
      <ul className="space-y-3" aria-live="polite" aria-label={t("milo.title")}>
        <li className="max-w-[85%] rounded-2xl rounded-tl-sm bg-white p-4 text-lg">{t("milo.intro")}</li>
        {msgs.map((m, i) => (
          <li key={i} className={m.from === "me" ? "ml-auto max-w-[85%] rounded-2xl rounded-tr-sm bg-brand-700 p-4 text-lg text-white" : "max-w-[85%] rounded-2xl rounded-tl-sm bg-white p-4 text-lg"}>
            {m.from === "me" && <span className="sr-only">{t("milo.you")}: </span>}
            {m.text}
            {m.action === "open_task" && m.taskId && (
              <Link href={`/child/tasks/${m.taskId}`} className="mt-3 flex min-h-12 items-center justify-center rounded-xl bg-brand-700 px-4 font-bold text-white">
                {t("milo.openTask")}
              </Link>
            )}
            {m.action === "offer_help" && <p className="mt-2 text-sm font-semibold text-[#9a3412]">🙋 {t("child.help.button")} ↓</p>}
          </li>
        ))}
      </ul>
      {err && <Alert>{err}</Alert>}
      <div className="flex flex-wrap gap-2">
        {CHIPS.map(([intent, key]) => (
          <button key={intent} type="button" disabled={busy} onClick={() => say({ intent }, t(key))} className="min-h-12 rounded-full bg-white px-4 text-base font-semibold text-brand-800 ring-2 ring-brand-200 hover:bg-brand-50">
            {t(key)}
          </button>
        ))}
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const v = text.trim();
          if (!v) return;
          setText("");
          void say({ message: v }, v);
        }}
        className="flex gap-2"
      >
        <label className="flex-1">
          <span className="sr-only">{t("milo.placeholder")}</span>
          <input value={text} maxLength={200} onChange={(e) => setText(e.target.value)} placeholder={t("milo.placeholder")} className="min-h-14 w-full rounded-2xl border-2 border-brand-200 bg-white px-4 text-lg" />
        </label>
        <button type="submit" disabled={busy || !text.trim()} className="min-h-14 rounded-2xl bg-brand-700 px-5 text-lg font-bold text-white disabled:opacity-50">
          {t("milo.send")}
        </button>
      </form>
    </div>
  );
}
