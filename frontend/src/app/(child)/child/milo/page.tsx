"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { Alert, Loading, useAsync } from "@/components/ui";
import { HelpDialog } from "@/components/child/ChildShell";
import { useI18n } from "@/lib/i18n";
import type { MiloReply } from "@/lib/types";

type Msg =
  | { kind: "me"; text: string }
  | { kind: "milo"; text: string; source: MiloReply["source"]; action?: MiloReply["action"]; taskId?: number | null }
  | { kind: "system"; text: string; retry?: boolean };

type Body = { intent?: string; message?: string; history?: { role: "user" | "milo"; text: string }[] };

// Buttons answered by the app itself (no AI): schedule facts must never be made up.
const BUTTONS = [
  ["what_now", "milo.whatNow"],
  ["schedule", "milo.schedule"],
  ["steps", "milo.explain"],
  ["choose", "milo.choose"],
  ["encourage", "milo.encourage"],
] as const;
// Short prompts sent as ordinary messages (answered by the AI when it is on).
const PROMPTS = ["milo.p.riddle", "milo.p.fact", "milo.p.game", "milo.p.hello"] as const;

export default function MiloPage() {
  const { t } = useI18n();
  const info = useAsync(() => api<{ enabled: boolean; disclosure: string; ai_available: boolean }>("/child/milo"), []);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [locked, setLocked] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const pending = useRef<Body | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [msgs, busy]);

  if (info.loading && !info.data) return <Loading />;
  if (info.error || !info.data) return <Alert>{t("child.loadError")}</Alert>;
  if (!info.data.enabled) return <Alert tone="info">{t("milo.off")}</Alert>;
  const ai = info.data.ai_available;

  function historyNow(): Body["history"] {
    return msgs
      .filter((m): m is Extract<Msg, { kind: "me" | "milo" }> => m.kind === "me" || m.kind === "milo")
      .slice(-6)
      .map((m) => ({ role: m.kind === "me" ? "user" : "milo", text: m.text.slice(0, 400) }));
  }

  async function run(body: Body) {
    setBusy(true);
    pending.current = body;
    try {
      const r = await api<MiloReply>("/child/milo", { method: "POST", body });
      pending.current = null;
      setMsgs((m) => [...m, { kind: "milo", text: r.text, source: r.source, action: r.action, taskId: r.task_id }]);
      // After a safety reply the chat is paused: a grown-up is the next step, not more chatting.
      if (r.source === "safety" && r.action === "offer_help") {
        setLocked(true);
        setMsgs((m) => [...m, { kind: "system", text: t("milo.locked") }]);
      }
    } catch (e) {
      let note = t("milo.error");
      if (e instanceof ApiError && e.status === 403) note = t("milo.off");
      else if (e instanceof ApiError && e.status === 429) note = t("milo.rest");
      setMsgs((m) => [...m, { kind: "system", text: note, retry: !(e instanceof ApiError && e.status === 403) }]);
    } finally {
      setBusy(false);
    }
  }

  function say(shown: string, body: Body) {
    // What the child writes appears on screen only; the app does not keep it (see docs/AI_SAFETY.md).
    const history = body.message !== undefined ? historyNow() : undefined;
    setMsgs((m) => [...m, { kind: "me", text: shown }]);
    void run(history ? { ...body, history } : body);
  }

  function retry() {
    const body = pending.current;
    if (!body) return;
    setMsgs((m) => m.filter((x, i) => !(x.kind === "system" && x.retry && i === m.length - 1)));
    void run(body);
  }

  function stop() {
    pending.current = null;
    setLocked(false);
    setText("");
    setMsgs([{ kind: "system", text: t("milo.stopped") }]);
  }

  const disabled = busy || locked;
  const bubble = "max-w-[88%] rounded-2xl p-4 text-lg";
  return (
    <div className="space-y-4 pb-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-3xl font-extrabold text-brand-900">💬 {t("milo.title")}</h1>
        <span className="rounded-full bg-brand-100 px-3 py-1 text-sm font-bold text-brand-900" data-testid="ai-badge">
          🤖 {t("milo.aiBadge")}
        </span>
      </div>
      <p className="rounded-2xl bg-info-bg p-4 text-sm font-medium text-info-fg">{info.data.disclosure}</p>
      <p className="text-base font-medium text-brand-900">{t("milo.aiExplain")}</p>
      {!ai && (
        <p role="note" className="rounded-2xl bg-warn-bg p-3 text-sm font-semibold text-warn-fg">
          {t("milo.aiOff")}
        </p>
      )}

      <ul className="space-y-3" aria-live="polite" aria-label={t("milo.title")}>
        <li className={`${bubble} rounded-tl-sm bg-white`}>
          <span className="mb-1 block text-xs font-bold uppercase tracking-wide text-brand-700">{t("milo.milo")}</span>
          {t("milo.intro")}
        </li>
        {msgs.map((m, i) => {
          if (m.kind === "me")
            return (
              <li key={i} className={`${bubble} ml-auto rounded-tr-sm bg-brand-700 text-white`}>
                <span className="sr-only">{t("milo.you")}: </span>
                {m.text}
              </li>
            );
          if (m.kind === "system")
            return (
              <li key={i} role="status" className="mx-auto max-w-[95%] rounded-2xl border-2 border-dashed border-brand-200 bg-brand-50 p-3 text-center text-base font-semibold text-brand-900">
                <span className="sr-only">{t("milo.system")}: </span>
                {m.text}
                {m.retry && (
                  <button type="button" onClick={retry} disabled={busy} className="mt-2 block min-h-12 w-full rounded-xl bg-brand-700 px-4 font-bold text-white disabled:opacity-50">
                    ↻ {t("milo.retry")}
                  </button>
                )}
              </li>
            );
          const safety = m.source === "safety";
          return (
            <li key={i} className={`${bubble} rounded-tl-sm ${safety ? "border-2 border-[#fdba74] bg-[#fff7ed]" : "bg-white"}`}>
              <span className="mb-1 block text-xs font-bold uppercase tracking-wide text-brand-700">
                {t("milo.milo")} · {m.source === "ai" ? `🤖 ${t("milo.label.ai")}` : safety ? `🛟 ${t("milo.label.safety")}` : t("milo.label.rules")}
              </span>
              {m.text}
              {m.action === "open_task" && m.taskId && (
                <Link href={`/child/tasks/${m.taskId}`} className="mt-3 flex min-h-12 items-center justify-center rounded-xl bg-brand-700 px-4 font-bold text-white">
                  {t("milo.openTask")}
                </Link>
              )}
              {m.action === "offer_help" && (
                <button type="button" onClick={() => setHelpOpen(true)} className="mt-3 flex min-h-12 w-full items-center justify-center rounded-xl bg-[#c2410c] px-4 font-bold text-white">
                  🙋 {t("milo.askAdult")}
                </button>
              )}
            </li>
          );
        })}
        {busy && (
          <li className={`${bubble} rounded-tl-sm bg-white text-brand-700`} role="status">
            <span className="animate-pulse">{t("milo.thinking")}</span>
          </li>
        )}
      </ul>
      <div ref={endRef} />

      {locked ? (
        <div className="space-y-2">
          <button type="button" onClick={() => setHelpOpen(true)} className="min-h-14 w-full rounded-2xl bg-[#c2410c] px-4 text-lg font-bold text-white">
            🙋 {t("milo.askAdult")}
          </button>
          <button type="button" onClick={stop} className="min-h-12 w-full rounded-2xl bg-white px-4 text-base font-bold text-brand-800 ring-2 ring-brand-200">
            {t("milo.startAgain")}
          </button>
        </div>
      ) : (
        <>
          <div>
            <p className="mb-2 text-sm font-bold text-brand-800">{t("milo.prompts")}</p>
            <div className="flex flex-wrap gap-2">
              {BUTTONS.map(([intent, key]) => (
                <button key={intent} type="button" disabled={disabled} onClick={() => say(t(key), { intent })} className="min-h-12 rounded-full bg-white px-4 text-base font-semibold text-brand-800 ring-2 ring-brand-200 hover:bg-brand-50 disabled:opacity-50">
                  {t(key)}
                </button>
              ))}
              {PROMPTS.map((key) => (
                <button key={key} type="button" disabled={disabled} onClick={() => say(t(key), { message: t(key) })} className="min-h-12 rounded-full bg-white px-4 text-base font-semibold text-brand-800 ring-2 ring-brand-200 hover:bg-brand-50 disabled:opacity-50">
                  {t(key)}
                </button>
              ))}
            </div>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const v = text.trim();
              if (!v || disabled) return;
              setText("");
              say(v, { message: v });
            }}
            className="flex gap-2"
          >
            <label className="min-w-0 flex-1">
              <span className="sr-only">{t("milo.placeholder")}</span>
              <input value={text} maxLength={200} disabled={disabled} onChange={(e) => setText(e.target.value)} placeholder={t("milo.placeholder")} className="min-h-14 w-full rounded-2xl border-2 border-brand-200 bg-white px-4 text-lg disabled:opacity-60" />
            </label>
            <button type="submit" disabled={disabled || !text.trim()} className="min-h-14 rounded-2xl bg-brand-700 px-5 text-lg font-bold text-white disabled:opacity-50">
              {t("milo.send")}
            </button>
          </form>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={() => setHelpOpen(true)} className="min-h-12 flex-1 rounded-2xl bg-[#c2410c] px-4 text-base font-bold text-white">
              🙋 {t("milo.askAdult")}
            </button>
            <button type="button" onClick={stop} className="min-h-12 flex-1 rounded-2xl bg-white px-4 text-base font-bold text-brand-800 ring-2 ring-brand-200">
              ⏹ {t("milo.stop")}
            </button>
          </div>
        </>
      )}
      {helpOpen && <HelpDialog onClose={() => setHelpOpen(false)} />}
    </div>
  );
}
