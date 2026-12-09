# Security and privacy

**Status: hackathon MVP with synthetic data. Not production-grade and not reviewed by an independent security or legal professional. No claim of compliance with Kazakhstan law on personal data is made.**

## Implemented controls
| Area | Implementation | Verified by |
|---|---|---|
| Password storage | scrypt (N=2^14, r=8, p=1), per-user salt, constant-time compare; hashes never in API responses | `test_login_for_each_role`, `test_admin_user_management` |
| Authentication | httpOnly, `SameSite=Lax` cookie with signed JWT (8h, `exp`/`sub`/`sv` required, HS256 only); `Secure` flag configurable; deactivated users rejected on the next request; **password change/reset invalidates all earlier sessions** | `test_deactivated_user_...`, `test_tampered_token_rejected`, `test_expired_token_rejected`, `test_password_change_invalidates_existing_sessions` |
| Brute force | In-memory limiter: 5 failed sign-ins per (email, client IP) per 15 min (client IP from X-Forwarded-For only when the peer is in `BIRGE_TRUSTED_PROXIES`, rightmost entry) → 429 + `Retry-After`; failures are audited and visible to the organization admin | `test_login_rate_limit_...`, `test_failed_logins_are_visible_...` |
| CSRF | `SameSite=Lax` + JSON-only bodies (non-JSON content types are rejected) + server-side `Origin` allow-list on POST/PUT/PATCH/DELETE | `test_cross_origin_state_changes_are_refused`, `test_non_json_content_type_cannot_mutate` |
| Headers | API: `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store`. Next.js: `nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`. OpenAPI docs are disabled when `BIRGE_ENVIRONMENT=production` | `test_security_headers_and_no_store`, `test_openapi_docs_hidden_in_production` |
| IDOR | Matrix test attacks 23 endpoints (read and write) as other-family parent, consent-pending parent, other-org admin, other-org specialist and unassigned specialist: no 2xx on any | `test_idor_matrix_*`, `test_every_route_requires_authentication` (enumerates the OpenAPI route table) |
| Login errors | Identical response for unknown email and wrong password; dummy hash verification equalizes timing | `test_wrong_password_and_unknown_email_give_same_error` |
| Server-side authorization | Role and organization read from DB per request; client-declared roles rejected (`extra="forbid"`) | `test_role_cannot_be_declared_by_client` |
| Organization isolation | All case/plan queries scoped to the caller's organization; cross-org → 404 | `test_organization_isolation` |
| Case-level access | Specialist: assigned cases only. Parent: linked child only, requires portal consent. Unrelated cases → 404 (existence not disclosed) | `test_parent_cannot_see_other_families`, `test_specialist_limited_to_assigned_cases` |
| Parent view minimization | Parents see only non-draft plans, goals approved for sharing, no session observations, only themselves among parent accounts | `test_parent_sees_only_approved_goal_activities`, `test_parent_progress_hides_...` |
| Consent | Append-only history; the **latest** record decides; data-processing consent gates plan content; portal consent gates parent access (detail **and** list endpoints) | `test_parent_portal_consent_gate_and_withdrawal`, `test_withdrawn_data_consent_blocks_clinical_writes` |
| Input validation | Pydantic with length limits, enums, `extra="forbid"`; business-rule checks (assignee must be on the case, goal must belong to the plan, no future session dates) | workflow tests |
| Safe errors | Validation responses never echo submitted values; generic 500 body | `test_validation_errors_do_not_echo_submitted_secret` |
| Audit | Login/failed login, user/case/consent/plan/goal/activity/observation changes, reports, case views, **reading session observations**, **access denied**; details hold identifiers only | `test_audit_events_for_sensitive_operations` |
| Secrets | `BIRGE_*` environment variables; `.env` git-ignored; production start refuses the development secret | `app/main.py` |

- **First administrator** is created only by the one-time command `app.bootstrap_admin` (not an endpoint): production-only, PostgreSQL-only, schema-at-head, empty database, typed database-name confirmation, password entered twice without echo, one atomic transaction with the audit event `admin.bootstrap` (no secrets in it). It does not weaken sign-in, roles or throttling. Verified by automated tests on SQLite and local PostgreSQL; not on Supabase. See [DEPLOYMENT.md](DEPLOYMENT.md).

## Data minimization
Pseudonymous case code and display name, age range only, no diagnoses, national IDs, addresses or medical records. The UI warns administrators not to enter them. Session observations are free text, so organizations must instruct staff accordingly.

## Known gaps (must be addressed before any real use)
1. **No independent security review or penetration test.** Mission 02 was an internal code and behavior audit only.
2. **No password-reset flow** (also for the first admin created by the bootstrap): recovering a lost admin password needs direct database access until a guarded reset tool exists. **Login throttling is in-process memory** (resets on restart, not shared between workers) and keyed by email + client IP. No MFA, only a 10-character minimum for admin-created passwords.
3. **Logout does not revoke a stolen token**: the JWT is stateless and valid until it expires (8 h) unless the user is deactivated or the password changes. No refresh tokens.
4. **CSRF** relies on SameSite, JSON-only bodies and the Origin allow-list; there are no per-request CSRF tokens. If the app is served on a new origin, `BIRGE_CORS_ORIGINS` must include it or state-changing calls get 403.
5. **No Content-Security-Policy** (Next.js inline scripts need a nonce-based policy that has not been built); no HSTS (set at the HTTPS reverse proxy).
6. **No encryption at rest** at the application level; no backups, retention or deletion workflow; no data-subject export/erasure tooling.
7. **No database row-level security**; isolation is enforced in application queries.
8. Audit log is not tamper-evident and has no retention policy. Email addresses are globally unique, so an admin creating a user whose email exists in another organization learns that it exists (409).
9. Tests run against SQLite only; **PostgreSQL behavior is unverified**.

## Legal and regulatory review still required
- Applicability of Kazakhstan's law on personal data and its protection to a service processing children's information, lawful basis and consent design (including who may consent for a minor), cross-border transfer, data localization and storage requirements, retention periods, breach notification, and registration duties.
- Whether any deployment organization has additional obligations (education, health, social protection regulators).
- Review of the consent wording, which in this MVP is only a status record, not a legal consent form.
