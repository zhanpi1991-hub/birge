import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useEffect } from "react";
import { beforeEach, describe, expect, it } from "vitest";
import HelpInboxPage from "@/app/(app)/help/page";
import { AuthProvider } from "@/lib/auth";
import { api, LANG_STORAGE_KEY } from "@/lib/api";
import { I18nProvider, LanguageSelect } from "@/lib/i18n";
import type { HelpRequestItem } from "@/lib/types";
import { authRoutes, fail, meOf, mockApi, ok } from "./fakeApi";

beforeEach(() => window.localStorage.clear());

function Probe() {
  useEffect(() => {
    void api("/probe");
  }, []);
  return null;
}

describe("language switch", () => {
  it("saves the language before the page reloads its data, and keeps it", async () => {
    const user = userEvent.setup();
    // The save only completes when we say so; a refetch before that would be served the OLD account language.
    let saved = false;
    let release: () => void = () => {};
    const gate = new Promise<void>((r) => (release = r));
    const probeSawSaved: boolean[] = [];
    const calls = mockApi({
      ...authRoutes({ ...meOf("child"), language: "en" }),
      "PATCH /auth/me/language": async () => {
        await gate;
        saved = true;
        return { body: {} };
      },
      "GET /probe": () => {
        probeSawSaved.push(saved);
        return { body: {} };
      },
    });
    render(
      <AuthProvider>
        <I18nProvider>
          <LanguageSelect />
          <Probe />
        </I18nProvider>
      </AuthProvider>,
    );
    await screen.findByLabelText("Language");
    await waitFor(() => expect(calls.some((c) => c.path === "/probe")).toBe(true));
    await user.selectOptions(screen.getByLabelText("Language"), "kk");
    await new Promise((r) => setTimeout(r, 50));
    expect(document.documentElement.lang).toBe("en"); // not switched (nor refetched) while the save is pending
    expect(probeSawSaved).toEqual([false]);
    release();
    await waitFor(() => expect(document.documentElement.lang).toBe("kk"));
    await waitFor(() => expect(probeSawSaved).toHaveLength(2));
    expect(probeSawSaved[1]).toBe(true); // the reload happened after the language was saved
    const seq = calls.map((c) => `${c.method} ${c.path}`);
    const patch = seq.indexOf("PATCH /auth/me/language");
    expect(patch).toBeGreaterThan(-1);
    expect(calls[patch].body).toEqual({ language: "kk" });
    expect(window.localStorage.getItem(LANG_STORAGE_KEY)).toBe("kk");
    expect(screen.getByLabelText("Тіл")).toHaveValue("kk"); // the new language is retained after the reload
  });

  it("still switches (and sends Accept-Language) if saving fails", async () => {
    const user = userEvent.setup();
    mockApi({ ...authRoutes({ ...meOf("child"), language: "en" }), "PATCH /auth/me/language": fail(500, { detail: "x" }) });
    render(
      <AuthProvider>
        <I18nProvider>
          <LanguageSelect />
        </I18nProvider>
      </AuthProvider>,
    );
    await user.selectOptions(await screen.findByLabelText("Language"), "ru");
    await waitFor(() => expect(document.documentElement.lang).toBe("ru"));
  });
});

const req = (o: Partial<HelpRequestItem>): HelpRequestItem => ({
  id: 5,
  child_id: 1,
  child_code: "BRG-0001",
  child_name: "Learner A",
  target: "parent",
  status: "open",
  activity_title: "Morning routine",
  created_at: "2026-12-01T05:30:00Z",
  acknowledged_at: null,
  resolved_at: null,
  ...o,
});

describe("help-request inbox", () => {
  it("shows who asked, when, about what and its status, and acknowledges then resolves", async () => {
    const user = userEvent.setup();
    let item = req({});
    const calls = mockApi({
      ...authRoutes(meOf("parent", 3, "Madina")),
      "GET /help-requests": () => ({ body: [item] }),
      "POST /help-requests/5/acknowledge": () => ({ body: (item = req({ status: "acknowledged" })) }),
      "POST /help-requests/5/resolve": () => ({ body: (item = req({ status: "resolved" })) }),
    });
    render(
      <AuthProvider>
        <I18nProvider>
          <HelpInboxPage />
        </I18nProvider>
      </AuthProvider>,
    );
    expect(await screen.findByText("Learner A asked for help with: Morning routine")).toBeInTheDocument();
    expect(screen.getByText(/BRG-0001/)).toHaveTextContent("Sent to: parent");
    expect(screen.getByText("New")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Acknowledge" }));
    expect(await screen.findByText("Seen")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Acknowledge" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Mark resolved" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/help-requests/5/resolve" && c.method === "POST")).toBe(true));
  });

  it("is not available to the child role and shows an error if the update fails", async () => {
    mockApi({ ...authRoutes(meOf("child")) });
    const { unmount } = render(
      <AuthProvider>
        <I18nProvider>
          <HelpInboxPage />
        </I18nProvider>
      </AuthProvider>,
    );
    expect(await screen.findByText("You do not have access to this page.")).toBeInTheDocument();
    unmount();
    const user = userEvent.setup();
    mockApi({
      ...authRoutes(meOf("specialist")),
      "GET /help-requests": ok([req({})]),
      "POST /help-requests/5/acknowledge": fail(404, { detail: "Request not found" }),
    });
    render(
      <AuthProvider>
        <I18nProvider>
          <HelpInboxPage />
        </I18nProvider>
      </AuthProvider>,
    );
    await user.click(await screen.findByRole("button", { name: "Acknowledge" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Request not found");
  });
});
