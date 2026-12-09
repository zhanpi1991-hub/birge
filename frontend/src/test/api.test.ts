import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, api, errorMessage } from "@/lib/api";

function respond(status: number, body: string, contentType = "text/plain") {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(body, { status, headers: { "Content-Type": contentType } })),
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("api error handling", () => {
  it("shows a friendly message when the proxy answers with a non-JSON 5xx (API down)", async () => {
    respond(500, "Internal Server Error");
    const err = await api("/children").catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(errorMessage(err)).toMatch(/temporarily unavailable/i);
  });

  it("keeps the server's own message when it sends one (e.g. 429 lockout, 409 conflict)", async () => {
    respond(429, JSON.stringify({ detail: "Too many failed sign-in attempts. Try again later." }), "application/json");
    expect(errorMessage(await api("/auth/login", { method: "POST", body: {} }).catch((e) => e))).toMatch(/Too many failed/);
    respond(409, JSON.stringify({ detail: "This case already has an active support plan" }), "application/json");
    expect(errorMessage(await api("/children/1/plans", { method: "POST", body: {} }).catch((e) => e))).toMatch(/already has an active/);
  });

  it("reports an unreachable network distinctly", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("fetch failed"))));
    expect(errorMessage(await api("/children").catch((e) => e))).toMatch(/Cannot reach the server/);
  });
});
