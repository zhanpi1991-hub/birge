# Development status

Last verified: 2026-12-09 (Asia/Almaty), Python 3.15.2, Node 26.13, Next.js 16.5.1.

## Verification results
| Check | Result |
|---|---|
| Backend tests (`pytest`) | 79 passed |
| Backend lint/format (`ruff check`, `ruff format --check`) | clean |
| Migrations (`alembic upgrade head` on empty DB, `alembic check`) | succeed, no drift; also asserted by a test |
| Frontend tests (`vitest`) | 29 passed |
| Frontend type check (`tsc --noEmit`) | clean |
| Frontend lint (`eslint src`) | clean |
| Production build (`next build`) | succeeds |
| Manual browser pass (admin dashboard, case progress, parent activities, parent cross-case/audit denial) | performed against the running app |

## Implemented
All ten modules in [PRODUCT_SPECIFICATION.md](PRODUCT_SPECIFICATION.md): authentication, dashboard, child profiles, support plans, goals + documented milestones, activities (+feedback, filters, overdue), session observations, progress engine, printable reports, consent + audit. Three roles enforced in the backend; organization isolation; deterministic seed; Alembic migration.

## Not implemented / incomplete
- Parent "invitation" flow: administrators create parent accounts and associate them to cases; there is no email invitation or self-service signup.
- Password reset, MFA, login rate limiting, session revocation.
- Deleting entities (cases, goals, activities are closed/cancelled/archived, not deleted); no data export or erasure tooling.
- Notifications (email/SMS), attachments, messaging, calendar.
- Kazakh/Russian localization (UI is English only).
- Editing consent notes; consent wording is a status record only.
- Pagination for long lists (lists are unpaginated; audit has a `limit`).
- Report is HTML printed through the browser; no server-side PDF.

## Known limitations
- PostgreSQL was not available in the build environment, so only SQLite has been run. The schema avoids SQLite-only features, but PostgreSQL has not been exercised.
- Frontend tests mock `fetch`; true cross-stack behavior is covered by the backend API tests and a manual browser pass, not by automated browser end-to-end tests.
- Backend tests take ~35 s because every login uses scrypt.
- Dashboard "recent activity" is assembled from records (milestones, completions, feedback, observations); it is separate from the audit log.
- `npm install` needs `--legacy-peer-deps` with the current dependency set.
- Security gaps listed in [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md).

## Recommended next priorities
1. Independent security + legal review; rate limiting, CSRF tokens, security headers, server-side session revocation.
2. Validate hypotheses with real specialists/parents ([VALIDATION_HYPOTHESES.md](VALIDATION_HYPOTHESES.md)).
3. Run on PostgreSQL in CI; add Playwright end-to-end tests.
4. Kazakh/Russian localization and parent invitation by email.
5. Data retention, export and deletion workflows.
