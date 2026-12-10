# Known limitations

Status: hackathon MVP, synthetic data only. Verification evidence is in [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md) and [AUDIT_MISSION_02.md](AUDIT_MISSION_02.md).

## Implemented (and covered by automated tests unless noted)
Authentication with session cookie; three roles enforced server-side; organization isolation; case-level access; consent gating (latest-record semantics); users, cases, assignments; support plans, goals, documented milestones; activities with filters, overdue, feedback, completion; session observations; deterministic progress engine; dashboard; printable report; audit log; login throttling; Origin check; security headers. UI responsiveness and accessibility were checked manually, not by automated tools.

## Not implemented
- Email invitations / self-service sign-up (admins create accounts), password reset, MFA.
- Notifications (email/SMS/push), messaging, attachments, calendar integration.
- Kazakh and Russian UI (English only).
- Deleting records, data export, retention and erasure workflows.
- Pagination of long lists; server-side PDF.
- Editing organization details or consent notes; multi-organization membership for one user.
- A Content-Security-Policy.
- Token revocation on logout (a copied token stays valid up to 8 h unless the password changes or the user is deactivated).

## Untested assumptions
- **PostgreSQL has not been run or verified** (none was available). The schema avoids SQLite-only features but compatibility is unproven.
- No load, concurrency, accessibility-tool (axe/screen-reader) or cross-browser testing; manual checks used one Chromium-based pane at desktop, tablet and phone widths.
- No automated browser end-to-end tests (Playwright not added: it requires a browser download and the backend API tests plus manual passes already cover the critical flows).
- Frontend unit/workflow tests mock `fetch`; true front-to-back behavior was verified manually and by backend API tests.
- Asia/Almaty is used as the single calendar for "today"; behavior for users in other time zones is untested.

## Added in Mission 03 (see [ENGINEERING_SPRINT_REPORT.md](ENGINEERING_SPRINT_REPORT.md))
Bounded identifiers and control-character rejection, proxy-aware login throttling, a database-level one-active-plan rule, audited observation reads, seed-script safeguards, production start-up validation, and a deployment guide. Remaining engineering gaps: list endpoints are not paginated and issue several queries per case (acceptable at demo scale, not measured beyond it); login throttling still resets on restart and is per process; the one-proxy-hop `X-Forwarded-For` assumption is unit-tested but was not observed end to end against a real Next.js proxy; field-level validation messages show API field names.

## Hosted public demo
`BIRGE_ENVIRONMENT=demo` (see [DEPLOY_DEMO.md](DEPLOY_DEMO.md)) is a guarded, synthetic-data-only configuration. Nothing is deployed from this repository yet. Not verified: Vercel, Render or Supabase themselves (cold starts, session pooler, rewrite and cookie behaviour end to end), and Python 3.12 on Render (developed and tested on Python 3.15). Anyone can write to a public demo; there are no backups on the free database plan.

## First-admin bootstrap
`python -m app.bootstrap_admin` (see [DEPLOYMENT.md](DEPLOYMENT.md)) is single-use by design and needs an empty PostgreSQL database at the migration head. Not provided: password reset or admin recovery, MFA, a forced first password change. Not verified against Supabase, only a local PostgreSQL 16.

## Security limitations
See [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md). Key points: no independent review; in-memory login throttling; stateless sessions cannot be individually revoked on logout; no CSRF tokens (SameSite + Origin check + JSON-only); no CSP/HSTS; no encryption at rest, backups, or tamper-evident audit; isolation enforced in application code, not by database policies. Free-text fields may contain whatever staff type.

## Validation still required
- Whether the coordination problem is real and significant (no interviews done).
- Whether specialists accept the separation of task completion and documented milestones.
- Whether parents understand and accept the two consent types and the portal.
- Legal basis, who can consent for a minor, data localization and retention under Kazakhstan law: **no legal review has been done and no compliance is claimed**.
- Whether organizations would pilot a tool like this: no agreements exist.
See [VALIDATION_HYPOTHESES.md](VALIDATION_HYPOTHESES.md).
