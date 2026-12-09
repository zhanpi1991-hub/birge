# Demo guide

All accounts and records are synthetic. Password for every account: **`BirgeDemo2026!`** (a *public test credential* published for local demos; never reuse it).

## Run the demo in an isolated environment (recommended)
The scripts in `scripts/` run a **separate throwaway database** (`backend/demo.db`, git-ignored) with the API on **:8001** and the web app on **:3001** (a production build, so no development overlays). They never touch `backend/birge.db` or anything running on :8000 / :3000. Prerequisites: `backend/.venv` created and `pip install -r requirements.txt` done; `npm ci` done in `frontend/`.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\demo-reset.ps1   # migrate + load pristine synthetic data into demo.db
powershell -ExecutionPolicy Bypass -File scripts\demo-start.ps1   # start API :8001 and web :3001 (first run builds the frontend)
powershell -ExecutionPolicy Bypass -File scripts\demo-stop.ps1    # stop only the demo servers
```
Then open <http://localhost:3001/login>. **Restore a clean state** (after rehearsing or if someone changed data): run `demo-reset.ps1`; servers can stay running. The pristine dataset shows exactly: *Active cases 4 · Specialists 2 · Active plans 2 · Pending 7 · Overdue 3 · Completion 42%*.

If you launch these from an automated tool whose output pipe waits for child processes, the tool may appear to hang after the servers are already up; in a normal terminal the script returns. Logs: `.demo-api.log`, `.demo-web.log` (git-ignored).

### Manual equivalent
```powershell
cd backend
$env:BIRGE_DATABASE_URL = "sqlite:///./demo.db"
.venv\Scriptslembic upgrade head
.venv\Scripts\python -m app.seed --reset --yes
$env:BIRGE_CORS_ORIGINS = "http://localhost:3001,http://127.0.0.1:3001"
.venv\Scripts\python -m uvicorn app.main:app --port 8001
# second terminal
cd frontend
$env:BIRGE_API_URL = "http://127.0.0.1:8001"; npm run build; npm run start -- -p 3001
```
`--reset` deletes all data in the configured database: it prints the target and asks you to type `RESET` (`--yes` skips the prompt) and refuses to run when `BIRGE_ENVIRONMENT=production`. If you serve the app on another origin, add it to `BIRGE_CORS_ORIGINS` or writes return 403.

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
   - As Madina, open `http://localhost:3001/cases/2` — the API answers 404 (not found / not accessible); `…/audit` → access denied.
   - As `aliya@birge.demo`: the plan is hidden until she records **portal access** consent in the Consent tab.
   - As `admin@other.demo`: sees only `BRG-9001`; none of the first organization's data.
10. Back as admin: *Audit log → Access denied* shows the attempts.

## Seeded scenarios
- **BRG-0001** — rich case: 4 goals (one with a documented milestone, one past its review date, one draft not shared with parent), 8 activities (completed with parent feedback, overdue, cancelled), 3 observations.
- **BRG-0002** — plan with goal flagged *needs review* and 2 overdue activities.
- **BRG-0003** — draft plan; parent portal consent pending.
- **BRG-0004** — intake only; no parent, no data-processing consent yet.
- **BRG-0005** — paused case with an on-hold plan; shares parent Timur with BRG-0002.


## BIRGE 2.0: the connected journey (about 6 minutes)
Data for this walkthrough is created by `demo-reset.ps1` (synthetic; BRG-0001 only).
1. **Child** (`child.a@birge.demo`, demo switcher "Child"): complete a routine, then use "Ask a grown-up" and choose a person. No free text is sent.
2. **Specialist** (`aigerim@birge.demo`): *Help requests* shows the request (acknowledge it). Open BRG-0001 → **Intelligence**: counts, trend, insights with their records; inspect an insight and mark it reviewed with your own interpretation (nothing else changes). The case *Overview* also lists **Messages from the family**.
3. Case → **Reports**: the seeded *Working draft (private)* is visible only to its author; the administrator does not see it. Open it, read the labels (Recorded fact / Calculated / Specialist interpretation) and the *Missing evidence* section, write a family summary and a sentence for an approved goal, tick the follow-up as family-visible, then **Review and approve** (confirm, and choose whether to share). Try *Print / save as PDF*.
4. **Parent** (`madina@birge.demo`, lands on the **Family hub**): overview, support plan (approved goals only), activities and completion history, **Reports** (only approved and shared ones: open the seeded one), help requests with status, **Permissions** (read what each does, withdraw one, see its effect), and **Message the team**.
5. Back as the specialist: *Stop sharing* on a report; the parent can no longer open it on the next request. Withdraw *Family access* as the parent: the hub shows nothing until it is switched back on.
6. Switch the language to Russian or Kazakh as the parent: the Family hub is translated (draft translations, flagged on screen).
Isolation: `madina@birge.demo` gets 404 for any other child's hub or report, and 403 on every staff report endpoint.


## Languages in the demo
Use the language selector (top right, also on the sign-in page) to switch between English, Русский and Қазақша. The choice is saved to the signed-in account, so each demo account keeps its own language. In Russian and Kazakh every adult page shows a notice that the translation is a **draft not yet reviewed by a native speaker**. Text typed by people (observations, goal titles, messages) and the seeded demo records stay in English; that is expected. Suggested check: sign in as `aigerim@birge.demo`, switch to Русский, open *My cases → BRG-0001 → Intelligence*, then sign in as `madina@birge.demo` and switch to Қазақша to see the Parent Hub.
