# Product specification

## Positioning
"One support team. One shared understanding. Better coordinated support."

BIRGE connects parents, specialists and administrators around one shared record of the support plan.
It is a coordination tool. It does not diagnose, assess, or replace existing educational, governmental or clinical systems.

## Roles and permissions

| Capability | Administrator | Specialist | Parent |
|---|---|---|---|
| Manage users in own organization | yes | no | no |
| Create/edit case profiles, assign specialists, associate parents | yes | no | no |
| See cases | all in organization | assigned only | own child only (and only with portal consent) |
| Create/edit plans, goals, activities | read only | assigned cases | no |
| Document goal milestones | no | assigned cases | no |
| Record session observations | read only | assigned cases | not visible |
| Complete activity | no | assigned cases | activities assigned to them |
| Submit activity feedback | no | yes | yes |
| Record / withdraw consent | yes | no | yes (own child) |
| Dashboard | organization | own caseload | no |
| Reports | yes | assigned cases | no |
| Audit log | yes | no | no |

All of this is enforced in the backend (`backend/app/access.py`), not only hidden in the UI.

## Modules (as implemented)
1. **Authentication** — email/password, scrypt hashing, httpOnly session cookie (JWT), logout, protected routes.
2. **Organization dashboard** — active cases, active specialists, active plans, pending and overdue activities, completion rate, recent activity, cases requiring review. Every number is computed from database rows at request time.
3. **Child profiles** — pseudonymous case code, display name, age range, status, administrative notes (admin only), specialists, parent accounts, active plan.
4. **Support plans** — title, description, review date, status (draft/active/on hold/completed/archived), specialists, goals, activities. One active plan per case.
5. **Measurable goals** — expected outcome, baseline, target milestone, review date, status, "share with parent" approval, documented milestone history, related activities.
6. **Activities** — instructions, related goal, assignee, due date, status, created/completed timestamps, parent feedback, overdue tracking, filters by status / responsible person / overdue.
7. **Session observations** — date, specialist, related goal, activities performed, qualitative observation, follow-up. Educational notes, not diagnoses; not shown to parents.
8. **Progress engine** — deterministic functions in `backend/app/progress.py` (see below).
9. **Reports** — printable case summary generated from live data (browser print / save as PDF).
10. **Audit and consent** — append-only consent history gating data access; audit events for sensitive operations including denied access.

## Progress engine rules (transparent by design)
Three signals are kept separate and labelled as such in the UI:

1. **Task completion** — `completed / (all non-cancelled activities)`; `null` (shown "—") if there are no activities. Overdue = open activity with due date before today (Asia/Almaty). Due today is not overdue.
2. **Documented milestone status** — only changes when a specialist explicitly documents a milestone with a note. **Completing activities never changes goal status.**
3. **Qualitative notes** — observations and feedback are shown as text, never converted into scores.

"Goals requiring review": goal flagged `needs_review`, or review date reached (and not milestone-reached/discontinued).
"Cases requiring review": active plan whose review date is within 14 days (or past), or containing such goals.
Charts: weekly completions (from real completion timestamps) and goal-status distribution (from real goal rows). No chart is drawn without data.

## Consent rules
- `data_processing` must be **granted** for specialists (and parents) to add or change plan content. Withdrawal makes the case read-only for new content.
- `parent_portal_access` must be **granted** for a parent to view the plan, activities and progress.
- Consent history is append-only (each decision is a new row with timestamps).

## Out of scope for this MVP
Email/SMS notifications, file attachments, messaging, calendar integration, multi-language UI (Kazakh/Russian), password reset by email, SSO, mobile apps, integration with external registries. See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md).
