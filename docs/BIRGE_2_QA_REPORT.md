# BIRGE 2.0 — QA report (Milestone 1: Child Space, Milo, localization, help-request inbox; Phase 4: Specialist Intelligence)

Status: **Milestone 1 verified for the scope below. BIRGE 2.0 is NOT release-ready** (see "Release blockers").
All data is synthetic. Nothing has been deployed or pushed from this milestone.

## Automated results (final run on the commit that contains this file)

| Check | Result |
|---|---|
| Backend `pytest` (full suite) | **162 passed**, 0 failed |
| Backend Ruff check / format (all files changed in this milestone) | clean / clean |
| Frontend Vitest (full suite) | **42 passed** in 7 files |
| `tsc --noEmit`, ESLint | clean, clean |
| `next build` | compiles; `/child`, `/child/milo`, `/child/stars`, `/child/tasks/[id]`, `/help` built |
| Migrations 0003 and 0004 | fresh DB, a copy of the existing dev DB, and a DB already at 0003: all reach 0004, `alembic check` clean, `integrity_check` ok, downgrade/upgrade round trip ok |
| Original `backend/birge.db` | unchanged (SHA-256 identical before and after). It is still at migration 0002: `alembic upgrade head` has NOT been run on it. |

Not clean, and not part of this milestone: Ruff on `alembic/env.py` and migrations 0001/0002 (import order, two long lines) predates it.

## What was verified

**Child authorization** (`test_child_space.py`, `test_milestone1_gate.py`): no linked child account; `child_space_access` or `data_processing` withdrawn or never granted; `ai_companion` withdrawn or never granted (Milo off, rest of the space still works); every adult route returns 403 to a child (checked against the full OpenAPI schema); child A cannot read, complete, ask for help on, or ask Milo about child B's tasks, nor read B's profile, check-ins or report. The API cannot record a "pending" consent, so pending is covered through seeded children.

**Help-request inbox** (`test_help_inbox.py`, `language-and-inbox.test.tsx`, browser): requests carry only a recipient and an optional task (no free text). Visible to the addressed parent (with `parent_portal_access` granted) or an assigned specialist, and to the organization's admin; never to other parents, unassigned specialists, other organizations, or children. Acknowledge and resolve are forward-only and idempotent, 404 outside scope, and audited (`help.acknowledge`, `help.resolve`; reads are audited as `help.read` with only a count and status). The child sees "waiting" and, after acknowledgement, "a grown-up has seen your request"; no notification is simulated, and nothing is pushed to the adult: the adult must open the inbox. There is no unread badge yet.

**Milo safety** (`test_milo.py`, browser): distress and symptom phrases in English, Russian and Kazakh get the trusted-adult route and no advice; passwords and addresses get a privacy reply. A unique marker typed by a child appears in no database table, no API response and no server log, and the audit stores only `{"intent","safety"}`. The child's own words are shown in their own chat bubble in the browser (client memory only). Milo is rule-based, not an LLM, and its keyword lists are not exhaustive: a message that avoids every listed word gets the generic reply.

**Language** (`i18n.test.ts`, `language-and-inbox.test.tsx`, browser): the language is saved before the page reloads its data (mutation-tested: the test fails if the save is not awaited); the account language persists; API error and validation messages follow `Accept-Language`; dates follow the language in Almaty time.

**Layout**: Child Space, Milo and the inbox were opened at desktop and 375 px in the isolated demo: no horizontal overflow, touch targets of at least 44 px (the demo-only role chips are 30 px). Checked by script and a handful of screenshots, not on a physical phone, and not with a screen reader.

## Known limitations

- Russian and Kazakh strings (UI, Milo templates, API messages, seeded task translations) were drafted by the assistant and have **not** been reviewed by a native speaker. Some wording is awkward.
- Milo does not use any AI provider; "AI" features planned for specialists will be rule-assembled drafts and labelled as such.
- Reminders in the child's day are computed from the time-of-day slot only; several can show at once.
- No unread count, email, SMS or push for help requests.
- Migration 0003/0004 are verified on SQLite only; PostgreSQL is untested.

## Release blockers (deferred, required before release)

1. **Adult-page Russian and Kazakh localization is incomplete and is a release requirement.** Translated: sign-in, app shell and navigation, demo switcher, Child Space, Milo, help-request inbox, API errors. **Still English only:** dashboard, cases list, case detail and all its tabs (plan, activities, observations, consent, progress), report, activities, people, audit log, shared UI defaults ("Try again", "Loading…"), and status/label maps.
2. Native-speaker review of every ru/kk string.
3. Phases 4–6 (specialist analytics, report builder, Parent Hub) and the remaining docs (`CHILD_SPACE`, `AI_SAFETY`, `ANALYTICS_AND_REPORTS`, `LOCALIZATION`) are not written.
4. `alembic upgrade head` on the real `backend/birge.db` (after a backup) is still to do.

---

# Phase 4 — Specialist Intelligence (added after Milestone 1 verification)

Details of every rule and metric: `docs/ANALYTICS_AND_REPORTS.md`. Nothing from this phase is pushed or deployed.

## Automated results (final run)

| Check | Result |
|---|---|
| Backend `pytest` (full suite) | **209 passed**, 0 failed (162 before Phase 4, plus 47 new) |
| Backend Ruff check / format on every file changed in Phase 4 | clean / clean |
| Frontend Vitest (full suite) | **52 passed** in 8 files (42 before, plus 10 new) |
| `tsc --noEmit`, ESLint, `next build` | clean, clean, compiles (`/cases/[id]/intelligence` built) |
| Migrations 0004 and 0005 | fresh DB and a copy of the existing dev DB reach 0005; `alembic check` clean; downgrade to 0004 and back clean |
| Original `backend/birge.db` | unchanged (SHA-256 identical); still at migration 0002 |

New backend tests: `test_analytics_engine.py` (17: exact metric calculations, period and Almaty-midnight boundaries, bucket
clipping, overdue bands, comparison, themes in en/ru/kk, thresholds at their exact boundaries, goal-evidence window edges,
data gaps, a scan that no insight uses diagnostic or progress wording), `test_intelligence_api.py` (22: access, assignment,
organization isolation, evidence consistency, timezone through the API, invalid periods, empty states, exclusion of private
and child-originated data, audit without content, review workflow, review/draft permissions, drafts unsaved until approved),
`test_ai_service.py` (8: honest fallback, reproducibility, de-identified external payload, adapter contract). New frontend
tests: `intelligence.test.tsx` (charts, filters, inspect and review, read-only admin, draft approval, access).

## What was verified

* **Numbers match an independent calculation.** For the seeded case BRG-0001 over 12 Nov–9 Dec 2026 the page showed 51 due,
  44 completed, 3 overdue, 7 observations; a separate SQL query on the demo database returned the same figures.
* **Authorization:** admin (own organization) and assigned specialist can read; admin cannot review or draft; unassigned
  specialist gets 404 on every endpoint (read, review, follow-up, draft, approve); parent and child get 403; another
  organization gets 404. Checked by tests and live in the browser for admin, parent and child.
* **Review changes nothing else:** a snapshot of goals, plans and activities is identical before and after a review.
* **Drafts:** generated drafts are labelled "Calculated draft … Not AI-generated", are not stored, and are saved only when
  the specialist approves edited text, privately (not shared with the family). No AI provider is integrated, and the UI and
  API say so; an unknown `BIRGE_AI_PROVIDER` falls back to rules and says so.
* **Privacy:** parent feedback, admin notes and child check-ins/help requests never appear (a marker test); audit records
  counts and types, never the specialist's or the child's text; the external-payload scrubber removes names, case codes,
  e-mails and phone numbers and drops ids.
* **Browser:** the page was used end to end at desktop width (filters, charts, inspect, review with follow-up, three drafts,
  approval). At 375 px there is no horizontal overflow; the trend chart scrolls sideways instead of shrinking its text.

## Known limitations (Phase 4)

* The Intelligence page and the insight texts are **English only**. This adds to the adult-page localization release blocker.
* Recurring wording is an exact word count: no stemming (in the demo, "transition" and "transitions" are separate), no
  phrases, no negation handling; Russian and Kazakh inflection will hide some themes.
* The demo history is about 20 days long, so period comparisons mostly show "no activities due" in the earlier period.
* Overdue is reported as of today only, because activity status history is not stored.
* The charts expose roles, labels and a table alternative but were not tested with a screen reader.
* Report builder (Phase 5), Parent Hub and sharing notes with parents (Phase 6) are not built; approved notes are private.
* Thresholds (3 observations, 3 entries/50%, 25 points, 5 entries, 21 days) are conservative defaults chosen without
  specialist input and should be reviewed with practitioners before relying on them.
