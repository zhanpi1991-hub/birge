# Security and privacy

**Status: hackathon MVP with synthetic data. Not production-grade and not reviewed by an independent security or legal professional. No claim of compliance with Kazakhstan law on personal data is made.**

## Implemented controls
| Area | Implementation | Verified by |
|---|---|---|
| Password storage | scrypt (N=2^14, r=8, p=1), per-user salt, constant-time compare; hashes never in API responses | `test_login_for_each_role`, `test_admin_user_management` |
| Authentication | httpOnly, `SameSite=Lax` cookie with signed JWT (8h); `Secure` flag configurable; deactivated users are rejected on the next request | `test_deactivated_user_...`, `test_tampered_token_rejected` |
| Login errors | Identical response for unknown email and wrong password; dummy hash verification equalizes timing | `test_wrong_password_and_unknown_email_give_same_error` |
| Server-side authorization | Role and organization read from DB per request; client-declared roles rejected (`extra="forbid"`) | `test_role_cannot_be_declared_by_client` |
| Organization isolation | All case/plan queries scoped to the caller's organization; cross-org → 404 | `test_organization_isolation` |
| Case-level access | Specialist: assigned cases only. Parent: linked child only, requires portal consent. Unrelated cases → 404 (existence not disclosed) | `test_parent_cannot_see_other_families`, `test_specialist_limited_to_assigned_cases` |
| Parent view minimization | Parents see only non-draft plans, goals approved for sharing, no session observations, only themselves among parent accounts | `test_parent_sees_only_approved_goal_activities`, `test_parent_progress_hides_...` |
| Consent | Append-only history; data-processing consent gates plan content; portal consent gates parent access | `test_parent_portal_consent_gate_and_withdrawal`, `test_withdrawn_data_consent_blocks_clinical_writes` |
| Input validation | Pydantic with length limits, enums, `extra="forbid"`; business-rule checks (assignee must be on the case, goal must belong to the plan, no future session dates) | workflow tests |
| Safe errors | Validation responses never echo submitted values; generic 500 body | `test_validation_errors_do_not_echo_submitted_secret` |
| Audit | Login/failed login, user/case/consent/plan/goal/activity/observation changes, reports, case views, **access denied**; details hold identifiers only | `test_audit_events_for_sensitive_operations` |
| Secrets | `BIRGE_*` environment variables; `.env` git-ignored; production start refuses the development secret | `app/main.py` |

## Data minimization
Pseudonymous case code and display name, age range only, no diagnoses, national IDs, addresses or medical records. The UI warns administrators not to enter them. Session observations are free text, so organizations must instruct staff accordingly.

## Known gaps (must be addressed before any real use)
1. **No independent security review or penetration test.**
2. **No login rate limiting / lockout, no MFA, no password reset flow, no password complexity policy beyond a 10-character minimum for admin-created accounts.**
3. **Sessions cannot be revoked server-side** (JWT is stateless; deactivating the user does block access). No refresh tokens.
4. **CSRF** protection relies on `SameSite=Lax` and JSON-only mutating endpoints; add explicit CSRF tokens before production.
5. **No encryption at rest** at the application level (rely on database/disk encryption). No backups or retention/deletion workflow. No data-subject export or erasure tooling.
6. **No security headers** (CSP, HSTS) configured; deploy behind a hardened reverse proxy with HTTPS.
7. **No row-level security** in the database; isolation is enforced in application queries.
8. Audit log is not tamper-evident and has no retention policy.
9. Tests run against SQLite; PostgreSQL behavior has not been exercised.

## Legal and regulatory review still required
- Applicability of Kazakhstan's law on personal data and its protection to a service processing children's information, lawful basis and consent design (including who may consent for a minor), cross-border transfer, data localization and storage requirements, retention periods, breach notification, and registration duties.
- Whether any deployment organization has additional obligations (education, health, social protection regulators).
- Review of the consent wording, which in this MVP is only a status record, not a legal consent form.
