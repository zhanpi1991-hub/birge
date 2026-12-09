# Final QA report (Mission 04: demo reliability)

Date: 9 Dec 2026. Baseline commit `7c76c25` (pushed). All data synthetic. Nothing deployed.

## Protection of existing state
- Git was clean and equal to `origin/master` (`7c76c25`) at the start; history untouched.
- The developer database `backend/birge.db` was **not modified or reset**: its SHA-256 prefix was `70efc7cb…` before and after this mission. The Mission 03 backup and a second copy taken at the start of this mission were kept outside the repository and not changed.
- All rehearsal ran on a separate throwaway database `backend/demo.db` (git-ignored) with its own ports (API :8001, web :3001). Your servers on :8000 were not touched (:3000 had been stopped earlier for a production build; start `npm run dev` again if you want it).

## Workflow verification (isolated demo environment, through the real proxy)
Role checks were made with scripted requests through `:3001/api` (the same path the browser uses), plus UI interaction for the parent flow.

| Role | Checked | Result |
|---|---|---|
| Admin | sign-in; org dashboard; people list (1 administrator, 2 specialists, 3 parents); 5 cases with specialists and plan state; plans (4); audit action types; second-organization admin sees only `BRG-9001`, gets 404 on read of `/children/1`, `/plans/1`, report, progress, and 404 on `PATCH /children/1` | as expected |
| Specialist (Aigerim) | sees only her 3 cases; case 2 and its observations → 404; updated a plan review date; assigned two activities to the parent (one due yesterday → overdue, one due today → not overdue); recorded an observation; documented a milestone; created a goal on a draft plan and activated it; progress and dashboard numbers moved accordingly | as expected |
| Parent (Madina) | sees only her child; only approved goals; sees activities assigned in her case; **completed an activity and submitted feedback through the UI**; denied: observations 403, report 403, audit 403, users 403, creating a goal 403, other case 404, other plan 404, unknown activity 404, editing the case 403 | as expected |
| Second parent (Aliya, consent pending) | no plans, no activities, progress 403 until she records portal consent | as expected |

## Business logic
| Check | Result |
|---|---|
| Completing activities does not change goal status | goal statuses identical before and after a parent completion and after observations and activity creation; only the explicit milestone endpoint changed a goal |
| Overdue uses the Almaty calendar | activity due 2026-12-09 on 9 Dec (Almaty) is **not** overdue; 2026-12-08 is overdue (also covered by automated tests) |
| Dashboard, case progress, report agree | case progress == report overall (5/9, 55.56%, 2 overdue); dashboard rate, pending and overdue equal the sum over active-plan cases (6/14 = 42.86%, 8 pending, 4 overdue) |
| Consent withdrawal restricts the parent immediately | after a withdrawal the parent's plan and activity lists were empty and progress/complete returned 403; re-granting restored them (append-only history). By design the parent can still open the case header and consent state, to be able to re-grant |
| Audit events | `activity.complete`, `activity.create`, `child.view`, `consent.granted/withdrawn`, `feedback.create`, `goal.create`, `goal.milestone`, `observation.create`, `plan.update/status_change`, `report.generate`, `access.denied`, `auth.login` all present |
| Empty and incomplete states | a case with no plan, no consent and no data shows explanatory text on the Plan, Progress and Report views |

## UX and presentation
Desktop (1280), tablet (768) and mobile (375) were inspected for dashboard, cases, case detail, activities, report and audit: no page-level horizontal overflow at any width (the cases table scrolls inside its card on tablet), the case tabs scroll on mobile, navigation collapses to a top bar. Script check on three pages found one heading, one landmark, labeled inputs and named buttons.

One real issue was found and fixed: an **administrator** viewing a case without a plan was told "A plan will appear here once your specialist shares it" (family wording). It is now role-aware (specialist, administrator and parent each get appropriate guidance), with tests.

Not changed: no visual rewrites. Not tested: axe/screen-reader, other browsers (one Chromium-based pane only).

## Demo environment
`scripts/demo-reset.ps1`, `demo-start.ps1`, `demo-stop.ps1` (documented in [DEMO_GUIDE.md](DEMO_GUIDE.md)). Run in this session: reset (8 users, 6 child profiles reported before deletion on a previously used demo.db), start (API and web healthy, login through the proxy 200), pristine numbers verified through the proxy: Active cases 4, Specialists 2, Active plans 2, Pending 7, Overdue 3, completion 0.4167. When one of these scripts is launched from an automation tool, the tool call can appear to hang after the servers are up (child processes hold its pipe); the script itself exited 0.

## Exact results (final run after the last code change)
| Check | Result |
|---|---|
| Backend `pytest` | 79 passed, 1 warning |
| `ruff check app tests` | All checks passed |
| `ruff format --check app tests` | 28 files already formatted |
| `alembic upgrade head` (scratch SQLite) / `alembic check` | exit 0 / no new upgrade operations |
| Frontend `vitest` | 31 passed (4 files; was 29) |
| `tsc --noEmit` / `eslint src` | clean / clean |
| `next build` | Compiled successfully |

## Issues that could still disrupt the presentation
1. **Login lockout:** 5 wrong passwords for one account lock it for 15 minutes (shared by everyone behind the same address). Restart the demo API to clear (`demo-stop` then `demo-start`).
2. **Data drift:** the script creates records; reset before each run.
3. **Origin/port mismatch:** open the app on `localhost:3001` (or `127.0.0.1:3001`); another host name makes writes return 403 until added to `BIRGE_CORS_ORIGINS`.
4. **Cold start:** the first page after start can take a moment; open the login page once beforehand.
5. **Building while serving:** running `npm run build` without `BIRGE_API_URL` replaces the demo's build and points it at :8000; use `demo-start.ps1` to rebuild.
6. **Presenter claims:** no interviews, pilots, legal review or effectiveness data exist; PostgreSQL is untested. See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## Concise 5-minute sequence
See [DEMO_SCRIPT.md](DEMO_SCRIPT.md): hook (0:20) → administrator dashboard, review reasons, new case and consent (0:45) → specialist plan, milestone and assignment (1:15) → parent completes and gives feedback (1:00) → three separate progress signals and report (0:50) → isolation and audit (0:35) → close (0:15).
