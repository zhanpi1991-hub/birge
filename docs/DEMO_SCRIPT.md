# BIRGE — 5-minute demonstration script

Setup (before judges arrive): run `scripts\demo-reset.ps1` then `scripts\demo-start.ps1` (see [DEMO_GUIDE.md](DEMO_GUIDE.md): isolated database, API :8001, web :3001). Open <http://localhost:3001/login>, with a second private window ready for the parent. Password for all accounts: `BirgeDemo2026!` (public test credential for synthetic demo data; never reuse it). All data is synthetic. The script changes data (new case, milestone, activity, feedback): after a rehearsal run `scripts\demo-reset.ps1` again.

## 0:00 — Hook (20 s)
"Support for a child involves a specialist, a parent and a coordinator, but their plan usually lives in separate documents and chats. BIRGE gives them one shared plan. This is a hypothesis we are validating; today I will show the product, not claim results."

## 0:20 — Administrator: the whole organization (45 s) — `admin@birge.demo`
- **Dashboard:** point at *Active cases 4 · Specialists 2 · Active plans 2 · Pending 7 · Overdue 3*. "Every number is computed from database records; nothing is hard-coded."
- **Cases requiring review:** BRG-0001 and BRG-0002, each with the reason (plan review within 14 days, goal past its review date, goal flagged for review).
- **Cases → New case:** create `BRG-0100`, tick a specialist and a parent. Open it → **Consent** tab → record *data processing* consent. "No plan content can be written until consent is granted."

## 1:05 — Specialist: plan, goals, assignment (75 s) — sign out, `aigerim@birge.demo`
- *My cases*: only her three cases. (BRG-0002 is not listed.)
- Open **BRG-0001 → Plan & goals**: goal with baseline, target milestone, review date, milestone history; one goal is marked *Not shared with parent*.
- **Document milestone** on "Follows two-step classroom instructions" with a note. Say: "Milestone status changes only when a specialist documents it, with evidence."
- **Activities → New activity**: assign to Madina (parent), pick the goal, due date.

## 2:20 — Parent: the family view (60 s) — private window, `madina@birge.demo`
- *My child* shows only BRG-0001. **Support plan**: the unshared draft goal is invisible; there is no Observations tab.
- **Activities**: *Mark completed* on the new activity, then *Add feedback* ("went well, needed one repeat").

## 3:20 — Progress engine: three separate signals (50 s) — back as the specialist
- Open the activity: completion time and Madina's feedback are visible.
- **Progress tab:** completion rate and weekly chart moved (task completion); **goal status counts did not move** (documented milestones); recent changes show feedback and observations (qualitative).
- "Completing tasks never silently becomes 'achievement'." Click **Generate report → Print / save as PDF**: same numbers as the case page.

## 4:10 — Access isolation (35 s)
- In the parent window open `http://localhost:3001/cases/2` → not found. Open `…/audit` as parent → no access.
- Sign in as `aliya@birge.demo`: her child's plan is hidden until she records portal consent (consent tab) — and withdrawing it hides everything again.
- As `admin@other.demo`: sees only a different organization's single case.
- Back as admin → **Audit log → Access denied**: the attempts are recorded.

## 4:45 — Closing pitch (15 s)
"BIRGE is a consent-aware, role-restricted coordination layer around the support plan, with transparent progress rules and a full audit trail. It is a working MVP on synthetic data: next we need real interviews with specialists and parents, and an independent security and legal review before any pilot."

## If something goes wrong
- Blank/“Loading…” screen: reload; confirm the API at <http://localhost:8001/api/health> (demo environment).
- Locked out after repeated wrong passwords (429): wait 15 minutes or restart the backend.
- Data looks different from this script (someone tested before you): run `scripts\demo-reset.ps1`.
