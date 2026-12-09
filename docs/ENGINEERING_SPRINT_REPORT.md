# Engineering sprint report (Mission 03)

Date: 9 Dec 2026. Findings are ranked in [ENGINEERING_AUDIT.md](ENGINEERING_AUDIT.md). All data is synthetic. Nothing was deployed.

## What was wrong
No critical (P0) defect was found. Eight high-priority (P1) problems were confirmed: oversized identifiers crashed requests with a server error; control characters were stored; login throttling behind the proxy let one client lock an account out for everybody; one-active-plan-per-case was not enforced by the database; reading observations was not audited; the seed script could wipe a database without asking and run in production; production start-up accepted an insecure cookie and a weak secret; and (caused and caught during this sprint) the new database rule briefly degraded the "second active plan" error message. Three polish items were also fixed (report date calendar, raw proxy error text, validation message prefix).

## What was fixed
See the table in the audit. Code touched: `schemas.py`, `main.py`, `config.py`, `ratelimit.py`, `routers/auth.py`, `routers/plans.py`, `routers/activities.py`, `routers/insights.py`, `models.py`, `seed.py`, migration `0002_one_active_plan_per_case.py`, and frontend `lib/api.ts`. No architecture change, no new dependency.

## What was tested
- 15 new backend regression tests in `backend/tests/test_sprint_hardening.py` (the first 14 were written before the fixes: 13 failed, and the one that passed guards existing behavior, that a forged `X-Forwarded-For` from an untrusted peer is ignored; the 15th covers the clear-message regression). One older test needed the new production prerequisite (secure cookie).
- 3 new frontend tests in `frontend/src/test/api.test.ts`.
- Live walkthrough through the real Next.js proxy: specialist (sign-in through the UI; observation read and create, future date rejected, second active plan rejected with the clear message, audit endpoint forbidden, oversized id and NUL rejected, security headers present), parent (own approved goals only; observations, report, dashboard denied; another case 404), admin (dashboard and report load; the `observation.view` event is visible in the audit log).
- DOM script on three pages (case, report, people): headings, landmark, labels and button names present.

## Exact results (final run, after the last code change)
| Check | Result |
|---|---|
| Backend `pytest` | **79 passed**, 1 warning (was 64) |
| `ruff check app tests` | All checks passed |
| `ruff format --check app tests` | 28 files already formatted |
| `alembic upgrade head`, `downgrade 0001`, `upgrade head` (scratch SQLite) | all exit 0; `alembic check`: no new operations; head = 0002 |
| Frontend `vitest` | **29 passed**, 4 files (was 26) |
| `tsc --noEmit` | clean |
| `eslint src` | clean |
| `next build` | Compiled successfully |

The dev database `backend/birge.db` was backed up (outside the repository) and upgraded additively to revision 0002 after confirming it had no duplicate active plans; it was not reset. It now contains extra synthetic observations from UI testing, including one beginning "Mission 03 walkthrough".

## Remaining risks
- **PostgreSQL unverified**; the new partial unique index uses the PostgreSQL `WHERE` syntax but has never run there.
- **`X-Forwarded-For` through Next.js** is unit-tested, but I did not observe the real proxy's header end to end; if it does not forward the client address, throttling behaves as before (per email, shared). The one-hop assumption is documented.
- Throttling is per process and in memory; logout does not revoke a copied token (up to 8 h); no CSP/HSTS; no encryption at rest; no backup procedure.
- Lists are unpaginated with several queries per case; not measured at scale.
- No Playwright suite; frontend tests mock `fetch`.
- No independent security or legal review; no interviews, pilots or effectiveness evidence exist and none is claimed.

## Deployment readiness
**Demo-ready; not production-ready.** The app can be demonstrated locally and has production start-up guards and a [deployment guide](DEPLOYMENT.md), but it has not been deployed, the production database path is untested, and real children's data must not be entered.

## Recommended final submission steps
1. Review and push the commit (it is local until you approve); confirm the GitHub repository shows the latest docs.
2. Re-seed a throwaway demo database (`python -m app.seed --reset`, type `RESET`) so the numbers match `DEMO_SCRIPT.md`, rehearse once, then restart the backend to clear any login lockout.
3. Keep the claims in the pitch to what the docs support: working product, tested rules, hypotheses not results.
4. Optional if time remains: a Playwright smoke test and a PostgreSQL run.
