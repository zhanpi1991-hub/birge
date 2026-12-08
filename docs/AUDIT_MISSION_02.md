# Mission 02 — independent audit record

Scope: audit of the actual repository at commit `d74412a`, fixes for confirmed defects, regression tests, documentation. Internal review only, not a third-party security assessment.

## Baseline (verified, not assumed)
Backend 37 tests, frontend 21 tests, `ruff check`, `tsc`, `eslint`, `next build`, `alembic upgrade head` + `alembic check` all passed. One gap: `ruff format --check` failed on 16 files (formatting only, now fixed).

## Findings and fixes
| # | Severity | Finding | Evidence | Fix |
|---|---|---|---|---|
| 1 | **High** | **Consent bypass:** after a parent withdrew portal consent, list endpoints (`/plans`, `/activities`) still returned that child's data, because the list rule accepted any historical `granted` record while detail endpoints used the latest. | `test_withdrawn_portal_consent_closes_every_parent_endpoint` failed before the fix | List rule now uses the latest consent record per child (`accessible_child_ids`) |
| 2 | Medium | Password change/reset did not invalidate existing sessions | `test_password_change_invalidates_existing_sessions` failed | Token carries a session-version claim derived from the password hash; verified on every request; `exp`/`sub`/`sv` required |
| 3 | Medium | No brute-force protection on login | `test_login_rate_limit_...` failed | 5 failures per (email, IP) per 15 min → 429 (in-memory; limits documented) |
| 4 | Medium | Failed logins for a known account were not attributed to the organization, so admins could not see them in the audit log | `test_failed_logins_are_visible_...` failed | Failure events now carry the account's organization |
| 5 | Medium | No server-side cross-origin check for the cookie session | `test_cross_origin_state_changes_are_refused` failed | `Origin` allow-list on state-changing requests (+ existing SameSite and JSON-only) |
| 6 | Low | No security headers; API responses cacheable; OpenAPI docs exposed in production | headers/prod tests failed | API and Next.js headers; `Cache-Control: no-store`; docs disabled in production |
| 7 | Medium (data integrity) | Weekly completion buckets used the UTC date while "today" is Asia/Almaty, so completions between 00:00 and 05:00 local fell into the wrong week | `test_weekly_completion_buckets_use_almaty_calendar` failed | Timestamps converted to Almaty before bucketing |
| 8 | Medium (UX bug) | Observation form limited the date to the UTC "today", so between 00:00–05:00 Almaty a session for today could not be recorded | reasoned and unit-tested (`format.test.ts`), then verified in the live form | `todayAlmaty()` helper |
| 9 | Low (UX) | Expired session mid-use showed raw errors instead of returning to sign-in | new frontend test | 401 → global sign-out → login redirect |
| 10 | Low (a11y) | Tabs lacked keyboard arrow navigation / roving tabindex | new frontend test | ARIA tabs keyboard pattern |
| 11 | Cosmetic | Seeded plans showed "created today" | observed in live UI | Seed sets realistic creation timestamps (existing databases unchanged) |

## Verified as already sound
Authentication required on every endpoint (test enumerates the OpenAPI route table). IDOR matrix: five attacker profiles (other-family parent, consent-pending parent, other-organization admin, other-organization specialist, unassigned specialist) against 23 read and write endpoints: **no 2xx**, and no data was modified. Admin cannot write clinical content or act as a parent. Parents cannot escalate through user/case endpoints. Activities, goals and plan specialists cannot be linked across plans, cases or organizations. Dashboard, case progress and report agree. Observations, feedback and activity completion never change goal status. Overdue boundary (due today ≠ overdue) is correct. Queries use the ORM (parameterized).

## Not found / not done
- No SQL injection vector found (ORM only). No unauthenticated endpoint found.
- Not done: PostgreSQL run, Playwright suite (needs browser download), CSP, token revocation on logout, independent review. See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## Manual UI verification (running app)
Admin dashboard and progress tab, specialist plan/goals and observation entry (new record saved), parent activity view and cross-case/audit denial, phone (375 px) and tablet (768 px) layouts of the case and report pages. Note: one synthetic observation ("Audit check: …") was added to BRG-0001 in the developer's local database during this check; re-seed to remove it.
