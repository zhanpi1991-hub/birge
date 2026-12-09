# Analytics and reports — Specialist Intelligence (BIRGE 2.0, Phase 4)

This document describes what the Specialist Intelligence page calculates, how, and what it deliberately does **not** do,
and (from "Report builder" below) how case reports are generated, approved and shared with families.

## Principles

1. **Deterministic.** Every number comes from fixed rules in `backend/app/analytics.py`, written as pure functions over
   plain records. The same records always give the same result, and each rule is unit-tested.
2. **Evidence on every insight.** An insight carries the period it used and the list of records behind it
   (observations, activities, goals, milestone entries, plans). The UI shows them in an "Inspect" dialog.
3. **Facts, calculations and suggestions are kept apart.** Records are facts. Metrics and insights are calculations.
   Drafts are suggestions, labelled as such, and a specialist must approve them before anything is saved.
4. **No clinical claims.** The engine does not diagnose, infer psychological states, or claim improvement or decline.
   Completing tasks is not developmental achievement. Insight text is checked by a test for clinical and progress
   vocabulary. Each insight has a caveat saying what it cannot show.
5. **Nothing is changed automatically.** Reviewing an insight or approving a draft never edits a goal, plan or activity
   (asserted by a test that snapshots those tables).

## Endpoint

`GET /api/children/{id}/intelligence?from=YYYY-MM-DD&to=YYYY-MM-DD&evidence_days=21&compare=true`

* Roles: **admin** (own organization) and **assigned specialist**. Parents and children get 403; unassigned specialists
  and other organizations get 404 (existence is not revealed). Refused reads are audited as `access.denied`.
* Defaults: the last 28 days ending today. The period is inclusive, at most 366 days. Invalid ranges return 422.
* Every read is audited as `intelligence.read` with only `{from, to, observations}` (a count, never the text).

## Dates and time zones

All dates are **Kazakhstan (UTC+5) calendar dates**. Timestamps are stored in UTC and converted before bucketing, so a
completion at 18:59 UTC on 7 December counts on 7 December and one at 19:00 UTC counts on 8 December. This is tested
at the boundary, through both the engine and the API.

## Metrics (what each number means)

| Metric | Definition |
|---|---|
| Activities due | Activities whose due date is inside the period. Cancelled activities are excluded. |
| Recorded completed | Due activities with status *completed* and a completion date on or before the last day of the period. |
| On time / late | Completed on or before the due date, or after it. |
| Completed after the period | Due in the period but completed after it ended. Reported separately, never counted as completed in the period. |
| Completion rate | completed ÷ due; shown only when at least one activity was due (otherwise "n/a", never 0%). |
| Overdue now | Open activities whose due date is before today. Status history is not stored, so overdue is only meaningful *as of today*; it is bucketed by days overdue (1-3, 4-7, 8-14, 15+). |
| Period comparison | The same measures for the immediately preceding period of equal length, plus counts of observations and milestone entries. Flagged "only indicative" when either period has fewer than 5 due activities. |
| Trend chart | Due (by due date) and completed (by completion date) per day for periods up to 31 days, otherwise per Monday-start week clipped to the period. |
| Goal evidence | A goal has *recent evidence* if an observation linked to it, a milestone entry, or a completed linked activity falls within `evidence_days` before the period end. |

## Insight rules

| Type | Rule | Evidence shown |
|---|---|---|
| Recurring wording | A word of 4+ letters that appears in **3 or more different observations** in the period (repeats inside one note count once). Stop-words (en/ru/kk) and words present in ≥90% of notes (when there are 5+ notes) are ignored. Top 8. This counts wording; it does not interpret it. | The observations, with an excerpt around the word |
| Often incomplete | An activity title (normalised) due **3+ times** in the period with **50% or fewer** recorded completed | Each due entry and its status |
| Change between periods | Completion rate differs by **25+ percentage points** between this and the previous period, with **5+ due activities in each** | Both periods' due activities |
| Few recent records | An open goal on an active plan with no recent evidence (window above) | The goal and the date of its last record |
| Missing or inconsistent record | No observation in the period; active plan without review date or activities; open goal without baseline or target; open activities without due date; completed without completion time; completion earlier than creation; milestone status without a milestone entry | The affected records |

Thresholds are constants at the top of `analytics.py`. They are conservative on purpose: fewer, well-supported insights
rather than many weak ones. "No insights" is shown as "nothing met a rule's threshold", not as "nothing happened".

## Review workflow

`POST /api/children/{id}/insights/review` records a specialist's review of one insight: an optional interpretation, an
optional follow-up action and due date. `POST .../reviews/{rid}/follow-up-done` completes the follow-up.

* Only an **assigned specialist with data-processing consent** (same rule as other clinical writes; 409 without consent).
  Admins have read-only access.
* The server recomputes the insights and only accepts a key it calculated for that child and period (404 otherwise),
  and stores its own snapshot of the evidence ids, not the client's.
* Reviews are **append-only**; the latest per insight wins. If the evidence later changes, the insight is shown as
  "Records changed since review".
* Audit: `insight.review` stores only the insight type and whether a follow-up exists, never the specialist's text.

## Drafts and the AI boundary

**No AI provider is integrated.** With the default configuration every draft is assembled by fixed rules from the
recorded data and is labelled *"Calculated draft — … Not AI-generated"*. The UI says so ("No AI provider is configured").

`backend/app/ai_service.py` defines the interface a provider would implement: summarise selected observations, draft a
report section, suggest review-meeting questions. A provider that sends data off the server must subclass
`ExternalProvider`, which gives the adapter only a **de-identified payload**: the child's and family's names, the case
code, e-mail addresses and phone numbers are removed from every string, ids are dropped, and the subject is "the child".
This is tested, including that an adapter never receives the context object. `BIRGE_AI_PROVIDER` names a provider; with
a name for which no adapter exists, BIRGE says so and falls back to rule-based drafts. No adapter ships with BIRGE.

* `POST /children/{id}/drafts` (assigned specialist only) returns a draft; **nothing is stored**.
* `POST /children/{id}/drafts/approve` stores the specialist's *edited* text as a private report note
  (`shared_with_parent = false`; sharing is a separate future decision). Audited as `draft.approve` without the text.
* Drafts may be limited to chosen observations; ids that belong to another child are refused (404).

## What is excluded on purpose

* Parent feedback text and any parent notes. Administrative notes on the child profile.
* The child's own check-ins, help requests and Milo use. These are child-originated and live apart from the clinical
  record; adults can read check-ins through their own endpoint.
* Anything from other organizations or unassigned cases.

## Known limitations

* The intelligence page is English only (see the localization release blocker in `BIRGE_2_QA_REPORT.md`).
* Recurring wording is a simple word count (no stemming, no phrases); inflected forms in Russian and Kazakh count as
  different words, so themes can be missed. It cannot tell a negated mention from an affirmed one.
* Overdue is as-of-today only; past-period "open at the time" status is not recoverable.
* Reviewed insights are matched by a key (type and subject), so a review carries over to later periods and is flagged
  when the evidence differs, rather than being tied to one date range.
* Charts were checked with a screen-reader-oriented structure (roles, labels, tables) but not tested with a screen reader.


---

# Report builder (Phase 5)

Reports are built **from the same records and the same rules** as the Intelligence page (`backend/app/reports.py` reuses
`analytics.py`), so a number in a report always equals the number on the dashboard for the same period.

## Three kinds of content, always labelled

| Label | Meaning | Examples |
|---|---|---|
| **Recorded fact** | Exactly as a person entered it | observation text, milestone entries, goal status, baseline, target |
| **Calculated** | Produced by a fixed rule from those records | due/completed counts, completion rate, evidence counts, missing-evidence findings |
| **Specialist interpretation** | Written by the specialist, never generated | overall interpretation, goal progress summaries, insight reviews, limitations note, follow-up actions, the family summary |

Nothing in a report is AI-generated, and the interface says so. The Phase 4 draft helper can still be used to prepare
wording, but a report contains only what the specialist typed or approved.

## Content

Activity statistics, goals with baseline/target/status and per-goal evidence counts, selected observations and milestone
entries, **reviewed** insights only (with the specialist's interpretation; unreviewed ones are only counted), a
**Missing evidence** section (no observations, goals without recent records, goals without a baseline or target, no
activities due, plus the data-gap rules), fixed limitations, the specialist's interpretation and follow-up actions, and a
family version. A missing item is listed as missing; there is no filler text. A goal without a family sentence shows "no
summary written yet" to parents rather than a generated one.

Follow-up actions are free text written by the specialist; the form says they are about recording, review and
communication and must not contain diagnoses or treatment. The system cannot verify that, so it is a specialist
responsibility (see limitations).

## Workflow and states

1. **Create a draft** (`POST /children/{id}/reports`): choose the period, goals, observations/milestones and reviewed
   insights. Every id is checked against this child's own records (another child's id is refused with 422). Choices left
   untouched follow new records on refresh; explicit choices are kept.
2. **Edit** (`PATCH /reports/{id}`): the specialist's own text only. The generated facts and metrics cannot be edited.
3. **Refresh** (`POST /reports/{id}/refresh`): re-reads the records, keeps the specialist's text. A draft whose records
   changed since generation is flagged **stale** (fingerprint of the generated content) and **cannot be approved** until
   refreshed and reviewed again.
4. **Approve** (`POST /reports/{id}/approve`, explicit `confirm`): freezes the report. At approval the **family content**
   is computed once from an allow-list and stored; it never changes afterwards. Sharing needs a non-empty family summary.
5. **Share / stop sharing** (`POST /reports/{id}/sharing`): a separate, reversible decision. Stopping takes effect on the
   parent's next request.
6. **Print / save as PDF**: the browser's print dialog with a print layout (controls hidden, text shown as plain text,
   a "DRAFT — not approved" line on drafts). A server-side PDF generator was not added (no new dependency); printing is
   logged with `POST /reports/{id}/print-log`.

## Who can do what

| | Author (assigned specialist) | Other assigned specialist | Admin (same org) | Parent | Child | Other org / unassigned |
|---|---|---|---|---|---|---|
| Create, edit, refresh, approve, delete draft | yes (needs data-processing consent) | no | no | no | no | no |
| Read a **draft** | yes | 404 | 404 | 403 | 403 | 404 |
| Read an **approved** report | yes | yes | yes (read-only) | 403 (family endpoint only) | 403 | 404 |
| Share / stop sharing | yes (needs consent) | yes (needs consent) | 403 | 403 | 403 | 404 |

Withdrawn data-processing consent stops authoring and sharing at once (409). Closed cases are read-only.

## Audit

`report.create`, `report.read` (also for a parent, with `audience: family`), `report.edit` (field **names** only),
`report.refresh`, `report.approve` (whether it was shared), `report.share`, `report.unshare`, `report.delete`,
`report.print`, `access.denied`. Report text is never written to the audit log.

## What the family can see (`family_content`)

Only: title, period, approval date and approver, the family summary, the activity count (due/completed/rate) over
activities tied to goals **approved for parents** (or to no goal), the goals approved for parents with their status,
linked-activity counts and the family sentence, follow-ups the specialist ticked "Family can see", and fixed limitation
statements. Never: observations, insights, interpretations, internal goal summaries, the limitations note, goals not
approved for parents, parent messages, other families' data. A test plants a marker in every internal field and asserts
it is absent from the family payload.

---

# Parent Hub (Phase 6)

`backend/app/routers/family_hub.py`. Every route is parent-only and goes through the same portal-consent gate as the rest
of the product, evaluated on **every request**, so withdrawing consent closes the hub immediately.

| Endpoint | Purpose |
|---|---|
| `GET /family/children` | The parent's own linked children with their four consents and recent consent history. Works even when portal consent is withdrawn, so it can be switched back on. |
| `GET /family/children/{id}/hub` | Approved plan, goals approved for parents (with linked-activity progress), activities and completion history, 28-day counts, shared reports, help requests addressed to parents, the parent's own messages, specialist names, `last_updated`. Audited as `family.hub.read`. |
| `GET /family/children/{id}/reports/{rid}` | A report's frozen family content. 404 unless approved **and** shared. |
| `POST /family/children/{id}/messages` | An observation, feedback or question for the assigned specialists (max 2,000 characters, optional activity). Needs portal and data-processing consent; 20 per day per child. Audited without the text. |
| `POST /children/{id}/consents` (existing) | Grant or withdraw one of the four permissions; each change is a new audited record. |

Staff side: `GET /children/{id}/family-messages` (assigned specialists and the organization's admin; audited
`family.message.read`) and `POST …/family-messages/{mid}/read` (assigned specialist; audited `family.message.seen`).
Messages are not part of observations, analytics or reports, and never change a plan.

`last_updated` is the most recent change among the plan, the goals and activities the parent can see, shared reports and
help requests. Parent **feedback on activities**, specialist notes (`ReportNote`) and milestone note text are not shown
in the hub.

## Consent explanations

The Permissions tab states, per permission, what it enables and what happens if it is withdrawn (data processing, family
access to the hub, child space, Milo). Effects are real and tested: withdrawing child-space consent locks the child out
on the next request; withdrawing portal consent empties the hub; withdrawing data-processing consent stops specialist
writes, reports and parent messages.

## Localization

The Parent Hub and the family report view are fully available in English, Russian and Kazakh (about 100 keys in
`frontend/src/locales`). The Russian and Kazakh text is a **draft by the assistant and has not been reviewed by a native
speaker**; the hub shows a notice in those languages and a test fails if any hub key is left untranslated. The specialist
report builder is English only, like the other specialist pages. Text written by specialists appears in whatever
language they wrote it.

## Known limitations (Phases 5 and 6)

* No server-side PDF. Printing relies on the browser; layout was checked in the print stylesheet, not on a physical printer.
* Free text (follow-ups, summaries, interpretation) is not screened for diagnoses or treatment advice; the form warns, and
  reviewing is the specialist's responsibility. The generated parts contain no such wording (tested).
* The report's selection of evidence is fixed at creation; to change it, create a new draft.
* Approved reports cannot be amended; a correction means a new report (and stopping sharing the old one).
* A report's family numbers count activities, not outcomes; they are labelled as such, but a parent may still read them as progress.
* Parent messages have no reply channel and no notification; specialists see them on the case page.
* Admins can read approved reports and parent messages for their organization (audited).
* The hub shows names of assigned specialists to parents.
