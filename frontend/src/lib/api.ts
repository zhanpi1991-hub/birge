import { translate } from "./translate";

export const SESSION_EXPIRED_EVENT = "birge:session-expired";
export const LANG_STORAGE_KEY = "birge.lang";

/** The language chosen in this browser; the API localizes its error messages with it. */
export function currentLanguage(): string {
  try {
    return (typeof window !== "undefined" && window.localStorage.getItem(LANG_STORAGE_KEY)) || "en";
  } catch {
    return "en";
  }
}

export class ApiError extends Error {
  status: number;
  fieldErrors: { field: string; message: string }[];
  constructor(status: number, message: string, fieldErrors: { field: string; message: string }[] = []) {
    super(message);
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

// Used when the response has no JSON body, e.g. the web proxy answering while the API is down or restarting.
function fallbackMessage(status: number): string {
  const lang = currentLanguage();
  if (status === 429) return translate(lang, "err.tooMany");
  if (status >= 500) return translate(lang, "err.server");
  return translate(lang, "err.status", { status });
}

type Query = Record<string, string | number | boolean | null | undefined>;

export async function api<T>(
  path: string,
  opts: { method?: string; body?: unknown; query?: Query } = {},
): Promise<T> {
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(opts.query ?? {})) {
    if (v !== undefined && v !== null && v !== "") params.set(k, String(v));
  }
  const qs = params.toString();
  let res: Response;
  try {
    res = await fetch(`/api${path}${qs ? `?${qs}` : ""}`, {
      method: opts.method ?? "GET",
      headers: {
        ...(opts.body !== undefined ? { "Content-Type": "application/json" } : {}),
        "Accept-Language": currentLanguage(),
      },
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError(0, translate(currentLanguage(), "err.network"));
  }
  if (res.status === 204) return undefined as T;
  let data: unknown = null;
  try {
    data = await res.json();
  } catch {
    /* non-JSON body */
  }
  if (res.status === 401 && path !== "/auth/login" && path !== "/auth/me") {
    // Session expired or revoked: let the auth provider send the user back to sign-in.
    if (typeof window !== "undefined") window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
  }
  if (!res.ok) {
    const d = data as { detail?: string; errors?: { field: string; message: string }[] } | null;
    throw new ApiError(res.status, d?.detail ?? fallbackMessage(res.status), d?.errors ?? []);
  }
  return data as T;
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.fieldErrors.length) {
      return e.fieldErrors.map((f) => `${f.field}: ${f.message}`).join("; ");
    }
    return e.message;
  }
  return translate(currentLanguage(), "err.generic");
}
