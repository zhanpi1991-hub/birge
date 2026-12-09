import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import MiloPage from "@/app/(child)/child/milo/page";
import { LANG_STORAGE_KEY } from "@/lib/api";
import { AuthProvider } from "@/lib/auth";
import { I18nProvider } from "@/lib/i18n";
import type { MiloReply } from "@/lib/types";
import { en } from "@/locales/en";
import { kk } from "@/locales/kk";
import { ru } from "@/locales/ru";
import { authRoutes, fail, meOf, mockApi, ok } from "./fakeApi";

const reply = (over: Partial<MiloReply> = {}): MiloReply => ({
  intent: "ai_chat",
  text: "Here is a riddle: what has hands but cannot clap?",
  action: null,
  task_id: null,
  safety: false,
  disclosure: "Milo is a computer helper that uses AI.",
  source: "ai",
  ai_available: true,
  ...over,
});
const info = (over = {}) => ({ enabled: true, disclosure: "Milo is a computer helper that uses AI.", ai_available: true, ...over });
const wrap = () =>
  render(
    <AuthProvider>
      <I18nProvider>
        <MiloPage />
      </I18nProvider>
    </AuthProvider>,
  );
const base = (extra = {}, i = info()) => ({ ...authRoutes(meOf("child")), "GET /child/milo": ok(i), ...extra });

beforeEach(() => window.localStorage.clear());

describe("Milo chat", () => {
  it("says it is an AI, labels AI answers, and keeps the grown-up and stop controls visible", async () => {
    const user = userEvent.setup();
    const calls = mockApi(base({ "POST /child/milo": ok(reply()) }));
    wrap();
    expect(await screen.findByTestId("ai-badge")).toHaveTextContent("AI helper");
    expect(screen.getByText(en["milo.aiExplain"])).toBeInTheDocument();
    expect(screen.queryByText(en["milo.aiOff"])).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Ask a grown-up/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Stop chatting/ })).toBeInTheDocument();
    await user.type(screen.getByLabelText(en["milo.placeholder"]), "Tell me a riddle");
    await user.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText(/what has hands/)).toBeInTheDocument();
    expect(screen.getByText(/AI answer/)).toBeInTheDocument();
    const post = calls.find((c) => c.method === "POST");
    expect(post?.body).toEqual({ message: "Tell me a riddle", history: [] });
  });

  it("shows a loading state while Milo is thinking and disables sending", async () => {
    const user = userEvent.setup();
    let release: (v: unknown) => void = () => {};
    const gate = new Promise((r) => (release = r));
    mockApi(base({ "POST /child/milo": async () => (await gate, { body: reply({ text: "Done thinking" }) }) }));
    wrap();
    await user.click(await screen.findByRole("button", { name: en["milo.p.fact"] }));
    expect(await screen.findByText(en["milo.thinking"])).toBeInTheDocument();
    expect(screen.getByRole("button", { name: en["milo.p.riddle"] })).toBeDisabled();
    release(null);
    expect(await screen.findByText("Done thinking")).toBeInTheDocument();
    expect(screen.queryByText(en["milo.thinking"])).not.toBeInTheDocument();
  });

  it("labels built-in answers as not AI and warns when the AI is off", async () => {
    const user = userEvent.setup();
    mockApi(base({ "POST /child/milo": ok(reply({ intent: "unknown", text: "I can help with your day.", source: "rules", ai_available: false })) }, info({ ai_available: false })));
    wrap();
    expect(await screen.findByText(en["milo.aiOff"])).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: en["milo.p.riddle"] }));
    expect(await screen.findByText(/Built-in answer \(not AI\)/)).toBeInTheDocument();
    expect(screen.queryByText(/AI answer/)).not.toBeInTheDocument();
  });

  it("pauses the chat after a safety reply and offers a grown-up instead of more chatting", async () => {
    const user = userEvent.setup();
    mockApi(
      base({
        "POST /child/milo": ok(reply({ intent: "sensitive", text: "Please tell a grown-up you trust.", action: "offer_help", safety: true, source: "safety" })),
        "POST /child/help": ({ body }: { body: unknown }) => ({ status: 201, body: { id: 1, target: (body as { target: string }).target, status: "open", activity_title: null, created_at: "2026-12-09T10:00:00Z", acknowledged_at: null } }),
      }),
    );
    wrap();
    await user.type(await screen.findByLabelText(en["milo.placeholder"]), "I feel bad");
    await user.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText(/Safety message/)).toBeInTheDocument();
    expect(screen.getByText(en["milo.locked"])).toBeInTheDocument();
    expect(screen.queryByLabelText(en["milo.placeholder"])).not.toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: /Ask a grown-up/ })[0]);
    expect(await screen.findByText(en["child.help.title"])).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /parent/i }));
    expect(await screen.findByText(en["child.help.sent"])).toBeInTheDocument();
  });

  it("offers a retry after a failure and resends the same message once", async () => {
    const user = userEvent.setup();
    let n = 0;
    const calls = mockApi(
      base({
        "POST /child/milo": () => (++n === 1 ? { status: 502, body: null } : { body: reply({ text: "Second time works" }) }),
      }),
    );
    wrap();
    await user.type(await screen.findByLabelText(en["milo.placeholder"]), "Hello Milo");
    await user.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText(en["milo.error"])).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Try again/ }));
    expect(await screen.findByText("Second time works")).toBeInTheDocument();
    expect(screen.getAllByText("Hello Milo")).toHaveLength(1); // not duplicated
    expect(calls.filter((c) => c.method === "POST").map((c) => c.body)).toEqual([
      { message: "Hello Milo", history: [] },
      { message: "Hello Milo", history: [] },
    ]);
  });

  it("shows a friendly rest message for rate limiting", async () => {
    const user = userEvent.setup();
    mockApi(base({ "POST /child/milo": fail(429, { detail: "Milo needs a rest" }) }));
    wrap();
    await user.click(await screen.findByRole("button", { name: en["milo.p.fact"] }));
    expect(await screen.findByText(en["milo.rest"])).toBeInTheDocument();
  });

  it("sends only the last turns as context, never system messages, and stop clears everything", async () => {
    const user = userEvent.setup();
    const calls = mockApi(base({ "POST /child/milo": ok(reply({ text: "Reply one" })) }));
    wrap();
    const box = await screen.findByLabelText(en["milo.placeholder"]);
    await user.type(box, "first");
    await user.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Reply one");
    await user.type(screen.getByLabelText(en["milo.placeholder"]), "second");
    await user.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() => expect(calls.filter((c) => c.method === "POST")).toHaveLength(2));
    expect(calls.filter((c) => c.method === "POST")[1].body).toEqual({
      message: "second",
      history: [
        { role: "user", text: "first" },
        { role: "milo", text: "Reply one" },
      ],
    });
    await user.click(screen.getByRole("button", { name: /Stop chatting/ }));
    expect(screen.getByText(en["milo.stopped"])).toBeInTheDocument();
    expect(screen.queryByText("first")).not.toBeInTheDocument();
    expect(screen.queryByText("Reply one")).not.toBeInTheDocument();
  });

  it("buttons that read the schedule send an intent only and no history", async () => {
    const user = userEvent.setup();
    const calls = mockApi(base({ "POST /child/milo": ok(reply({ intent: "schedule", text: "Today you have 2 things.", source: "rules" })) }));
    wrap();
    await user.click(await screen.findByRole("button", { name: en["milo.schedule"] }));
    await screen.findByText("Today you have 2 things.");
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({ intent: "schedule" });
  });

  it("does not write the conversation to browser storage", async () => {
    const user = userEvent.setup();
    mockApi(base({ "POST /child/milo": ok(reply({ text: "Pelican reply" })) }));
    wrap();
    await user.type(await screen.findByLabelText(en["milo.placeholder"]), "zebra secret");
    await user.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Pelican reply");
    expect(JSON.stringify({ ...window.localStorage, ...window.sessionStorage })).not.toMatch(/zebra|Pelican/);
    expect(document.cookie).not.toMatch(/zebra|Pelican/);
  });

  it("explains that Milo is switched off without consent", async () => {
    mockApi(base({}, info({ enabled: false })));
    wrap();
    expect(await screen.findByText(en["milo.off"])).toBeInTheDocument();
    expect(screen.queryByLabelText(en["milo.placeholder"])).not.toBeInTheDocument();
  });
});

describe.each([
  ["ru", ru],
  ["kk", kk],
] as const)("Milo chat in %s", (lang, d) => {
  it("shows the AI notice, labels and controls in the child's language", async () => {
    window.localStorage.setItem(LANG_STORAGE_KEY, lang);
    const user = userEvent.setup();
    mockApi(base({ "POST /child/milo": ok(reply({ text: "Вот загадка" })) }, info({ ai_available: false })));
    wrap();
    expect(await screen.findByTestId("ai-badge")).toHaveTextContent(d["milo.aiBadge"]);
    expect(screen.getByText(d["milo.aiExplain"])).toBeInTheDocument();
    expect(screen.getByText(d["milo.aiOff"])).toBeInTheDocument();
    expect(screen.getByRole("button", { name: new RegExp(d["milo.askAdult"]) })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: new RegExp(d["milo.stop"]) })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: d["milo.p.riddle"] }));
    const list = await screen.findByRole("list", { name: d["milo.title"] });
    expect(within(list).getByText(new RegExp(d["milo.label.ai"]))).toBeInTheDocument();
    for (const key of ["milo.aiBadge", "milo.aiExplain", "milo.aiOff", "milo.stop", "milo.askAdult", "milo.p.riddle", "milo.thinking", "milo.locked"] as const) {
      expect(d[key], key).not.toBe(en[key]);
    }
  });
});
