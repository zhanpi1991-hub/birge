# API documentation

Interactive OpenAPI docs are served by the running backend at `http://localhost:8000/api/docs` (disabled when `BIRGE_ENVIRONMENT=production`). State-changing requests that carry an `Origin` header outside `BIRGE_CORS_ORIGINS` get 403.
All endpoints are under `/api`. Authentication: httpOnly cookie `birge_session` set by login (a `Authorization: Bearer <token>` header is also accepted).
Errors: `{"detail": "..."}`; validation errors: `{"detail": "Validation failed", "errors": [{"field", "message"}]}`.
Status codes: 429 too many failed sign-ins (`Retry-After`), 401 unauthenticated, 403 role not allowed / consent gate, 404 not found **or not accessible**, 409 business-rule conflict, 422 validation (identifiers must be 1..2147483647, id lists at most 100 entries, control characters such as NUL are rejected, out-of-range path/query ids also return 422). A database constraint violation that the application checks did not catch returns 409.

| Method & path | Roles | Description |
|---|---|---|
| `POST /auth/login` · `POST /auth/logout` · `GET /auth/me` | all | Session |
| `GET /users?role=` | admin (all), specialist (colleagues only) | List users in own org |
| `POST /users` · `PATCH /users/{id}` | admin | Create user (specialist/parent); activate/deactivate, rename, reset password |
| `GET /children?status=&q=` | all (scoped) | Cases visible to the caller |
| `POST /children` | admin | Create case (starts with pending consents) |
| `GET /children/{id}` | all (scoped) | Case profile; audited as `child.view` |
| `PATCH /children/{id}` · `PUT /children/{id}/specialists` · `PUT /children/{id}/parents` | admin | Edit, assign |
| `GET/POST /children/{id}/consents` | admin, parent (own child) | Consent history / record granted or withdrawn |
| `GET /plans?child_id=&status=` · `GET /plans/{id}` | all (scoped; parents: non-draft, approved goals only) | Plans with goals and activities |
| `POST /children/{id}/plans` · `PATCH /plans/{id}` | assigned specialist + data consent | Create/edit plan, status changes (one active plan per case) |
| `POST /plans/{id}/goals` · `GET/PATCH /goals/{id}` | assigned specialist (write) | Goals |
| `POST /goals/{id}/milestones` | assigned specialist | Document milestone; the **only** way goal status changes |
| `GET /activities?child_id=&plan_id=&status=&assignee_id=&overdue=` | all (scoped) | Filterable list; open items first |
| `POST /plans/{id}/activities` · `PATCH /activities/{id}` | assigned specialist | Create/edit/assign (cannot set `completed` here) |
| `POST /activities/{id}/complete` · `/reopen` | assigned specialist, or the parent the activity is assigned to | Sets/clears `completed_at` |
| `POST /activities/{id}/feedback` | specialist, parent | Parent feedback |
| `GET /observations?child_id=` · `POST /plans/{id}/observations` | read: admin, specialist; write: assigned specialist | Session observations (not visible to parents) |
| `GET /dashboard` | admin (organization), specialist (caseload) | Metrics from live data |
| `GET /children/{id}/progress` | all (scoped; parent view filtered) | Progress engine output |
| `GET /children/{id}/report` | admin, specialist | Printable report data; audited |
| `GET /audit?action=&child_id=&limit=` | admin | Audit events for own org |

## BIRGE 2.0 additions (Phases 4-6)
| Endpoint | Roles | Purpose |
|---|---|---|
| `GET /children/{id}/intelligence?from&to&evidence_days&compare` | admin, assigned specialist | Calculated metrics, series, insights with evidence (see ANALYTICS_AND_REPORTS.md) |
| `POST /children/{id}/insights/review`, `POST .../reviews/{rid}/follow-up-done` | assigned specialist | Review an insight / complete its follow-up |
| `POST /children/{id}/drafts`, `POST .../drafts/approve` | assigned specialist | Rule-based (not AI) drafts; approval saves a private note |
| `GET/POST /children/{id}/reports` | list: admin, specialist; create: assigned specialist | Report list (approved + own drafts) / create a private draft |
| `GET/PATCH/DELETE /reports/{id}` | read: admin, specialist (drafts: author only); edit/delete: author | Read, edit text, delete a draft |
| `POST /reports/{id}/refresh`, `/approve`, `/sharing`, `/print-log` | author / assigned specialist | Re-read records, approve (freezes), share or stop sharing with the family, audit a print |
| `GET /family/children` | parent | Own children, consents and consent history |
| `GET /family/children/{id}/hub` | parent (portal consent) | Approved plan, goals, activities, shared reports, help status, own messages |
| `GET /family/children/{id}/reports/{rid}` | parent (portal consent) | Frozen family content of an approved, shared report |
| `POST /family/children/{id}/messages` | parent (portal + data-processing consent) | Observation, feedback or question for the team |
| `GET /children/{id}/family-messages`, `POST .../{mid}/read` | admin/specialist read; specialist marks seen | Parent messages |

## Example
```http
POST /api/auth/login
{"email": "aigerim@birge.demo", "password": "BirgeDemo2026!"}
→ 200 {"user": {...}, "role": "specialist", "organization": {...}}   (+ Set-Cookie: birge_session=…; HttpOnly; SameSite=Lax)

POST /api/goals/12/milestones
{"status": "milestone_reached", "note": "Greeted peers unprompted on 4 of 5 days."}
→ 201 {goal with milestones[]}
```
