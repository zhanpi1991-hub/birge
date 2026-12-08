# Architecture

Modular monolith, two deployable parts plus a database. No queues, caches or external services.

```
Browser ──► Next.js (port 3000) ──/api/* rewrite──► FastAPI (port 8000) ──► SQLite / PostgreSQL
            App Router, client components             routers → access rules → SQLAlchemy
```

## Why this shape
- **Same-origin API via Next rewrite.** The browser only talks to the Next origin; `/api/*` is proxied to FastAPI (`frontend/next.config.ts`). The httpOnly session cookie is therefore same-origin and no CORS is needed in the normal setup.
- **Authorization lives in one place.** `backend/app/access.py` resolves the caller (cookie or bearer token), loads role and organization **from the database**, and exposes `child_for`, `plan_for`, `child_for_clinical_write`, `accessible_child_ids`. Every router goes through these helpers.
- **Business logic is separate from HTTP.** `backend/app/progress.py` holds the deterministic progress/dashboard logic; routers only fetch and serialize.

## Backend layout (`backend/app`)
| File | Responsibility |
|---|---|
| `config.py` | Environment settings (`BIRGE_*`), no secrets in code |
| `db.py` | Engine, session, UTC datetime type, SQLite FK pragma |
| `models.py` | SQLAlchemy models and constraints |
| `schemas.py` | Pydantic input/output models (`extra="forbid"` on inputs) |
| `security.py` | scrypt password hashing, JWT creation/verification |
| `access.py` | Authentication dependency and all authorization rules |
| `audit.py` | Append audit events (identifiers only, never free text) |
| `progress.py` | Progress engine, dashboard, review rules |
| `serializers.py` | Role-aware output shaping (e.g. parents never see unapproved goals) |
| `routers/` | `auth`, `users`, `children`, `plans` (plans+goals), `activities` (+observations), `insights` (dashboard, progress, report, audit) |
| `seed.py` | Deterministic synthetic demo data |

## Frontend layout (`frontend/src`)
- `app/(app)/…` — authenticated pages sharing `AppShell` (role-based navigation, redirect to login when unauthenticated)
- `app/login`, `app/page.tsx` — sign-in and role-based redirect
- `components/` — design system (`ui.tsx`), charts (hand-written SVG), `ActivityList`, case tabs
- `lib/` — typed API client, auth context, formatting helpers, shared types
- Pages are client components that call the backend; the frontend holds no business rules and no role trust (the UI hides controls as a courtesy, the API enforces).

## Data isolation
Every tenant-owned row carries or reaches `organization_id`. Cross-organization lookups return **404**; same-organization-but-not-allowed lookups of cases also return 404 (to avoid disclosing existence), while role-forbidden operations return 403.

## Error handling
Validation errors return field paths and messages without echoing submitted values. Unhandled exceptions return a generic 500 body.

## Decisions and alternatives
- SQLite fallback because neither PostgreSQL nor Docker was available; models use portable types (`JSON`, `Date`, `CHECK`), Alembic uses batch mode.
- scrypt (stdlib) instead of bcrypt/argon2 to avoid native dependencies on a bleeding-edge Python; parameters N=2^14, r=8, p=1.
- Session in an httpOnly `SameSite=Lax` cookie rather than localStorage tokens, to keep tokens away from page scripts.

## Request lifecycle and authorization (as audited in Mission 02)
1. Browser → Next.js (`/api/*` rewrite) → FastAPI. Middleware refuses state-changing requests whose `Origin` header is not an allowed origin (`BIRGE_CORS_ORIGINS`) and adds `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store` to every API response.
2. `get_principal` reads the cookie (or bearer token), verifies signature/expiry and a **session-version claim** bound to the password hash (a password change invalidates earlier sessions), loads the user and the active membership from the database. Role and organization are never taken from the client.
3. `require_roles(...)` gates endpoints by role (denials are audited as `access.denied`).
4. `child_for` / `plan_for` gate case-scoped data: wrong organization, unassigned specialist and unrelated parent all return 404; a parent additionally needs the **latest** `parent_portal_access` consent record to be `granted`.
5. `child_for_clinical_write` gates writes: assigned specialist only, case not closed, latest `data_processing` consent `granted`.
6. List endpoints use `accessible_child_ids`, the same rule expressed as a SQL subquery, so lists and detail endpoints cannot disagree.
7. Serializers shape output by role (parents: approved goals only, no observations, only themselves).

## Progress calculation (`backend/app/progress.py`)
Pure, deterministic functions over database rows. "Today" and week boundaries use the Asia/Almaty calendar (UTC+5), and completion timestamps are converted to that calendar before bucketing. See PRODUCT_SPECIFICATION.md for rules. Dashboard figures are computed over **active plans** in scope; case progress and reports cover all non-archived plans of the case (reports and the case Progress tab use the same function and always agree; this is asserted by tests).

## Data protection boundaries
- Stored: pseudonymous case code/display name, age range, goals, activities, free-text observations and feedback, consent records, audit events.
- Not stored by design: diagnoses, national IDs, addresses, medical records. Free-text fields can still contain whatever staff type; organization policy and training are required.
- Audit details contain identifiers and field names only, never free text or secrets.
- Everything runs in one process with one database; no third-party services receive data.
