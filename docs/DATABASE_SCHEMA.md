# Database schema

Defined in `backend/app/models.py`; migration `backend/alembic/versions/0001_initial_schema.py`.
`alembic check` reports no drift between the models and the migration (also asserted in `tests/test_progress_reports_migrations.py`).
All tables except pure link tables have `created_at`; most have `updated_at`.

| Table | Purpose | Key constraints / indexes |
|---|---|---|
| `organizations` | Tenant | — |
| `users` | Accounts (`email` unique, `password_hash` never exposed) | unique index on email |
| `memberships` | User ↔ organization with role (`admin`/`specialist`/`parent`), `is_active` | unique (user, org); CHECK role |
| `child_profiles` | Pseudonymous case: `case_code`, `display_name`, `age_range`, `status`, `admin_notes` | unique (org, case_code); CHECK status; index org |
| `case_assignments` | Specialist ↔ case, `is_active` | unique (child, specialist) |
| `parent_children` | Parent ↔ child | unique (child, parent) |
| `consent_records` | Append-only consent history (`data_processing`, `parent_portal_access`; pending/granted/withdrawn; `granted_at`, `withdrawn_at`, `recorded_by_id`) | CHECKs; index (child, type) |
| `support_plans` | Plan: title, description, status, `review_date`, creator | CHECK status; indexes org, child; **partial unique index `uq_one_active_plan_per_child`** (at most one `active` plan per child; migration 0002) |
| `plan_specialists` | Specialists attached to a plan | unique (plan, specialist) |
| `goals` | Title, description, expected outcome, baseline, target milestone, status, review date, `approved_for_parent` | CHECK status; index plan |
| `goal_milestones` | Documented milestone entries (status, note, author, `recorded_at`) | CHECK status; index goal |
| `activities` | Title, instructions, goal, assignee, due date, status, `created_at`, `completed_at`, `completed_by_id` | CHECK status; indexes plan, goal, assignee, (plan, status) |
| `activity_feedback` | Parent/specialist feedback on an activity | index activity |
| `session_observations` | Date, specialist, goal, activities performed, observations, follow-up | indexes plan, child |
| `audit_events` | Actor, action, entity, child, JSON detail (identifiers only), timestamp | indexes action, (org, created_at) |
| `insight_reviews` (0005) | Append-only specialist review of a calculated insight: key, period, server-computed evidence ids, interpretation, follow-up | index child |
| `reports` (0006) | A report: selection, generated `snapshot`, specialist `edits`, frozen `family_content`, status draft/approved, `shared_with_family`, approver, timestamps | CHECK status; indexes organization, child |
| `family_messages` (0006) | A parent's observation/feedback/question for the assigned specialists; `read_at` when a specialist marks it seen | CHECK kind; indexes child, parent |

## Relationships (summary)
`organizations 1—* memberships *—1 users`; `organizations 1—* child_profiles`; `child_profiles 1—* case_assignments / parent_children / consent_records / support_plans`;
`support_plans 1—* goals / activities / plan_specialists`; `goals 1—* goal_milestones`; `goals 1—* activities (optional)`; `activities 1—* activity_feedback`.

## Notes
- Foreign keys are enforced on SQLite via `PRAGMA foreign_keys=ON`.
- Datetimes are stored and returned as timezone-aware UTC; dates (due, review, session) are plain calendar dates. "Today" for overdue logic is evaluated in Asia/Almaty (UTC+5).
- Organization isolation is applied in queries (`organization_id` on children/plans, membership lookups); there is no database-level row security (PostgreSQL RLS would be a hardening option).
- Seed data is deterministic in structure; dates are offsets from the seed date (`BIRGE_SEED_REFERENCE_DATE` pins it).
