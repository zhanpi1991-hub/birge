# Demo guide

All accounts and records are synthetic. Password for every account: **`BirgeDemo2026!`** (a *public test credential* published for local demos; never reuse it).
Reset the database to the starting state at any time: `.venv\Scripts\python -m app.seed --reset` (from `backend/`). **This deletes all data in the configured database**: it prints the target and asks you to type `RESET` (add `--yes` to skip the prompt in a script). It refuses to run when `BIRGE_ENVIRONMENT=production`.

| Role | Email |
|---|---|
| Administrator | admin@birge.demo |
| Specialist (Aigerim) | aigerim@birge.demo |
| Specialist (Daniyar) | daniyar@birge.demo |
| Parent (Madina — BRG-0001) | madina@birge.demo |
| Parent (Timur — BRG-0002, 0005) | timur@birge.demo |
| Parent (Aliya — BRG-0003, consent pending) | aliya@birge.demo |
| Second organization admin | admin@other.demo |

## Suggested 8-minute walkthrough
1. **Administrator** (`admin@birge.demo`) — *Dashboard*: all numbers come from records (4 active cases, 2 specialists, 2 plans, 7 pending, 3 overdue). Note "Cases requiring review" with reasons.
2. *Cases → New case*: create `BRG-0100`, tick a specialist and a parent. Open the case → *Consent* tab → record **data processing** consent (a specialist cannot create a plan before this).
3. *Audit log*: show the events just created. Filter "Consent".
4. **Specialist** (`aigerim@birge.demo`) — *My cases* shows only assigned cases (BRG-0002 is not visible). Open `BRG-0100` → *Plan & goals* → *Create support plan* → add a goal ("Share with parent" on).
5. Open `BRG-0001` → *Plan & goals*: show baseline, target, milestone history. **Document milestone** on "Follows two-step classroom instructions". Point out the note that completing activities does not change milestone status.
6. *Activities* tab → *New activity*: assign to Madina with a due date and a related goal. *Observations* → *Record observation*.
7. **Parent** (`madina@birge.demo`) — *My child* shows only BRG-0001. *Support plan*: only goals approved for sharing are visible (the draft "Requests a break using a card" is hidden). *Activities*: **Mark completed** and **Add feedback** on the new activity.
8. Back as the **specialist**: the activity shows completed and the parent's feedback. *Progress* tab: completion rate, weekly chart and counts updated; milestone status unchanged. Click *Generate report* → *Print / save as PDF*.
9. **Isolation demos**
   - As Madina, open `http://localhost:3000/cases/2` — the API answers 404 (not found / not accessible); `…/audit` → access denied.
   - As `aliya@birge.demo`: the plan is hidden until she records **portal access** consent in the Consent tab.
   - As `admin@other.demo`: sees only `BRG-9001`; none of the first organization's data.
10. Back as admin: *Audit log → Access denied* shows the attempts.

## Seeded scenarios
- **BRG-0001** — rich case: 4 goals (one with a documented milestone, one past its review date, one draft not shared with parent), 8 activities (completed with parent feedback, overdue, cancelled), 3 observations.
- **BRG-0002** — plan with goal flagged *needs review* and 2 overdue activities.
- **BRG-0003** — draft plan; parent portal consent pending.
- **BRG-0004** — intake only; no parent, no data-processing consent yet.
- **BRG-0005** — paused case with an on-hold plan; shares parent Timur with BRG-0002.
