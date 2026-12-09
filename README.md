# BIRGE

> One support team. One shared understanding. Better coordinated support.

BIRGE is a collaborative support-management platform for inclusive-education and multidisciplinary
child-support teams. Administrators, specialists and parents share one workspace for **individual support
plans, measurable goals, assigned activities, session observations and progress reviews**.

It solves a coordination problem; it does not replace school, government or clinical systems.
**All data in this repository is synthetic.** See [docs/VALIDATION_HYPOTHESES.md](docs/VALIDATION_HYPOTHESES.md):
the need for this product is a hypothesis that still requires real-world validation.

## BIRGE 2.0 at a glance
One child, one support team, one connected journey. Three connected experiences share the same records:
- **Child Space** (`/child`): a calm, consented space for approved activities, check-ins, "ask a grown-up", and Milo (buttons are scripted; free-text chat can use an optional, off-by-default LLM behind safety layers, labelled in the UI; live provider unverified).
- **Specialist workspace**: plans, goals, observations, the **Intelligence** page (calculated, evidence-backed insights and charts, `/cases/{id}/intelligence`) and the **Report builder** (`/cases/{id}/reports`): recorded facts, calculated metrics and specialist interpretation are labelled separately, drafts stay private, approval freezes a report, and sharing with the family is a separate, reversible step.
- **Parent Hub** (`/family`): the approved plan and goals, activities and completion history, shared reports only, help-request status, clear consent controls, and a way to send observations or feedback to the team.
Details: [Child Space](docs/CHILD_SPACE.md) · [AI safety](docs/AI_SAFETY.md) · [Localization](docs/LOCALIZATION.md) · [Analytics and reports](docs/ANALYTICS_AND_REPORTS.md) · [QA report](docs/BIRGE_2_QA_REPORT.md). No component uses an AI model; Milo and the draft writer are rule-based. The interface is available in English, Russian and Kazakh; Russian and Kazakh texts are drafts awaiting native-speaker review, and most adult pages other than the Parent Hub are still English only.

## Stack
- **Frontend:** Next.js (App Router), TypeScript, Tailwind CSS — `frontend/`
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, Alembic — `backend/`
- **Database:** SQLite for local development (no PostgreSQL or Docker was available on the build machine);
  the schema uses only portable constructs, so set `BIRGE_DATABASE_URL` to use PostgreSQL (not yet tested, see limitations).

## Quick start (Windows PowerShell; adapt paths on macOS/Linux)

Backend (terminal 1):
```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env          # then edit BIRGE_SECRET_KEY
.venv\Scripts\alembic upgrade head
.venv\Scripts\python -m app.seed --reset
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

Frontend (terminal 2):
```powershell
cd frontend
npm install --legacy-peer-deps
npm run dev
```

Open <http://localhost:3000>. API docs: <http://localhost:8000/api/docs>.

## Demo accounts — PUBLIC TEST CREDENTIALS (synthetic data only)

> These accounts and the password `BirgeDemo2026!` are **published on purpose for local demonstration**. They exist only in a locally seeded database containing fictional people and children. Never reuse this password anywhere, never run the seed script against a real or production database, and change `BIRGE_SECRET_KEY` in any shared deployment.

| Role | Email | Notes |
|---|---|---|
| Administrator | admin@birge.demo | Dana Seitkali |
| Specialist | aigerim@birge.demo | Cases BRG-0001, 0003, 0005 |
| Specialist | daniyar@birge.demo | Cases BRG-0001, 0002, 0004 |
| Parent | madina@birge.demo | Child BRG-0001 (has a shared report and messages in the demo) |
| Parent | timur@birge.demo | Children BRG-0002, 0005 |
| Parent | aliya@birge.demo | Child BRG-0003 (portal consent pending) |
| Other org admin | admin@other.demo | Separate organization, used to demonstrate isolation |

Walkthrough: [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md).

## Verification commands
```powershell
cd backend;  .venv\Scripts\python -m pytest ; .venv\Scripts\ruff check app tests ; .venv\Scripts\alembic check
cd frontend; npm test ; npm run typecheck ; npm run lint ; npm run build
```

## Documentation
[Product specification](docs/PRODUCT_SPECIFICATION.md) · [Technical architecture](docs/TECHNICAL_ARCHITECTURE.md) ·
[Database schema](docs/DATABASE_SCHEMA.md) · [API](docs/API_DOCUMENTATION.md) ·
[Security & privacy](docs/SECURITY_AND_PRIVACY.md) · [Demo guide](docs/DEMO_GUIDE.md) ·
[Product overview](docs/PRODUCT_OVERVIEW.md) · [5-minute demo script](docs/DEMO_SCRIPT.md) ·
[Known limitations](docs/KNOWN_LIMITATIONS.md) · [Validation hypotheses](docs/VALIDATION_HYPOTHESES.md) ·
[Development status](docs/DEVELOPMENT_STATUS.md) · [Mission 02 audit](docs/AUDIT_MISSION_02.md) ·
[Child Space](docs/CHILD_SPACE.md) · [AI safety](docs/AI_SAFETY.md) · [Localization](docs/LOCALIZATION.md) · [Engineering audit](docs/ENGINEERING_AUDIT.md) · [Sprint report](docs/ENGINEERING_SPRINT_REPORT.md) · [Deployment guide](docs/DEPLOYMENT.md) · [Analytics and reports](docs/ANALYTICS_AND_REPORTS.md) · [BIRGE 2.0 QA report](docs/BIRGE_2_QA_REPORT.md)

## Status, limitations and pending steps
- **Implemented:** Child Space and Milo (scripted buttons plus optional LLM chat, off by default), specialist workspace with evidence-based Intelligence and Report builder, Parent Hub with consent controls, help-request inbox, English/Russian/Kazakh on every page.
- **Russian and Kazakh are draft translations** written by the development assistant; they need native-speaker review (list in [LOCALIZATION.md](docs/LOCALIZATION.md)). Free text written by users is never translated.
- **Database:** `backend/birge.db` is still at migration 0002; migrations 0003–0006 are pending and must be applied only after a backup and a rehearsal on a copy (see the QA report). The isolated demo (`scripts/demo-*.ps1`) uses its own `backend/demo.db`.
- Exact test results and known limitations: [QA report](docs/BIRGE_2_QA_REPORT.md).

## Not production-ready
This is a hackathon MVP. It has not had an independent security review or legal review, and no claim of
compliance with Kazakhstan personal-data law is made. See [docs/SECURITY_AND_PRIVACY.md](docs/SECURITY_AND_PRIVACY.md).
