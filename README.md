# BIRGE

> One support team. One shared understanding. Better coordinated support.

BIRGE is a collaborative support-management platform for inclusive-education and multidisciplinary
child-support teams. Administrators, specialists and parents share one workspace for **individual support
plans, measurable goals, assigned activities, session observations and progress reviews**.

It solves a coordination problem; it does not replace school, government or clinical systems.
**All data in this repository is synthetic.** See [docs/VALIDATION_HYPOTHESES.md](docs/VALIDATION_HYPOTHESES.md):
the need for this product is a hypothesis that still requires real-world validation.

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
| Parent | madina@birge.demo | Child BRG-0001 |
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
[Engineering audit](docs/ENGINEERING_AUDIT.md) · [Sprint report](docs/ENGINEERING_SPRINT_REPORT.md) · [Deployment guide](docs/DEPLOYMENT.md)

## Not production-ready
This is a hackathon MVP. It has not had an independent security review or legal review, and no claim of
compliance with Kazakhstan personal-data law is made. See [docs/SECURITY_AND_PRIVACY.md](docs/SECURITY_AND_PRIVACY.md).
