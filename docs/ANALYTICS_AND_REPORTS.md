# Analytics and reports — Specialist Intelligence (BIRGE 2.0, Phase 4)

This document describes what the Specialist Intelligence page calculates, how, and what it deliberately does **not** do.
Report building (Phase 5) and the Parent Hub (Phase 6) are not implemented yet; the draft/approval mechanism described
here is what they will build on.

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
