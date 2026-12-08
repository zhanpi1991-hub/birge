# Validation hypotheses

## 1. What is verified, and what is not

**Verified (engineering facts, with evidence in the repository's automated tests and audit notes):**
- The application runs locally and all three roles can sign in and use their screens.
- Authorization, organization isolation, consent gating, progress calculations and report/dashboard consistency behave as described, **on SQLite, with synthetic data**.
- Task completion never changes a goal's documented status.

**NOT verified (everything about people and the market):**
- **No interviews, surveys, pilots, testimonials, letters of intent or outcome data exist.** Nothing in this repository claims otherwise.
- No clinical or educational effectiveness has been measured or is claimed.
- No legal or regulatory review has taken place; no compliance with Kazakhstan law is claimed.
- PostgreSQL compatibility is unproven.

## 2. Hypotheses (all untested)
| # | Hypothesis | Evidence that would confirm | Evidence that would refute | Status |
|---|---|---|---|---|
| H1 | Specialists lose time/continuity because plans, goals and notes are scattered | Several specialists independently describe repeated lost context or re-asking for information | Specialists already share one reliable record | Untested |
| H2 | Parents are unsure what to do at home and cannot easily report back | Parents describe confusion or no feedback channel | Parents say current communication is sufficient | Untested |
| H3 | Coordinators cannot easily see overdue follow-ups and upcoming reviews | Coordinators describe manual spreadsheet tracking | Existing systems already provide this | Untested |
| H4 | Separating task completion from documented milestones matches specialist thinking | Specialists endorse it unprompted or after demo | Specialists want a combined score | Untested |
| H5 | Families will accept a portal and understand two consent types | Parents explain the consent choices back correctly | Confusion, refusal | Untested |
| H6 | Pseudonymous profiles are enough for coordination | Organizations confirm case codes suffice | They require full identity data in the tool | Untested |
| H7 | Kazakh/Russian UI is required for adoption | Users cannot work in English | English acceptable | Untested |
| H8 | Organizations would pilot such a tool | Written pilot interest | No interest | Untested |

## 3. Interview guide (ask; do not lead; record answers verbatim; never fabricate results)
Obtain informed consent for the interview itself; do not collect children's identifying details.

**Specialists (speech-language, special educators, psychologists in inclusive education)**
1. Walk me through the last child you supported: who else was involved and how did you stay in sync?
2. Where do plans, goals, observations and home tasks live today? What breaks or gets lost?
3. How do you decide a goal has been achieved? What evidence do you use? How do you record it?
4. What do you send parents between sessions? How do you learn whether they did it?
5. How much time do review meetings take to prepare? What do you wish you had at hand?
6. What would you refuse to write in a shared system? Who must never see it?
7. If you saw task completion and documented milestone status shown separately, what would you think?
8. What would make you stop using a tool like this after a week?

**Parents / guardians**
1. Describe a normal week of supporting your child at home. How do you know what to practice?
2. How do you hear about your child's plan and goals today? What is unclear?
3. How do you tell the specialist how things went? What is hard about that?
4. What information about your child are you comfortable sharing in a tool, and with whom?
5. (Show the consent screen.) In your own words, what are you agreeing to? What worries you?
6. What language would you want it in? On which device?
7. What would make you not use it?

**Administrators / coordinators**
1. How do you know which cases need attention this week? How do you find overdue follow-ups?
2. How do you report to your own management or funders today?
3. What approvals or legal checks would a pilot need? Who decides?
4. What would a minimum viable pilot look like (cases, specialists, duration)?

## 4. Proposed pilot success measures (proposals, to be agreed with the pilot organization)
Time to prepare a review; share of assigned home activities with parent feedback; share of goals with an up-to-date documented status; qualitative specialist and parent satisfaction. No target values are claimed.
