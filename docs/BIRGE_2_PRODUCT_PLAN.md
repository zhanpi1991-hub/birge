# BIRGE 2.0 — product plan

Baseline: commit `b48dd53` (Missions 01–04). Vision: *one child, one support team, one connected journey.* This document records the Phase 0 audit and the ranked plan. It is written before the implementation and updated at the end ([BIRGE_2_QA_REPORT.md](BIRGE_2_QA_REPORT.md) holds the outcome).

## Phase 0 — what exists (verified by reading the code)
| Area | Current state |
|---|---|
| Architecture | Modular monolith: Next.js 16 (client components, hand-written UI kit) proxying `/api/*` to FastAPI + SQLAlchemy 2; migrations by Alembic (revisions 0001, 0002; SQLite verified, PostgreSQL unverified). |
| Roles | `admin`, `specialist`, `parent`, stored on `memberships`, enforced in `app/access.py`. Cross-organization and unrelated access return 404; role denial 403. **Important:** `child_for` treats any role that is neither specialist nor parent as organization-wide, so a new role must be fenced at the principal dependency, not only per route (see design). |
| Data model | 15 tables: users, memberships, child profiles (pseudonymous), assignments, parent links, consent records (append-only, latest wins), plans, goals, milestones, activities, feedback, observations, audit events. Activities have title, instructions, assignee, due date, status. |
| Logic | Progress engine keeps three signals separate (task completion / documented milestones / qualitative notes); Almaty calendar; overdue; review rules; dashboard, case progress and report agree. |
| Reports | `/children/{id}/report` and a printable page; a weekly completion chart (hand-written SVG). |
| Translation | None. UI strings are inline English; dates formatted with a fixed English locale. |
| AI | **None.** No provider, key or dependency exists. |
| Deployment | Not deployed. Production start-up guards and `docs/DEPLOYMENT.md` exist. |
| Tests | 79 backend, 31 frontend, all green at the baseline. |
| Original hackathon brief | The Qoldau brief is not in the repository; only the Mission 01 product prompt is. Nothing in this plan assumes brief text beyond that prompt and the vision above. |

## Design decisions
1. **Child as a real role with a deny-by-default fence.** A new `child` membership role. `get_principal` (used by every adult route) rejects children with 403; child routes use a separate dependency and live under `/api/child/*`. A child account is linked to exactly one child profile and sees only activities a specialist/admin explicitly marked `child_visible`.
2. **Consent gates.** Two new consent types, recorded with the existing append-only mechanism: `child_space_access` (the child may use their space) and `ai_companion` (Milo may be used). Withdrawal takes effect at once.
3. **Milo was rule-based, not an LLM, in this plan (superseded by Phase 7: optional LLM free-text chat, see AI_SAFETY.md).** No provider or key exists, a child-facing free-text model is the riskiest AI surface, and the vision demands the assistant use BIRGE's own schedule logic. Milo is a deterministic, intent-based assistant over the child's authorized task data, with fixed vetted templates in three languages, no storage of messages, and a safety layer for sensitive inputs. An `AIProvider` seam is *not* built speculatively; this is stated plainly in the docs.
4. **Specialist "intelligence" is computed and labeled.** Trends, comparisons, theme counts and warnings are calculated from stored records. "Drafts" (review questions, report summary, adaptation ideas) are assembled by rules from those numbers and clearly labeled *calculated draft — not AI, not an assessment*; nothing is saved until a specialist approves it, and nothing changes goals or plans automatically.
5. **Languages: en, ru, kk** via a small in-repo dictionary (no dependency), per-user persisted preference, `Intl` dates in Asia/Almaty, localized API error messages. Russian and Kazakh strings are drafted by the assistant and **have not been reviewed by native speakers**; this is flagged in the UI docs and QA report rather than hidden.
6. **Additive migrations only**; the existing database is upgraded, never reset.
7. **Demo mode** (`BIRGE_DEMO_MODE=true`) exposes a role switcher for the synthetic accounts; the endpoints return 404 otherwise and the app refuses demo mode in production.

## Ranked task list
Value: H/M/L for the hackathon story. Risk: technical and safety. Time: rough hours.
| # | Task | Value | Risk | Time | Order |
|---|---|---|---|---|---|
| 1 | Child role, schema, fenced API | H | M (authorization) | 1.5 | 1 |
| 2 | Child Space UI (schedule, steps, check-in, help, achievements) | H | L | 1.5 | 2 |
| 3 | Demo seed (4 profiles) + role switcher | H | L | 1 | 3 |
| 4 | Milo (rule-based, 3 languages, safety layer) | H | M (child safety) | 1 | 4 |
| 5 | Localization en/ru/kk (shell, child, parent, dashboard, reports) | H | M (quality of ru/kk) | 1.5 | 5 |
| 6 | Specialist analytics + approved drafts | H | M (non-diagnostic wording) | 1.5 | 6 |
| 7 | Report builder (richer, printable) | M | L | 0.75 | 7 |
| 8 | Parent hub (weekly schedule, sessions, reminders, approved recommendations, help requests) | M | L | 0.75 | 8 |
| 9 | Visual polish pass | M | L | as time allows | last |
| — | LLM provider integration, push notifications, native-speaker review, Playwright, PostgreSQL run | — | — | not in this sprint | listed as limitations |

Guiding rule from the brief: working end-to-end flows over feature breadth; anything not finished is listed under limitations, not claimed.
