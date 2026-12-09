# BIRGE 2.0 — QA report (Milestone 1: Child Space, Milo, localization, help-request inbox; Phase 4: Specialist Intelligence; Phases 5-6: Report Builder and Parent Hub)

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

> **Update:** items 1 and 3 below were addressed in the final section of this report (adult-page localization and the `CHILD_SPACE`, `AI_SAFETY`, `LOCALIZATION` docs). Items 2 and 4 remain. The statements in earlier sections that the Intelligence and report pages are "English only" are historical; see the final section.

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

---

# Phases 5 and 6: Report Builder and Parent Hub

Rules, workflow and limits: `docs/ANALYTICS_AND_REPORTS.md`. Nothing here is pushed or deployed.

## Automated results (final run)

| Check | Result |
|---|---|
| Backend `pytest` (full suite) | **241 passed**, 0 failed (209 before, plus 32 new: 14 report API, 18 Parent Hub incl. the three-role flow and demo seed) |
| Backend Ruff check / format on every changed or new Python file | clean / clean |
| Frontend Vitest (full suite) | **73 passed** in 10 files (52 before, plus 21 new: 9 Parent Hub, 2 family report, 8 report builder, 2 report list); two existing navigation tests were updated because parents now land on the Family hub |
| `tsc --noEmit`, ESLint, `next build` | clean, clean, compiles (`/family`, `/family/reports/[id]`, `/cases/[id]/reports`, `/cases/[id]/reports/[reportId]` built) |
| Migration 0006 | fresh DB and a copy of the existing dev DB reach 0006; `alembic check` clean; downgrade to 0005 and back clean |
| Original `backend/birge.db` | unchanged (SHA-256 identical); still at migration 0002 |

## What the tests prove

* **Reports come from records:** report numbers equal the Intelligence engine's for the same period; only reviewed insights
  appear, with the specialist's own words; selection is limited to the chosen goals/evidence and foreign ids are refused (422);
  an empty period lists missing evidence and invents nothing; a changed record makes a draft stale and blocks approval until refreshed.
* **Drafts are private:** unreadable (404) by admin, other specialists and unassigned staff until approved; edits only by the
  author and only on drafts; approved reports are immutable; withdrawn data-processing consent blocks authoring (409).
* **The family version is an allow-list:** a marker planted in the interpretation, goal summaries, limitations note,
  non-family follow-ups, observations and insight reviews never appears in the family payload; goals not approved for
  parents are absent; the family content is frozen at approval.
* **Parent boundaries:** a parent gets 404 for another family's hub, report, messages and consents; staff, admin and child
  get 403 on family routes; parents get 403 on every staff report route; unauthenticated 401.
* **Consent takes effect at once:** withdrawing portal consent empties the hub and report access on the next request and
  re-granting restores it; withdrawing child-space consent locks the child out; messages need data-processing consent.
* **Messages:** validated (kind, length, extra fields), capped (20/day), restricted to the child's own visible activities,
  visible only to assigned specialists/admin, marked seen by specialists only, and kept out of analytics and reports.
* **Audit:** create, read (staff and family), edit (field names only), refresh, approve, share, unshare, delete, print,
  hub reads, message create/read/seen, consent changes. A marker test confirms no report or message text is in audit details.
* **End to end:** a child completes a routine and asks for help; the specialist sees the request, reviews the case, creates,
  approves and shares a report; the parent sees only the approved family version and no specialist-addressed help request.
* **Frontend:** labels separate recorded/calculated/interpretation; family sentences offered only for parent-approved goals;
  approval needs an explicit confirmation and is disabled for a stale draft; admins are read-only; the Parent Hub has
  keyboard-operable tabs, explanations for all four permissions with a two-step withdraw, a paused message form without
  consent, and Russian/Kazakh text for every hub key.

## Browser verification (isolated demo, synthetic data)

Parent: landed on the Family hub; overview, plan, activities, reports, permissions and messages tabs worked; the seeded
report opened; Russian rendered with the draft-translation notice; no horizontal overflow at 375 px on any tab or on the
report. Specialist: the draft opened with all nine sections and labels (no overflow at 375 px); a family summary was
typed, saved, approved and shared through the UI; the parent then saw the second report; stopping sharing removed it on
the next request (direct URL 404); another child's hub 404; staff report endpoint 403 for the parent. The numbers in the
report (51 due, 44 completed, 7 not completed, 3 overdue) match the Intelligence page and the database.

## Not tested / known limitations

* No server-side PDF; printing was verified through the print stylesheet and the print button wiring, not on a printer.
* Specialist report builder and Intelligence pages are **English only**; the Family hub is translated but the Russian and
  Kazakh text is an **assistant-written draft with no native-speaker review**. Both remain release requirements together
  with the adult-page localization already listed above.
* Free text written by specialists is not screened for diagnoses or treatment advice (the form warns; generated text is clean).
* Parent messages have no reply or notification; the family sees only "seen by the team".
* Report evidence selection is fixed per draft; a correction after approval needs a new report.
* Parent portal pages were not tested with a screen reader; keyboard tab navigation is tested.
* Seeded report text and parent messages are in English although the hub is translated.
* Pre-existing, unchanged: `alembic upgrade head` has not been run on the real `backend/birge.db` (needs a backup first);
  pre-existing Ruff findings in older migrations; Phase-4 thresholds were chosen without specialist input.

---

# Adult-page localization (en/ru/kk), documentation and final verification

Docs written in this step: [CHILD_SPACE.md](CHILD_SPACE.md), [AI_SAFETY.md](AI_SAFETY.md), [LOCALIZATION.md](LOCALIZATION.md). They describe the implemented, rule-based behaviour only; no LLM, clinical validation, legal compliance, native review or production readiness is claimed anywhere. Nothing is pushed or deployed.

## Implemented in this step
* Every adult page now uses the shared dictionaries (`frontend/src/locales`): dashboard, cases list and new-case form, case overview and manage-team dialog, all case tabs (plan and goals, milestones, activities, observations, progress, consent, family messages), Specialist Intelligence (charts, insights, review dialog, drafts), report list and report builder (including approval and sharing dialogs), print summary, activities, people, audit, app shell, shared UI (loading, retry, modal, tabs), and API error fallbacks. About 880 keys in total.
* Status, consent and audit-action codes are mapped to keys centrally (`lib/format.ts`).
* Server-built sentences (dashboard events and review reasons, progress notice, insight titles/summaries/caveats, evidence labels, definitions, notices, AI-status message, comparison note, draft label) follow `Accept-Language` through `app/i18n.py` and `app/narrative_catalog.py`. Numbers, keys and evidence references do not change with language.
* Report snapshots stay language-independent on purpose (their fingerprint decides staleness), so report content is translated on the frontend from codes and the frozen free text stays as written.
* Adult pages show a visible "draft translation, not reviewed by a native speaker" notice whenever the language is not English.
* Language switching remounts the page (no stale-language content); the account preference is saved to the account and wins on sign-in.

## Automated results (final run)
| Check | Result |
|---|---|
| Backend `pytest` (full suite) | **249 passed**, 0 failed (241 before, plus 8 new) |
| Backend Ruff check / format on `app` and `tests` | clean / clean |
| Frontend Vitest (full suite) | **98 passed** in 11 files (73 before; 25 new in `adult-localization.test.tsx`) |
| `tsc --noEmit`, ESLint | clean, clean (0 warnings) |
| `next build` (production build used by the demo scripts) | compiles; all routes built |
| Original `backend/birge.db` | SHA-256 `70efc7cb…8b30`, identical before and after; still at migration 0002; `alembic upgrade head` was NOT run on it |

Ruff over the whole backend directory (`ruff check .`) still reports the pre-existing findings in `alembic/env.py` and migrations 0001/0002. The frontend has no Prettier configuration or format script; formatting is not enforced there (running Prettier unconfigured would reformat 58 existing files, so it was not run).

New tests: `adult-localization.test.tsx` renders every adult route in ru and kk and fails if any English dictionary sentence of three or more words appears (visible text, aria-labels, placeholders, titles); checks that every `t("…")` key used in source exists, that no ru/kk string equals the English one (except an allow-list), and that dynamic key families are complete. `test_server_localization.py` (8) checks that template translations exist with matching placeholders, that intelligence/dashboard/progress text follows `Accept-Language` while structure, numbers and evidence references stay identical, that review keys do not depend on language, and that the "not AI-generated" statement survives translation.

## Browser verification (isolated demo database, production build, synthetic data)
Run on `backend/demo.db` only (API :8001, web :3001); stopped afterwards.
* **Specialist (ru):** dashboard, case page, Intelligence, reports list, print summary, activities: no raw keys; the only English text left is seeded user content (observations, goal and task titles, the report title "Working draft (private)", the organization name). Draft-translation notice visible.
* **Administrator (kk):** dashboard, people, audit, cases: no raw keys and no English sentences.
* **Parent (kk):** Parent Hub with its own draft-translation notice; **child (ru):** Child Space home, Milo "what now" returns the Russian template with the child's own task, a Russian distress phrase gets the trusted-adult route and `offer_help`.
* **375 px:** no horizontal overflow on the parent hub, specialist dashboard, case page, Intelligence, reports list and activities; child home laid out correctly with the bottom navigation.
* Not every adult route was clicked through by hand in every language and role: the full route-by-language matrix (including all case tabs, dialogs, and the English-leak check) is covered by the automated test above; the browser pass above was a sample.
* The complete Child → Specialist → Parent flow, consent withdrawal and report-sharing revocation are covered by existing automated tests that still pass (`test_child_to_specialist_to_report_to_parent`, `test_withdrawing_*`, `test_sharing_can_be_withdrawn_and_is_audited`, `test_draft_and_unshared_reports_are_invisible_to_parents_until_shared`, and the Child Space lock-out tests). They were not re-driven by hand in the browser in this step; the earlier phase's browser pass of sharing and unsharing is recorded above.

## Known limitations (this step)
* **Not translated:** specialist- and parent-written free text; seeded demo content; the body of deterministic drafts and text frozen in report snapshots (a note on the page says so); `app/layout.tsx` metadata; some unexpected API validation details; native browser widgets.
* **Not guaranteed by the leak test:** it only finds strings that exist in the dictionaries. A string hard-coded in a component and never added to a dictionary is not detected automatically; one such pass was made manually by scanning the rendered pages above, which is not exhaustive.
* Kazakh dates from the browser's Intl data render with unusual month abbreviations (e.g. "М12 9") on some builds; this needs native review.
* Kazakh sentences with inserted names or numbers cannot inflect the inserted word.
* Screen-reader testing, real-device testing and usability testing with children, parents or specialists have not been done.
* PostgreSQL remains untested.

## Items requiring native-speaker review
All `ru.ts` / `kk.ts` strings (consent, privacy, withdrawal and sharing wording first); `app/narrative_catalog.py` and templates in `app/i18n.py`; Milo replies, disclosure and keyword lists; terminology consistency; Kazakh inflection and date formatting. Full list: [LOCALIZATION.md](LOCALIZATION.md).

## Production migration prerequisites (none of this has been done)
1. Back up `backend/birge.db` (and verify the copy). The real database is at migration **0002**; **0003–0006 are pending** and all are additive.
2. Rehearse on a copy: `alembic upgrade head`, `alembic check`, `PRAGMA integrity_check`, and the downgrade/upgrade round trip.
3. Only then run `alembic upgrade head` on the real database, in a maintenance window, and keep the backup.
4. Decide on PostgreSQL for any multi-user deployment (untested here) and set a real `BIRGE_SECRET_KEY`; demo mode (`BIRGE_DEMO_MODE`) must be off.
5. Native review of ru/kk text, an independent security and privacy review, legal review for Kazakhstan, and a safeguarding procedure for help requests are required before real children's data is used.

---

# Release preparation pass (baseline `0d47748`)

No features were added. Nothing is pushed or deployed. `backend/birge.db` was never modified (SHA-256 `70efc7cb…8b30` before and after; still at migration 0002; `alembic upgrade head` was not run on it).

## 1. Kazakh date formatting
**Cause.** The browser used for testing (the embedded Chromium build) has no Kazakh month names in its ICU data, so `Intl.DateTimeFormat("kk-KZ", {month:"short"})` returns the numeric placeholder `M12` ("М12 9"). Node's full-ICU prints correctly (`2026 ж. 9 жел.`), so the fault is in the runtime's locale data, not in the identifiers (`en-GB`, `ru-RU`, `kk-KZ`) or options.
**Fix** (`frontend/src/lib/format.ts`). Formatting still goes through `Intl`; only when the Kazakh result has no real month name does a 12-entry abbreviated-month table fill in, in the same word order as CLDR (`2026 ж. 9 жел.`, `9 жел., 18:27`). No month names are hardcoded for English or Russian. Almaty time and date-only (UTC noon) handling are unchanged.
**Regression tests** (`format.test.ts`): EN/RU/KK date and date-time output; all 12 Kazakh months contain letters; Almaty midnight stays on the right day; a mocked ICU that prints `M12` falls back correctly.
Browser re-check after the fix: Kazakh audit, consent history and parent hub show `9 жел., 18:48`.

## 2. Hardcoded-string audit
Method: a script over every `.tsx` (JSX text, `placeholder`/`title`/`aria-label`/`alt` attributes, `alert`/`confirm`/error calls), a regex search for capitalised English literals in all `.ts`/`.tsx`, and a comparison of every `detail=` string raised by the API with the server catalog.
Found and fixed:
* Child reminders list `aria-label="reminders"` → `child.reminders` (en/ru/kk).
* Browser tab title was English only → `app.title` per language (set after Next applies its metadata; there is a brief English title before hydration).
* **23 API error messages had no ru/kk translation** (report approval/sharing/edit rules, message limit, consent for messages, "not found" variants, stale-draft message, selection errors). Added to the server catalog; two f-string messages became fixed strings so they can be translated. A new test fails if any static `detail="…"` lacks both translations.
* Layout defect found in the browser: an off-screen `sr-only` span in table headers widened the page at 375 px (`/people`, also `/audit`, `/cases`) because the scroll wrapper was not a positioning context. The wrappers are now `relative`; overflow is gone.
Intentionally left in English: user-written text (goals, plans, observations, feedback, family messages, specialist notes); seeded demo records and the organization name; the body of deterministic drafts and everything frozen in a report snapshot (including evidence labels such as "Morning routine (due 2026-12-02, pending)" in approved reports); form field identifiers in validation lists (the message is translated, the field name such as `content` is the API name); audit `detail` keys/values (technical, e.g. `count: 2`); the brand name; the language names in the language selector; the example case code placeholder `BRG-0006`; the `useAuth must be used inside AuthProvider` developer error.
Limit of the method: the scan finds string literals, not text assembled at run time from several fragments.

## 3. Browser verification (isolated demo database, production build, synthetic data)
Language persistence was checked by changing the language, reading `/auth/me` (`language` saved on the account) and reloading. Date formatting, consent messages and errors were checked in every language that was open. "Sample" means a scan for raw keys, English sentences and numeric month placeholders.

| Role | EN | RU | KK |
|---|---|---|---|
| Admin | audit | dashboard, case + consent tab, audit | people, audit, case page, consent tab (withdrew portal consent in the UI; regrant checked), cases |
| Specialist | Intelligence | (earlier pass) dashboard, case, Intelligence, reports, print summary, activities | Intelligence, reports, approved report builder, then 375 px dashboard/case/Intelligence/report/help |
| Parent | hub at 375 px | hub, reports tab, shared report | hub with the paused-consent message; 375 px hub |
| Child | home | Child Space home, Milo "what now" and a distress phrase (earlier pass) | Milo, stars; 375 px home, Milo, stars |

* **Consent and revocation (live):** withdrawing parent-portal consent showed the localized "paused" notice in KK and returned 403 with the message in en/ru/kk; re-granting restored the hub. Withdrawing `child_space_access` returned 403 in en/ru/kk and re-granting restored it. Un-sharing the approved report returned 404 "Отчёт не найден" to the parent and removed it from the hub; re-sharing restored it.
* **Errors:** a 422 posted in Russian returned translated field messages ("Недопустимое значение", "Слишком короткое значение").
* **375 px:** no horizontal overflow on any page listed above after the `relative` fix (admin people/cases/audit re-measured at 375).
* **Not covered by hand:** every route × every language × every role was not opened (for example specialist EN dashboard/activities, parent EN/KK report page, child RU/EN task detail). The automated route matrix (`adult-localization.test.tsx`) covers all adult routes in ru and kk. No screen-reader or real-device testing.

## 4. Final regression (exact results)

| Check | Result |
|---|---|
| Backend `pytest` (full suite) | **250 passed**, 0 failed (249 + 1 new: error-message translation guard) |
| Frontend Vitest (full suite) | **103 passed** in 11 files (98 + 5 new date tests) |
| Ruff check / format check on `app`, `tests`, `scripts` | clean / clean (55 files) |
| `tsc --noEmit` | clean |
| ESLint | clean |
| `next build` | compiles; 15 static pages generated |
| `scripts/migration_rehearsal.py` on a copy of `backend/birge.db` | ALL CHECKS PASSED (below) |

## 5. Database safety: rehearsal of migrations 0003–0006
The documented sequence (backup with SQLite's online-backup API, verify, migrate, check, restore) is in [DEPLOYMENT.md](DEPLOYMENT.md#upgrading-an-existing-database-from-revision-0002-to-0006-backup-rehearsal-migrate-restore). It was rehearsed only on copies with `scripts/migration_rehearsal.py`, which opens the source read-only:
backup `integrity_check` ok and `foreign_key_check` empty (source at 0002, 15 tables) → upgrade copy to **0006** → `alembic check` clean → `integrity_check` ok, `foreign_key_check` empty → row counts of all existing tables unchanged → downgrade to 0002 and upgrade again → integrity ok → restoring the backup is byte-identical and back at **0002** → a fresh empty database reaches 0006, `alembic check` clean, integrity ok → source file hash unchanged. The documented backup commands were also run on a scratch copy (backup created, hash printed, `[('ok',)]`).
Prerequisites before migrating the real database (not done): stop all processes using it; take and verify a backup as documented; rerun the rehearsal on that day's file; run `alembic upgrade head` and verify (`current` = 0006, `alembic check`, integrity); keep the backup; restore by copying it back (do not rely on `downgrade` in production). PostgreSQL is untested; a real `BIRGE_SECRET_KEY` is required and `BIRGE_DEMO_MODE` must be off.

## 6. Remaining limitations and translation-review requirements
* Unchanged from the previous section: Russian/Kazakh text is an assistant-written draft needing native review (consent, privacy, withdrawal and sharing wording first; server narrative catalog and templates; Milo replies and keywords; terminology; Kazakh inflection around inserted names/numbers; the 12 Kazakh month abbreviations in the fallback table).
* The page title shows English for a moment before hydration in ru/kk.
* The embedded-browser ICU gap is handled for Kazakh dates only; other Intl output (numbers, relative time) was not found to be affected.
* No independent security, privacy or legal review; no accessibility testing with assistive technology; no testing with children, parents or specialists; PostgreSQL untested.
* The string audit cannot find text assembled from fragments at run time; the leak test only knows dictionary strings.

---

# Phase 7: Milo with a language model

**Live AI status: UNVERIFIED.** No provider key was configured, so no real provider call was made. The provider adapter (Anthropic Messages API, default model `claude-haiku-5-5`) is verified only against mocked HTTP. Design and risks: [AI_SAFETY.md](AI_SAFETY.md).

| Part | Kind |
|---|---|
| Free-text chat answers (when `BIRGE_MILO_PROVIDER` + `BIRGE_MILO_API_KEY` set) | Real LLM, unverified live |
| Buttons (What now, My day, Explain, Choose, Encourage) | Deterministic templates, no model |
| Distress / medical / personal data / dependency / injection replies | Deterministic safety fallback, model never called |
| No provider or provider failure | Built-in reply labelled "Built-in answer (not AI)" |

**Configuration:** `BIRGE_MILO_PROVIDER` (`anthropic`), `BIRGE_MILO_API_KEY`, `BIRGE_MILO_MODEL`, `BIRGE_MILO_TIMEOUT_SECONDS` (12), `BIRGE_MILO_MAX_OUTPUT_TOKENS` (300), `BIRGE_MILO_RATE_PER_MINUTE` (10), `BIRGE_MILO_RATE_PER_DAY` (150). Documented in `backend/.env.example`; the key is never sent to the browser.

**Results:** backend `pytest` **339 passed** (250 earlier + 89 new in `test_milo_ai.py`; audit assertion in `test_milo.py` updated for the new `source` field); Vitest **115 passed** (103 + 12 in `milo-chat.test.tsx`); Ruff check and format check clean; `tsc --noEmit` clean; ESLint clean; `next build` compiles. `backend/birge.db` hash unchanged.

**Covered by tests (mocked provider):** request minimisation (no names, e-mails, case codes, phones, ids), no raw message persistence or logging (all tables and logs scanned), consent and child isolation, injection and distress/medical/personal-info stopped before the provider in en/ru/kk (incl. spaced-out letters), model flags, output validation, provider errors/timeouts/malformed output, rate limits (429 + Retry-After, localized), oversized input, adapter error mapping, key never in responses or logs.

**Browser check** (isolated demo, no key, 375px, English): AI badge and explanation, "AI is switched off" note, labelled safety message, locked chat with "Ask a grown-up", no horizontal overflow. Russian/Kazakh pages were covered by Vitest only, not by browser in this phase.

**Remaining risks:** real model behaviour on children's input and its ru/kk quality unverified; identifier scrubbing is pattern-based; keyword safety is crude; provider retention is outside BIRGE's control; rate limits are per process and in memory; no clinical, legal or red-team review; ru/kk interface text awaits native review.
