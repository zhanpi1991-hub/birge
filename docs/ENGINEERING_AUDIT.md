# Engineering audit (Mission 03)

Date: 9 Dec 2026. Scope: the repository as it stood at commit `6f3dabe`. Method: baseline test run, code reading of the backend, API probes with a query counter and extreme inputs (temporary test, removed), live checks of all three roles through the Next.js proxy, and an automated DOM check (headings, landmarks, labels, button names) on the case, report and people pages. Earlier reports were not trusted: their headline numbers were re-measured.

## Baseline (verified, before any change)
| Check | Result |
|---|---|
| Backend `pytest` | 64 passed |
| `ruff check` / `ruff format --check` | clean / 27 files formatted |
| `alembic upgrade head` + `alembic check` | no drift |
| Frontend `vitest` | 26 passed |
| `tsc --noEmit`, `eslint`, `next build` | clean, clean, compiled |
The Mission 02 claims about test counts and clean linting were accurate. No earlier *deployment readiness* audit existed: Mission 02 audited security and workflows, so there was no deployment guide or production start-up checks. That gap is covered below.

## Findings
### P0 — critical
None confirmed. The authorization matrix, consent gating and organization isolation from Mission 02 were re-read and still hold; no data-exposure or corruption path was found in this pass.

### P1 — high (all fixed this sprint)
| ID | Finding | Evidence | Fix |
|---|---|---|---|
| P1-1 | An identifier above the database integer range (`/api/children/99999999999999999999`, in a query string or a request body) crashed the request with `OverflowError` (HTTP 500 and a server exception). | API probe | Body ids bounded to 1..2147483647 and id lists capped at 100; an exception handler turns out-of-range path/query ids into 422. |
| P1-2 | NUL and other control characters were accepted and stored in free text and case codes. | API probe (`case_code: "X\u0000"` returned 201) | All input models reject C0 control characters (tab/newline/CR remain allowed). |
| P1-3 | Login throttling keyed on the peer address. Behind the Next.js proxy every client is `127.0.0.1`, so one anonymous client could lock any known account out for everyone for 15 minutes, and the key said nothing about the real client. | Code reading plus a regression test | Client IP now comes from `X-Forwarded-For` only when the peer is in `BIRGE_TRUSTED_PROXIES` (default loopback), using the rightmost entry. A spoofed leftmost entry or header from an untrusted peer has no effect. |
| P1-4 | "One active plan per case" was enforced only by an application pre-check, so two concurrent requests could create two. | Code reading | Partial unique index `uq_one_active_plan_per_child` (migration 0002, which refuses to run and says why if duplicates already exist); `IntegrityError` maps to 409. |
| P1-5 | Reading session observations (the most sensitive free text) was not audited, although writing them was. | Code reading | `observation.view` audit event (identifiers only). |
| P1-6 | `python -m app.seed --reset` deleted every table in whatever database `BIRGE_DATABASE_URL` pointed to without asking, and the seed script could run against a production database and create accounts with the published demo password. | Code reading | Seeding refuses when `BIRGE_ENVIRONMENT=production`; `--reset` prints the target (password hidden) and row counts and requires typing `RESET` (or `--yes`). |
| P1-7 | Production start-up accepted `BIRGE_COOKIE_SECURE=false` and any secret other than the dev placeholder (even `"a"`). | Code reading | Production now requires a secret of at least 32 characters and `BIRGE_COOKIE_SECURE=true`. |
| P1-8 | Introduced and caught during this sprint: the P1-4 index made *creating* a second active plan fail with the generic conflict message, because the row was flushed before the friendly check. No earlier test asserted that message. | Live walkthrough | Check moved before the insert; test now asserts the clear message on both create and activate. |

### P2 — polish
| ID | Finding | Status |
|---|---|---|
| P2-1 | Report "plan created" date used the UTC calendar, not Almaty (the other dates already did). | Fixed, tested |
| P2-2 | When the API is down or restarting the UI showed "Request failed (500)" (the proxy's plain-text error). | Fixed with a friendly message, tested (`api.test.ts`) |
| P2-3 | Validation messages carried pydantic's "Value error, " prefix. | Fixed |
| P2-4 | List endpoints are not paginated and issue several queries per case (admin `/children`: 26 queries for 6 cases; `/plans` 26; `/children/{id}/report` 25). Fine at demo scale; unmeasured beyond it. | Documented, not changed |
| P2-5 | Validation errors show API field names (e.g. `case_code: ...`). | Documented |
| P2-6 | Logout does not revoke a copied token (valid up to 8 h unless password change or deactivation); throttle state is in memory; no CSP/HSTS. | Documented (already known) |
| P2-7 | No Playwright suite; PostgreSQL unverified. | Documented (already known) |

## Areas checked with no defect found
- Role checks, cross-organization 404s, consent gating and parent visibility (parent: approved goals only, no observations/report/dashboard, 404 for other cases) — re-verified live.
- Future-dated observation rejected; second active plan rejected; admin audit lists the new event.
- Frontend: on the three pages checked by script (case detail, report, people) one `h1`, one `main`, every input labeled, every button/link named; TypeScript has no `any`, `@ts-ignore` and one justified `eslint-disable`.
- Dashboard, case progress and report agree (covered by the Mission 02 consistency tests, still passing).

## Test-environment caveat
Backend tests run on in-memory SQLite with the same `autoflush=False` session settings as the app, which is why P1-8 was caught by a live check and not by an old test. PostgreSQL has never been run.
